"""Offline authentication of scientific digest receipts; no transport or dispatch."""
import hashlib
import hmac
import json
import re
import time
from contextlib import closing

VERSION = 1
MAX_PEERS = 8
MAX_CHANNELS = 32
MAX_COUNTER = 2**53-1
MAX_SKEW_MS = 60_000
DOMAIN = b'OMEGA-ATLAS-SCIENTIFIC-RECEIPT-v1\x00'
KINDS = ('manifest_receipt','result_receipt')


def _identity(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}',value):
        raise ValueError('invalid receipt identity')
    return value


def _digest(value):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{64}',value):
        raise ValueError('invalid receipt digest')
    return value


def _counter(value,minimum=1):
    if type(value) is not int or not minimum<=value<=MAX_COUNTER:
        raise ValueError('invalid receipt counter or timestamp')
    return value


def _key(value):
    if type(value) is not bytes or len(value)!=32:
        raise ValueError('expected 32-byte externally provisioned key')
    return value


def _canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')


def _now():
    return time.time_ns()//1_000_000


def _body(value):
    fields = {'schema','sender','recipient','kind','sequence','issued_ms','content_sha256'}
    if (not isinstance(value,dict) or set(value)!=fields or type(value['schema']) is not int
            or value['schema']!=VERSION or value['kind'] not in KINDS):
        raise ValueError('invalid scientific receipt schema')
    sender,recipient = _identity(value['sender']),_identity(value['recipient'])
    if sender==recipient:
        raise ValueError('receipt identities must differ')
    _counter(value['sequence'])
    _counter(value['issued_ms'],0)
    _digest(value['content_sha256'])
    return dict(value)


def _tag(body,key):
    return hmac.new(_key(key),DOMAIN+_canonical(body),hashlib.sha256).hexdigest()


def sign_receipt(sender,recipient,kind,sequence,content_sha256,key,issued_ms=None):
    """Trusted local caller signs a digest-only receipt, never a command."""
    body = _body({'schema':VERSION,'sender':sender,'recipient':recipient,'kind':kind,
                  'sequence':sequence,'issued_ms':_now() if issued_ms is None else issued_ms,
                  'content_sha256':content_sha256})
    return dict(body,mac=_tag(body,key))


def verify_receipt_ledger(db):
    """Validate persisted high-water marks structurally; secrets are not stored."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='atlas_receipt_ledger'").fetchone():
        return []
    rows = db.execute('SELECT sender,recipient,sequence,digest FROM atlas_receipt_ledger ORDER BY sender,recipient LIMIT ?',
                      (MAX_CHANNELS+1,)).fetchall()
    if len(rows)>MAX_CHANNELS:
        raise ValueError('receipt ledger capacity exceeded')
    result = []
    for sender,recipient,sequence,digest in rows:
        _identity(sender)
        _identity(recipient)
        _counter(sequence)
        _digest(digest)
        if sender==recipient:
            raise ValueError('invalid receipt channel')
        record = {'sender':sender,'recipient':recipient,'sequence':sequence}
        if hashlib.sha256(_canonical(record)).hexdigest()!=digest:
            raise ValueError('receipt ledger checksum mismatch')
        result.append(record)
    return result


class ReceiptVerifier:
    """Trusted local library; no HTTP endpoints, key files or automatic actions."""

    def __init__(self,store,recipient,peer_keys):
        self.store = store
        self.recipient = _identity(recipient)
        if not isinstance(peer_keys,dict) or not 1<=len(peer_keys)<=MAX_PEERS:
            raise ValueError('invalid authorized peer set')
        self._keys = {_identity(k):_key(v) for k,v in peer_keys.items()}
        if self.recipient in self._keys or len(set(self._keys.values()))!=len(self._keys):
            raise ValueError('distinct peer keys required')
        with closing(store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS atlas_receipt_ledger (sender TEXT NOT NULL,recipient TEXT NOT NULL,sequence INTEGER NOT NULL,digest TEXT NOT NULL,PRIMARY KEY(sender,recipient))')
            verify_receipt_ledger(db)

    def accept(self,envelope):
        """Authenticate and consume a receipt atomically; never execute its content."""
        if not isinstance(envelope,dict) or 'mac' not in envelope:
            raise ValueError('invalid scientific receipt')
        mac = _digest(envelope['mac'])
        body = _body({k:v for k,v in envelope.items() if k!='mac'})
        key = self._keys.get(body['sender'])
        if body['recipient']!=self.recipient or key is None:
            raise ValueError('unauthorized receipt channel')
        if not hmac.compare_digest(mac,_tag(body,key)):
            raise ValueError('receipt authentication failed')
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            now = _counter(_now(),0)
            if abs(now-body['issued_ms'])>MAX_SKEW_MS:
                raise ValueError('receipt timestamp outside allowed window')
            records = verify_receipt_ledger(db)
            old = next((r for r in records if r['sender']==body['sender'] and r['recipient']==self.recipient),None)
            if old is not None and body['sequence']<=old['sequence']:
                raise ValueError('receipt replay or out-of-order sequence')
            if old is None and len(records)>=MAX_CHANNELS:
                raise ValueError('receipt ledger full')
            record = {k:body[k] for k in ('sender','recipient','sequence')}
            digest = hashlib.sha256(_canonical(record)).hexdigest()
            db.execute('INSERT INTO atlas_receipt_ledger VALUES (?,?,?,?) ON CONFLICT(sender,recipient) DO UPDATE SET sequence=excluded.sequence,digest=excluded.digest',
                       (record['sender'],record['recipient'],record['sequence'],digest))
        return dict(body,authenticated=True,sequence_accepted=True,
                    content_verified=False,execution_performed=False,transport_encrypted=False)
