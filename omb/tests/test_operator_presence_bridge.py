"""Exercise the isolated bridge protocol using a temporary test key."""
from pathlib import Path
import subprocess
import sys
import json

import pytest

ROOT = Path(__file__).resolve().parents[1]
HELPER = """
import base64
import sys
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

mode = MODE
if mode == 'unavailable':
    sys.exit(2)
key = ec.generate_private_key(ec.SECP256R1())
point = key.public_key().public_bytes(serialization.Encoding.X962,
                                     serialization.PublicFormat.UncompressedPoint)
print(base64.b64encode(point).decode('ascii'), flush=True)
message = base64.b64decode(sys.stdin.buffer.readline().strip(), validate=True)
if mode in ('review-cancel', 'system-cancel'):
    print({'review-cancel': 'REVIEW_CANCELLED', 'system-cancel': 'SYSTEM_CANCELLED'}[mode])
else:
    if mode == 'wrong-message':
        message += b'invalid'
    signature = key.sign(message, ec.ECDSA(hashes.SHA256()))
    print(base64.b64encode(signature).decode('ascii'))
"""


@pytest.mark.parametrize('mode,decision,cancel_case,result,state,count,code,error', [
    ('sign', 'APPROVE_RESULT', False, 'APPROVE_RESULT', 'COMPLETED', 1, 0, None),
    ('sign', 'REJECT_RESULT', False, 'REJECT_RESULT', 'REJECTED', 1, 0, None),
    ('system-cancel', 'APPROVE_RESULT', True, 'SYSTEM_CANCELLED', 'REVIEW_PENDING', 0, 0, None),
    ('review-cancel', 'APPROVE_RESULT', True, 'REVIEW_CANCELLED', 'REVIEW_PENDING', 0, 2, None),
    ('sign', 'APPROVE_RESULT', True, 'SIGNATURE_DISCARDED', 'REVIEW_PENDING', 0, 2, None),
    ('wrong-message', 'APPROVE_RESULT', False, 'INCOMPLETE', None, None, 2, 'APPROVAL_INVALID_SIGNATURE'),
    ('unavailable', 'APPROVE_RESULT', False, 'INCOMPLETE', None, None, 2, 'NATIVE_STARTUP_UNAVAILABLE'),
])
def test_isolated_bridge_protocol(tmp_path, mode, decision, cancel_case, result, state, count, code, error):
    helper = tmp_path / 'fixture-signer'
    helper.write_text(f'#!{sys.executable}\n' + HELPER.replace('MODE', repr(mode)))
    helper.chmod(0o700)
    command = [sys.executable, '-m', 'scripts.check_operator_presence_bridge', str(helper), decision]
    if cancel_case:
        command.append('--expect-system-cancel')
    completed = subprocess.run(
        command,
        cwd=ROOT, capture_output=True, text=True, timeout=20,
    )
    assert completed.returncode == code, completed.stderr
    report = json.loads(completed.stdout)
    assert report['scope'] == 'DISPOSABLE_SYNTHETIC_REVIEW'
    assert report['production_enrollment'] == 'NOT_RUN'
    assert (report['result'], report.get('task_state'), report.get('decisions'), report.get('error')) == (
        result, state, count, error,
    )
