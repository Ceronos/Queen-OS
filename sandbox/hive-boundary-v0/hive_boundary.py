"""Offline evidence-bound artifact intake. NOT a malware sandbox or production gate."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import uuid
from datetime import datetime, timezone

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

MAX_BYTES = 1024 * 1024
ZERO = '0' * 64


def canonical(value):
    # Project-local encoding, not an implementation of RFC 8785.
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Boundary:
    def __init__(self, database, private_key=None, pinned_public=None):
        self.db = sqlite3.connect(database)
        self.key = private_key
        self.public = pinned_public

    @staticmethod
    def initialize(database, keyfile, publicfile):
        # Refuse replacement. These paths must be on a trusted local filesystem.
        for p in (database, keyfile, publicfile):
            if Path(p).exists() or Path(p).is_symlink():
                raise ValueError('Refusing to replace an existing path')
        key = Ed25519PrivateKey.generate()
        private = key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
        public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        for path, data, mode in ((keyfile, private, 0o600), (publicfile, public, 0o644)):
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
            with os.fdopen(fd, 'wb') as f:
                f.write(data)
        db = sqlite3.connect(database)
        with db:
            db.executescript('''
            CREATE TABLE artifacts(id TEXT PRIMARY KEY, payload BLOB NOT NULL, state TEXT NOT NULL);
            CREATE TABLE events(seq INTEGER PRIMARY KEY, body BLOB NOT NULL, signature BLOB NOT NULL, hash TEXT NOT NULL);
            ''')
        db.close()
        return public

    def close(self):
        self.db.close()

    def verify(self):
        if self.public is None:
            raise ValueError('An independently pinned public key is required')
        public = Ed25519PublicKey.from_public_bytes(self.public)
        previous = ZERO
        replay = {}
        inspections = set()
        events = self.db.execute('SELECT seq,body,signature,hash FROM events ORDER BY seq').fetchall()
        for expected_seq, (seq, body, signature, event_hash) in enumerate(events, 1):
            if seq != expected_seq:
                raise ValueError('Event sequence mismatch')
            public.verify(signature, body)
            event = json.loads(body)
            if canonical(event) != body or digest(body + signature) != event_hash:
                raise ValueError('Event encoding/hash mismatch')
            if event['seq'] != seq or event['previous'] != previous:
                raise ValueError('Broken chain')
            artifact = event['artifact']
            kind = event['kind']
            if kind == 'intake':
                if artifact in replay:
                    raise ValueError('Duplicate intake')
                replay[artifact] = 'quarantined'
            elif kind == 'inspection':
                if replay.get(artifact) != 'quarantined':
                    raise ValueError('Invalid inspection transition')
                inspections.add((artifact, event_hash))
            elif kind == 'decision':
                if replay.get(artifact) != 'quarantined':
                    raise ValueError('Invalid decision transition')
                if (artifact, event['details']['inspection_receipt']) not in inspections:
                    raise ValueError('Unbound inspection')
                state = event['details']['state']
                if state not in ('reviewed_data', 'rejected'):
                    raise ValueError('Invalid decision state')
                replay[artifact] = state
            else:
                raise ValueError('Unknown event kind')
            previous = event_hash
        rows = self.db.execute('SELECT id,payload,state FROM artifacts').fetchall()
        if len(rows) != len(replay):
            raise ValueError('Artifact inventory mismatch')
        for artifact, payload, state in rows:
            if digest(payload) != artifact or replay.get(artifact) != state:
                raise ValueError('Artifact integrity/state mismatch')
        return {'events': len(events), 'artifacts': len(rows), 'head': previous,
                'scope': 'local signatures, chain and current artifact state; not rollback detection'}

    def _append(self, kind, artifact, details):
        if self.key is None:
            raise ValueError('Signing key required')
        actual = self.key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        if actual != self.public:
            raise ValueError('Signing key does not match pin')
        row = self.db.execute('SELECT seq,hash FROM events ORDER BY seq DESC LIMIT 1').fetchone()
        seq, previous = (row[0] + 1, row[1]) if row else (1, ZERO)
        body = canonical({'v': 1, 'seq': seq, 'previous': previous, 'kind': kind,
                          'artifact': artifact, 'details': details,
                          'time_utc': datetime.now(timezone.utc).isoformat()})
        signature = self.key.sign(body)
        receipt = digest(body + signature)
        self.db.execute('INSERT INTO events VALUES(?,?,?,?)', (seq, body, signature, receipt))
        return {'seq': seq, 'receipt': receipt, 'event': json.loads(body), 'signature_hex': signature.hex()}

    def _begin(self):
        self.db.execute('BEGIN IMMEDIATE')
        self.verify()

    def ingest(self, payload, claimed_source='unspecified'):
        if not isinstance(payload, bytes) or len(payload) > MAX_BYTES:
            raise ValueError('Payload must be bytes and at most 1 MiB')
        if not isinstance(claimed_source, str) or len(claimed_source) > 512:
            raise ValueError('Invalid source claim')
        artifact = digest(payload)
        try:
            self._begin()
            if self.db.execute('SELECT 1 FROM artifacts WHERE id=?', (artifact,)).fetchone():
                raise ValueError('Already recorded; no duplicate intake receipt issued')
            self.db.execute('INSERT INTO artifacts VALUES(?,?,?)', (artifact, payload, 'quarantined'))
            result = self._append('intake', artifact, {'bytes': len(payload), 'claimed_source': claimed_source,
                                  'source_authenticated': False, 'executed': False})
            self.db.commit()
            return result
        except Exception:
            self.db.rollback()
            raise

    def inspect(self, artifact):
        try:
            self._begin()
            row = self.db.execute('SELECT payload,state FROM artifacts WHERE id=?', (artifact,)).fetchone()
            if row is None or row[1] != 'quarantined':
                raise ValueError('Artifact is not quarantined')
            payload = row[0]
            try:
                payload.decode('utf-8', errors='strict')
                utf8 = True
            except UnicodeDecodeError:
                utf8 = False
            # No document parser, archive expansion, model call, shell, or execution.
            result = self._append('inspection', artifact, {
                'method': 'byte-metadata-v1', 'bytes': len(payload), 'utf8_decodable': utf8,
                'contains_nul': b'\x00' in payload, 'executed': False,
                'maliciousness': 'unknown', 'prompt_injection_status': 'unknown',
                'authority': 'none', 'content_safe_for_model': 'not_established'})
            self.db.commit()
            return result
        except Exception:
            self.db.rollback()
            raise

    def decide(self, artifact, inspection_receipt, reviewer, rationale, approve=False):
        if not reviewer or not rationale or len(reviewer) > 128 or len(rationale) > 4096:
            raise ValueError('Bounded reviewer identity and rationale required')
        try:
            self._begin()
            row = self.db.execute('SELECT state FROM artifacts WHERE id=?', (artifact,)).fetchone()
            if row is None or row[0] != 'quarantined':
                raise ValueError('Artifact is not quarantined')
            evidence = self.db.execute('SELECT body FROM events WHERE hash=?', (inspection_receipt,)).fetchone()
            if evidence is None:
                raise ValueError('Missing inspection receipt')
            event = json.loads(evidence[0])
            if event['kind'] != 'inspection' or event['artifact'] != artifact:
                raise ValueError('Inspection receipt belongs to another operation/artifact')
            state = 'reviewed_data' if approve else 'rejected'
            result = self._append('decision', artifact, {'inspection_receipt': inspection_receipt,
                                  'reviewer_claim': reviewer, 'rationale': rationale, 'state': state,
                                  'execution_authorized': False, 'tool_authorized': False,
                                  'reviewer_independence': 'not_attested'})
            self.db.execute('UPDATE artifacts SET state=? WHERE id=?', (state, artifact))
            self.db.commit()
            return result
        except Exception:
            self.db.rollback()
            raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db', required=True)
    p.add_argument('--public', required=True, help='Independently pinned raw Ed25519 public key')
    p.add_argument('--key', help='Raw local Ed25519 private key; not used for verify')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('init')
    q = sub.add_parser('ingest'); q.add_argument('file'); q.add_argument('--source', default='unspecified')
    q = sub.add_parser('inspect'); q.add_argument('artifact')
    q = sub.add_parser('decide'); q.add_argument('artifact'); q.add_argument('--inspection', required=True)
    q.add_argument('--reviewer', required=True); q.add_argument('--rationale', required=True)
    q.add_argument('--approve-data', action='store_true', help='Data review only; never execution permission')
    sub.add_parser('verify')
    args = p.parse_args()
    if args.command == 'init':
        if not args.key:
            p.error('--key required')
        Boundary.initialize(args.db, args.key, args.public)
        print(json.dumps({'initialized': True, 'public_key_sha256': digest(Path(args.public).read_bytes())}))
        return
    if not Path(args.db).is_file():
        p.error('Database must already exist')
    key = None
    if args.command != 'verify':
        if not args.key:
            p.error('--key required')
        key = Ed25519PrivateKey.from_private_bytes(Path(args.key).read_bytes())
    b = Boundary(args.db, key, Path(args.public).read_bytes())
    try:
        if args.command == 'ingest':
            # Only use trusted local regular-file paths; payload size is bounded in memory.
            import stat
            fd = os.open(args.file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, 'rb') as f:
                if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                    raise ValueError('Input must be a regular file')
                payload = f.read(MAX_BYTES + 1)
            result = b.ingest(payload, args.source)
        elif args.command == 'inspect':
            result = b.inspect(args.artifact)
        elif args.command == 'decide':
            result = b.decide(args.artifact, args.inspection, args.reviewer, args.rationale, args.approve_data)
        else:
            result = b.verify()
        print(json.dumps(result, indent=2, ensure_ascii=True))
    finally:
        b.close()


if __name__ == '__main__':
    main()
