import json

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
import pytest

from aars_task_manager.errors import TaskError
from aars_task_manager.operator_presence import decide_result
from tests.test_approval_transactions import counts, setup


@pytest.mark.parametrize('decision,state', [
    ('APPROVE_RESULT', 'COMPLETED'),
    ('REJECT_RESULT', 'REJECTED'),
])
def test_operator_display_matches_signed_result(system, decision, state):
    store, review, signer = setup(system)
    before = counts(system['repo'])

    def confirm(display, signing_bytes):
        statement = json.loads(signing_bytes.split(b'\n', 1)[1])
        assert all(statement[name] == value for name, value in display.items())
        assert display['decision'] == decision
        assert display['subject_version'] == review['subject_version']
        assert display['evidence_set_hash'] == review['evidence_set_hash']
        return signer.sign(signing_bytes, ec.ECDSA(hashes.SHA256()))

    result = decide_result(store, confirm, task_id=review['task_id'],
                           expected_version=review['subject_version'], decision=decision,
                           reason='Synthetic operator confirmation')
    assert result['decision'] == decision
    assert counts(system['repo']) == tuple(value + 1 for value in before)
    assert system['manager'].get(review['task_id'])['data']['task']['state'] == state


def test_operator_cancel_commits_no_decision_or_event(system):
    store, review, _ = setup(system)
    challenges, decisions, events, revisions = counts(system['repo'])
    assert decide_result(store, lambda display, message: None, task_id=review['task_id'],
                         expected_version=review['subject_version'], decision='APPROVE_RESULT',
                         reason='Synthetic cancellation') is None
    assert counts(system['repo']) == (challenges + 1, decisions, events, revisions)
    assert system['manager'].get(review['task_id'])['data']['task']['state'] == 'REVIEW_PENDING'


def test_operator_confirmation_that_outlives_challenge_is_rejected(system):
    store, review, signer = setup(system)
    challenges, decisions, events, revisions = counts(system['repo'])

    def delayed_signature(display, message):
        system['clock'].advance(121)
        return signer.sign(message, ec.ECDSA(hashes.SHA256()))

    with pytest.raises(TaskError, match='^REVIEW_STALE$'):
        decide_result(store, delayed_signature, task_id=review['task_id'],
                      expected_version=review['subject_version'], decision='APPROVE_RESULT',
                      reason='Synthetic expired confirmation')
    assert counts(system['repo']) == (challenges + 1, decisions, events, revisions)
