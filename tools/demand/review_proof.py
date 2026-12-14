"""Offline role verification. The scheduler key is supplied by the operator, never the candidate."""
import base64
import hashlib
import json
import time
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str).encode()


def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def verify(key, signed):
    payload = signed['payload']
    Ed25519PublicKey.from_public_bytes(base64.b64decode(key, validate=True)).verify(
        base64.b64decode(signed['signature'], validate=True), canonical(payload))
    return payload


def binding(rec, question, answer, decision):
    return dict(demand=rec['id'], question=question['id'], question_sha=digest(question),
                promise_sha=digest({k: v for k, v in rec.items() if k not in ('answers', 'gaps')}),
                answer_sha=digest(answer), basis=decision['id'], basis_sha=digest(decision['body']))


def authenticate(envelope, authority, expected, role):
    if not authority or not envelope:
        return None
    try:
        task = verify(authority, envelope['dispatch'])
        receipt = verify(task['public_key'], envelope['receipt'])
        if (not task['id'] or not task['author'] or not task['reviewer']
                or task['author'] == task['reviewer'] or task['public_key'] == authority
                or task['role'] != role or receipt['role'] != role
                or not task['issued'] <= receipt['at'] <= time.time() < task['expires']
                or receipt['dispatch_sha'] != digest(task)
                or task['inputs'] != expected):
            return None
        return receipt
    except (ValueError, KeyError, TypeError, InvalidSignature):
        return None


def check_evidence(root, proof):
    item = proof.get('evidence')
    if not isinstance(item, dict):
        return False
    try:
        base = Path(root).resolve()
        file = (base / item['file']).resolve()
        line = item['line']
        if not file.is_relative_to(base) or type(line) is not int or line < 1:
            return False
        raw = file.read_bytes()
        return (hashlib.sha256(raw).hexdigest() == item['sha256']
                and bool(item['quote'].strip())
                and raw.decode().splitlines()[line - 1] == item['quote'])
    except (IndexError, OSError, KeyError, ValueError, TypeError, AttributeError):
        return False
