import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from gateway.session_api import bind_api_session
from persistence.conversation.messages import NewMessage
from persistence.conversation.sessions import NewSession


@pytest.mark.asyncio
async def test_profile_rewind_checks_target_and_replays_its_receipt(api, owner, monkeypatch):
    session = 'conversation'
    bind_api_session(owner, session)
    owner.runner._evict_cached_agent = lambda _route: None
    store = owner.persistence
    store.sessions.create(NewSession(session_id='foreign', source='local'))
    receipt = store.messages.append_batch(session, [
        NewMessage(role='user', content='keep'), NewMessage(role='assistant', content='ok'),
        NewMessage(role='user', content='replace'), NewMessage(role='assistant', content='done')])
    first, _, target, _ = [int(item.id) for item in receipt.outcomes]
    monkeypatch.setattr(api, '_api_key', 'profile-test-key')
    app = web.Application()
    for method, path, handler in api._http_route_table():
        app.router.add_route(method, path, handler)
    async with TestClient(TestServer(app)) as client:
        route = f'/api/sessions/{session}/rewind'
        headers = {'Authorization': 'Bearer profile-test-key'}
        row = store.sessions.get(session)
        params = dict(request_id='edit', expected_revision=row.runtime_revision,
                      expected_generation=row.runtime_generation, target_message_id=target)
        snapshot = await client.get(f'/api/sessions/{session}', headers=headers)
        session_row = (await snapshot.json())['session']
        assert session_row['runtime_generation'] == params['expected_generation']
        assert session_row['runtime_revision'] == params['expected_revision']
        assert (await client.post(route, json=params)).status == 401
        assert (await client.post('/api/sessions/foreign/rewind', json=params, headers=headers)).status == 404
        assert (await client.post(route, json={**params, 'target_message_id': first}, headers=headers)).status == 409
        response = await client.post(route, json=params, headers=headers)
        assert response.status == 200
        result = await response.json()
        assert result['target_message']['id'] == target
        assert result['rewound_count'] == 2
        store.messages.append_batch(session, [NewMessage(role='user', content='new')])
        replay = await client.post(route, json=params, headers=headers)
        assert await replay.json() == result
        assert [msg.content for msg in store.messages.read_conversation(session)] == ['keep', 'ok', 'new']
