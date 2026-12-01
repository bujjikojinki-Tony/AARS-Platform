import json
from pathlib import Path
import os
import sys
from datetime import timedelta

import anyio
from mcp.client import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from aars_task_manager import State, TaskRuntime
from aars_task_manager.domain import ZERO_HASH, stamp
from aars_task_manager.mcp_server import ToolAdapter, OPERATIONS
from tests.support import create, seed_precondition, key
from tests.test_evidence_integration import link_args, running_fixture


def stdio_launch(system, manager):
    repo = system['repo']
    # New OS process attaches to the existing coordinator and uses the production serve() adapter.
    code = ('import anyio,sys; from datetime import datetime; from pathlib import Path; '
            'from aars_task_manager import Repository,TaskManager; from tests.support import FakeClock; '
            'from aars_task_manager.mcp_server import serve; '
            'p=Path(sys.argv[1]); r=Repository.open(p,allowed_root=p.parent,protected_roots=(Path(sys.argv[2]),)); '
            'clock=FakeClock(); clock.value=datetime.fromisoformat(sys.argv[5]); '
            'anyio.run(serve,TaskManager(r,sys.argv[3],sys.argv[4],clock=clock))')
    return StdioServerParameters(command=sys.executable, args=['-c',code,str(repo.path),str(system['protected']),
                                                              manager.binding_id,manager.boot_id,system['clock'].now().isoformat()],
                                 env={'PYTHONPATH':os.environ['PYTHONPATH'],'PYTHONDONTWRITEBYTECODE':'1'})


def test_sdk_stdio_initialize_list_call_and_eof(system):
    manager = system['manager']
    launch = stdio_launch(system, manager)
    async def run():
        async with stdio_client(launch) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                init = await session.initialize()
                assert init.server_info.name == 'aars-task-dev'
                tools = await session.list_tools()
                assert {t.name for t in tools.tools} == set(OPERATIONS)
                args = {'idempotency_key': key(),'title':'Real stdio draft','description':'','purpose':'LOCAL_SYNTHETIC_VALIDATION'}
                created = await session.call_tool('aars_task_create_v1', args)
                assert not created.is_error
                data = json.loads(created.content[0].text)
                assert not data['execution_authorized'] and data['data']['task']['state'] == 'DRAFT'
                rejected = await session.call_tool('aars_task_create_v1', {**args,'approved':True})
                assert rejected.is_error and json.loads(rejected.content[0].text)['error']['code'] == 'INVALID_ARGUMENT'
                return data['data']['task']['task_id']
    task = anyio.run(run)
    assert manager.get(task)['data']['task']['title'] == 'Real stdio draft'


def test_sdk_stdio_evidence_event_survives_restart_and_stays_owner_scoped(system):
    task, attempt, proof = running_fixture(system)
    task_id = task['task_id']
    manager = system['manager']
    evidence_args = link_args(task, attempt, proof['evidence_snapshot_id'])

    async def invoke(actor, name, arguments):
        with anyio.fail_after(10):
            async with stdio_client(stdio_launch(system, actor)) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    response = await session.call_tool(name, arguments)
                    payload = json.loads(response.content[0].text)
                    assert response.is_error == (not payload['ok'])
                    assert payload['execution_authorized'] is False
                    return payload

    linked = anyio.run(invoke, manager, 'aars_task_evidence_link_v1', evidence_args)
    assert linked['ok'], linked.get('error')
    assert linked['data']['link']['snapshot_id'] == proof['evidence_snapshot_id']
    trace = manager.evidence_trace(task_id)
    assert len(trace['history']) == 1
    system['runtime'].close()

    with TaskRuntime(system['repo'], clock=system['clock']) as runtime:
        owner = runtime.manager(manager.binding_id)
        assert owner.boot_id != manager.boot_id
        recovered = anyio.run(invoke, owner, 'aars_task_get_v1', {'task_id': task_id})
        assert recovered['ok']
        assert recovered['data']['task']['state'] == 'PAUSED'
        assert recovered['data']['attempt'] is None
        events = anyio.run(invoke, owner, 'aars_task_events_v1', {'task_id': task_id})
        assert events['ok']
        linked_events = [event for event in events['data']['events'] if event['event_type'] == 'EVIDENCE_LINKED']
        assert [event['event_hash'] for event in linked_events] == [trace['history'][0]['event_hash']]
        after = owner.evidence_trace(task_id)
        assert after['history'] == trace['history']
        assert after['evidence_set_hash'] == trace['evidence_set_hash']
        assert 'evidence_summary' not in recovered['data']
        evidence_args = {'task_id': task_id, 'include_evidence': True}
        summary = anyio.run(invoke, owner, 'aars_task_get_v1', evidence_args)
        assert summary['data']['evidence_summary'] == {
            'current': trace['current'], 'evidence_set_hash': trace['evidence_set_hash'],
        }
        assert summary['data']['link'] is None

        other = runtime.manager(system['other'].binding_id)
        hidden = anyio.run(invoke, other, 'aars_task_events_v1', {'task_id': task_id})
        assert hidden['error']['code'] == 'NOT_FOUND_OR_FORBIDDEN'
        assert 'data' not in hidden
        denied = anyio.run(invoke, other, 'aars_task_get_v1', evidence_args)
        assert denied['error']['code'] == 'NOT_FOUND_OR_FORBIDDEN'
        assert 'data' not in denied


def test_evidence_summary_reports_effective_use_without_exposing_records(system):
    adapter = ToolAdapter(system['manager'])
    tool = 'aars_task_get_v1'
    draft = create(system['manager'])
    draft_args = {'task_id': draft['task_id']}
    default = adapter.call(tool, draft_args)['data']
    assert default == adapter.call(tool, {**draft_args, 'include_evidence': False})['data']
    assert 'evidence_summary' not in default
    empty = adapter.call(tool, {**draft_args, 'include_evidence': True})
    assert empty['data']['evidence_summary'] == {'current': [], 'evidence_set_hash': ZERO_HASH}
    assert adapter.call(tool, {**draft_args, 'include_evidence': 'true'})['error']['code'] == 'INVALID_ARGUMENT'

    expiry = stamp(system['clock'].now() + timedelta(seconds=30))
    task, attempt, proof = running_fixture(system, expires_at=expiry)
    system['manager'].execute('evidence_link', link_args(task, attempt, proof['evidence_snapshot_id']))
    args = {'task_id': task['task_id'], 'include_evidence': True}
    before = adapter.call(tool, args)
    first = before['data']['evidence_summary']
    assert [link['effective_use_state'] for link in first['current']] == ['USABLE_FIXTURE']
    assert before['execution_authorized'] is False
    system['clock'].advance(31)
    expired = adapter.call(tool, args)['data']['evidence_summary']
    assert expired['evidence_set_hash'] == first['evidence_set_hash']
    assert [link['effective_use_state'] for link in expired['current']] == ['REVIEW_REQUIRED']
    assert system['runtime'].revoke_frozen_fixture('synthetic withdrawal') == 1
    revoked = adapter.call(tool, args)['data']['evidence_summary']
    assert [link['effective_use_state'] for link in revoked['current']] == ['REVOKED']
    assert revoked['current'][0]['snapshot_id'] == proof['evidence_snapshot_id']


def test_sdk_stdio_concurrent_updates_commit_once_and_keep_owner_boundary(system):
    owner = system['manager']
    other = system['other']
    draft = create(owner)
    task_id = draft['task_id']

    async def race():
        cases = {'first': owner, 'second': owner, 'other': other}
        ready = {label: anyio.Event() for label in cases}
        release = anyio.Event()
        results = {}

        async def update(label, actor):
            async with stdio_client(stdio_launch(system, actor)) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    ready[label].set()
                    await release.wait()
                    response = await session.call_tool('aars_task_update_v1', {
                        'task_id': task_id, 'expected_version': 1,
                        'idempotency_key': key(), 'patch': {'title': label},
                    })
                    payload = json.loads(response.content[0].text)
                    assert response.is_error == (not payload['ok'])
                    assert payload['execution_authorized'] is False
                    results[label] = payload

        with anyio.fail_after(15):
            async with anyio.create_task_group() as group:
                for label, actor in cases.items():
                    group.start_soon(update, label, actor)
                for initialized in ready.values():
                    await initialized.wait()
                release.set()
        return results

    results = anyio.run(race)
    winner, = [label for label in ('first', 'second') if results[label]['ok']]
    loser, = [label for label in ('first', 'second') if label != winner]
    assert results[loser]['error']['code'] == 'VERSION_CONFLICT'
    assert results['other']['error']['code'] == 'NOT_FOUND_OR_FORBIDDEN'
    assert 'data' not in results['other']
    saved = owner.get(task_id)['data']['task']
    assert saved == results[winner]['data']['task']
    assert (saved['state'], saved['version'], saved['title']) == ('DRAFT', 2, winner)
    events = owner.events(task_id)['data']['events']
    assert [(event['seq'], event['event_type']) for event in events] == [(1, 'CREATED'), (2, 'UPDATED')]
    assert system['repo'].check_integrity()


def test_stdio_bot_cannot_submit_operator_decision(system):
    from tests.test_review_gate import prepared

    manager = system['manager']
    review_args = prepared(system)
    task_id = review_args['task_id']

    async def run():
        with anyio.fail_after(15):
            async with stdio_client(stdio_launch(system, manager)) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    tools = {tool.name for tool in (await session.list_tools()).tools}
                    assert tools == set(OPERATIONS)
                    response = await session.call_tool('aars_task_review_request_v1', review_args)
                    requested = json.loads(response.content[0].text)
                    assert not response.is_error and requested['ok']
                    assert requested['execution_authorized'] is False
                    assert requested['data']['task']['state'] == 'REVIEW_PENDING'
                    for name in ('prepare_challenge', 'submit_receipt', 'approve_result'):
                        assert name not in tools
                        rejected = await session.call_tool(name, {'task_id': task_id})
                        result = json.loads(rejected.content[0].text)
                        assert rejected.is_error and result['ok'] is False
                        assert result['execution_authorized'] is False and 'data' not in result
                    return requested['data']['task']

    pending = anyio.run(run)
    assert manager.get(task_id)['data']['task'] == pending
    assert system['repo'].read(lambda db: db.execute(
        'SELECT (SELECT count(*) FROM result_approval_challenges), '
        '(SELECT count(*) FROM result_approval_decisions)').fetchone()[:]) == (0, 0)


def test_locked_start_maps_to_contract_error(system):
    m=system['manager'];t,_=seed_precondition(system['repo'],m,State.READY,system['clock'])
    adapter=ToolAdapter(m)
    response=adapter.call('aars_task_transition_v1',{'task_id':t['task_id'],'expected_version':t['version'],'idempotency_key':key(),'action':'start'})
    assert response['error']['code']=='REVIEW_LOCKED' and adapter.output.is_valid(response)


def test_mcp_legacy_tools_separate_and_approval_absent(system):
    adapter=ToolAdapter(system['manager'])
    contract=json.loads(Path('design/omb003a/MCP_TOOLS_CONTRACT.json').read_text())
    old={x['name'] for x in contract['legacy_frozen_tools_unchanged']}
    assert old.isdisjoint(OPERATIONS)
    for name in ['approve_result','prepare_challenge','submit_receipt',*old]:
        response=adapter.call(name,{})
        assert not response['ok'] and adapter.output.is_valid(response)
