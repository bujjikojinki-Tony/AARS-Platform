"""Disposable synthetic fixture for checking the Evidence summary in a desktop MCP client."""
import argparse
import json
from pathlib import Path
import sys

import anyio

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'frozen_payload/source/src'), str(ROOT)]

from aars_task_manager import State, TaskError, TaskRuntime
from aars_task_manager.mcp_server import ensure_supervised_repository, serve
from aars_task_manager.service import Clock
from tests.support import key, seed_precondition

DATA_ROOT = ROOT / '.devdata/evidence-ui-synthetic'


class ReadOnlyProbe:
    def __init__(self, manager):
        self.manager = manager

    def execute(self, operation, arguments):
        if operation not in {'get', 'events', 'list'}:
            raise TaskError('FORBIDDEN')
        return self.manager.execute(operation, arguments)


def prepare():
    DATA_ROOT.mkdir(mode=0o700, parents=True)
    repo, binding = ensure_supervised_repository(DATA_ROOT)
    clock = Clock()
    with TaskRuntime(repo, clock=clock) as runtime:
        receipt = runtime.register_frozen_fixture()
        manager = runtime.manager(binding)
        task, attempt = seed_precondition(repo, manager, State.RUNNING, clock)
        linked = manager.execute('evidence_link', {
            'task_id': task['task_id'], 'expected_version': task['version'],
            'attempt_id': attempt['attempt_id'], 'fencing_token': attempt['fencing_token'],
            'idempotency_key': key(), 'snapshot_id': receipt['evidence_snapshot_id'],
        })
        assert linked['ok'] and linked['execution_authorized'] is False
    if not repo.check_integrity():
        raise RuntimeError('Fixture failed integrity checks')
    print(json.dumps({'fixture': 'SYNTHETIC_ONLY', 'task_id': task['task_id'],
                      'snapshot_sha256': receipt['evidence_snapshot_id']}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare', action='store_true')
    args = parser.parse_args()
    if args.prepare:
        prepare()
        return
    if not (DATA_ROOT / 'tasks.sqlite').is_file():
        raise SystemExit('Synthetic fixture must be prepared first')
    repo, binding = ensure_supervised_repository(DATA_ROOT)
    with TaskRuntime(repo) as runtime:
        anyio.run(serve, ReadOnlyProbe(runtime.manager(binding)))


if __name__ == '__main__':
    main()
