"""Orchestrate a result decision inside the trusted local operator process."""
import base64
from dataclasses import asdict
from types import MappingProxyType
from uuid import uuid4

from .approval_receipts import DOMAIN, _signed_bytes
from .domain import canonical, text
from .errors import TaskError


def decide_result(store, confirm_and_sign, *, task_id, expected_version, decision, reason):
    """The trusted host supplies the UI and hardware signer, never the Bot."""
    text(reason, 2000)
    key = str(uuid4())
    challenge, nonce = store.prepare(task_id, expected_version=expected_version,
                                     idempotency_key=key, decision=decision)
    statement = asdict(challenge.subject)
    del statement['review_expires_at']
    statement.update(domain=DOMAIN, decision=challenge.decision, control_action=None,
                     reason=reason, nonce=nonce, issued_at=challenge.issued_at,
                     expires_at=challenge.expires_at, key_id=challenge.key_id,
                     algorithm='ECDSA_P256_SHA256_DER')
    signing_bytes = _signed_bytes(statement)
    display = MappingProxyType({field: statement[field] for field in (
        'workspace_id', 'task_id', 'review_id', 'subject_version', 'definition_hash',
        'evidence_set_hash', 'purpose', 'decision', 'reason', 'expires_at',
    )})
    signature = confirm_and_sign(display, signing_bytes)
    if signature is None:
        return None
    if type(signature) is not bytes or not 1 <= len(signature) <= 72:
        raise TaskError('APPROVAL_INVALID_SIGNATURE')
    receipt = {**statement, 'signature_base64': base64.b64encode(signature).decode('ascii')}
    return store.submit(canonical(receipt).encode('utf-8'), idempotency_key=key)
