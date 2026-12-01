"""Run one real native confirmation against a disposable synthetic review."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import selectors
import subprocess
import sys
import tempfile
import time

from aars_task_manager import Binding, Repository, State, TaskRuntime
from aars_task_manager.approval_enrollment import EnrollmentAnchor
from aars_task_manager.approval_transactions import ResultDecisionStore
from aars_task_manager.domain import new_id, stamp
from aars_task_manager.errors import TaskError
from aars_task_manager.mcp_server import ToolAdapter, protected_roots
from aars_task_manager.operator_presence import decide_result
from aars_task_manager.service import Clock
from tests.support import seed_precondition
from tests.test_review_gate import request_args

FIXTURE_SCOPE = 'DISPOSABLE_SYNTHETIC_REVIEW'


class NativeFixtureError(RuntimeError):
    pass


def line(pipe, timeout):
    with selectors.DefaultSelector() as ready:
        ready.register(pipe, selectors.EVENT_READ)
        if not ready.select(timeout):
            raise NativeFixtureError('NATIVE_RESPONSE_TIMEOUT')
        result = pipe.readline(256)
    if not result.endswith(b'\n'):
        raise NativeFixtureError('NATIVE_RESPONSE_INCOMPLETE')
    return result.rstrip(b'\n')


def run(binary, decision, *, expect_system_cancel=False):
    clock = Clock()
    binding = Binding(new_id('binding'), new_id('principal'),
                      ('task.create', 'task.read', 'task.work', 'evidence.link', 'review.request'))
    workspace = new_id('workspace')
    with tempfile.TemporaryDirectory(prefix='omb-operator-fixture-') as temporary:
        directory = Path(temporary).resolve()
        repo = Repository.create(directory / 'tasks.sqlite', allowed_root=directory,
                                 protected_roots=protected_roots(), workspace_id=workspace,
                                 bindings=(binding,), created_at=stamp(clock.now()))
        with TaskRuntime(repo, clock=clock) as runtime:
            manager = runtime.manager(binding.binding_id)
            fixture = runtime.register_frozen_fixture()
            task, attempt = seed_precondition(repo, manager, State.RUNNING, clock)
            linked = manager.execute('evidence_link', {
                **request_args(task, attempt), 'snapshot_id': fixture['evidence_snapshot_id'],
            })
            adapter = ToolAdapter(manager)
            request = adapter.call('aars_task_review_request_v1', request_args(linked['data']['task'], attempt))
            assert request['ok'] and request['execution_authorized'] is False
            review = request['data']['review']
            assert 'submit_receipt' not in adapter.inputs and 'prepare_challenge' not in adapter.inputs
            with subprocess.Popen([str(binary)], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as native:
                try:
                    try:
                        point = base64.b64decode(line(native.stdout, 15), validate=True)
                    except NativeFixtureError as error:
                        if str(error) == 'NATIVE_RESPONSE_INCOMPLETE' and native.wait(timeout=2) == 2:
                            raise NativeFixtureError('NATIVE_STARTUP_UNAVAILABLE') from error
                        raise
                    if len(point) != 65 or point[0] != 4:
                        raise RuntimeError('Invalid public point from native fixture')
                    instance = repo.read(lambda db: db.execute('SELECT db_instance_id FROM workspaces').fetchone()[0])
                    anchor = EnrollmentAnchor(workspace, instance, new_id('principal'), 'native-synthetic-fixture',
                                              'sha256:' + hashlib.sha256(point).hexdigest())
                    # Active pin is confined to this disposable fixture; production enrollment is separate.
                    repo.write(lambda db: db.execute('INSERT INTO result_operator_pins VALUES (?,?,?,?,?,1)',
                        (workspace, anchor.operator_id, anchor.key_id, point, anchor.pin_sha256)))
                    store = ResultDecisionStore(repo, boot_id=runtime.boot_id, anchor=anchor,
                                                now=clock.now, monotonic_now=time.monotonic)

                    confirmation = None

                    def confirm(display, message):
                        nonlocal confirmation
                        native.stdin.write(base64.b64encode(message) + b'\n')
                        native.stdin.flush()
                        reply = line(native.stdout, 125)
                        if reply in (b'REVIEW_CANCELLED', b'SYSTEM_CANCELLED'):
                            confirmation = reply.decode('ascii')
                            return None
                        if expect_system_cancel:
                            confirmation = 'SIGNATURE_DISCARDED'
                            return None
                        return base64.b64decode(reply, validate=True)

                    result = decide_result(store, confirm, task_id=review['task_id'],
                                           expected_version=review['subject_version'], decision=decision,
                                           reason='合成审核夹具。不会批准实际任务。')
                    if native.wait(timeout=5) != 0:
                        raise RuntimeError('Native fixture exited with an error')
                finally:
                    if native.poll() is None:
                        native.kill()
                        native.wait(timeout=5)
            state = manager.get(review['task_id'])['data']['task']['state']
            decisions = repo.read(lambda db: db.execute('SELECT count(*) FROM result_approval_decisions').fetchone()[0])
            expected = 'REVIEW_PENDING' if result is None else {
                'APPROVE_RESULT': 'COMPLETED', 'REJECT_RESULT': 'REJECTED',
            }[decision]
            assert state == expected and decisions == int(result is not None) and repo.check_integrity()
            return {'scope': FIXTURE_SCOPE, 'result': confirmation if result is None else decision,
                    'task_state': state, 'decisions': decisions, 'production_enrollment': 'NOT_RUN'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('decision', choices=('APPROVE_RESULT', 'REJECT_RESULT'))
    parser.add_argument('--expect-system-cancel', action='store_true')
    args = parser.parse_args()
    try:
        report = run(args.binary.resolve(strict=True), args.decision,
                     expect_system_cancel=args.expect_system_cancel)
    except (NativeFixtureError, TaskError, OSError, ValueError, subprocess.SubprocessError) as error:
        code = error.code if isinstance(error, TaskError) else type(error).__name__
        if isinstance(error, NativeFixtureError):
            code = str(error)
        print(json.dumps({'scope': FIXTURE_SCOPE, 'result': 'INCOMPLETE',
                          'error': code, 'production_enrollment': 'NOT_RUN'}, indent=2))
        sys.exit(2)
    print(json.dumps(report, indent=2))
    if args.expect_system_cancel and report['result'] != 'SYSTEM_CANCELLED':
        sys.exit(2)
