import asyncio
import json
import os
import sys
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_process_inbound_message_use_case
from test_test_send_endpoint import FakeTurnStore, FakeUseCase, _make_app

conversation_id = 'synthetic'
backend = 'memory'


@pytest.fixture(autouse=True, params=['memory', 'redis'] if os.getenv('RUN_REDIS_INTEGRATION') == '1' else ['memory'])
def store_backend(request, monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], 'conversation_id', 'banca-' + uuid4().hex)
    monkeypatch.setattr(sys.modules[__name__], 'backend', request.param)
    observations = []
    original_sync = TestClient.post
    original_async = httpx.AsyncClient.post

    def sync_post(client, url, **kwargs):
        response = original_sync(client, url, **kwargs)
        observations.append(dict(input=kwargs.get('json'), http_status=response.status_code, obtained=response.json()))
        return response

    async def async_post(client, url, **kwargs):
        response = await original_async(client, url, **kwargs)
        observations.append(dict(input=kwargs.get('json'), http_status=response.status_code, obtained=response.json()))
        return response

    monkeypatch.setattr(TestClient, 'post', sync_post)
    monkeypatch.setattr(httpx.AsyncClient, 'post', async_post)
    yield
    request.node.user_properties.append(('observations', json.dumps(observations, ensure_ascii=True)))


def install_store(app):
    if backend == 'memory':
        app.state.turn_store = FakeTurnStore()



class CountingUseCase(FakeUseCase):
    def __init__(self):
        self.calls = 0
        self.active = 0
        self.max_active = 0

    async def execute(self, **kwargs):
        self.calls += 1
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        await asyncio.sleep(.02)
        result = await super().execute(**kwargs)
        self.active -= 1
        return result


def test_banca_same_text_distinct_ids_are_two_turns_and_replay_is_cached():
    use_case = CountingUseCase()
    app = _make_app(turn_wait_seconds=1)
    app.dependency_overrides[get_process_inbound_message_use_case] = lambda: use_case
    payload = dict(conversation_id=conversation_id, text='preciso de pastilha', message_id='m1')
    with TestClient(app) as client:
        install_store(app)
        first = client.post('/test/send', json=payload)
        second = client.post('/test/send', json={**payload, 'message_id': 'm2'})
        replay = client.post('/test/send', json=payload)
        conflict = client.post('/test/send', json={**payload, 'text': 'outro conteudo'})
    assert first.status_code == second.status_code == replay.status_code == 200
    assert first.json() == replay.json()
    assert first.json()['trace_id'] != second.json()['trace_id']
    assert conflict.status_code == 409
    assert use_case.calls == 2


def test_banca_legacy_messages_without_id_are_distinct_turns():
    use_case = CountingUseCase()
    app = _make_app(turn_wait_seconds=1)
    app.dependency_overrides[get_process_inbound_message_use_case] = lambda: use_case
    with TestClient(app) as client:
        install_store(app)
        for _ in range(2):
            assert client.post('/test/send', json={'conversation_id': conversation_id, 'text': 'pastilha'}).status_code == 200
    assert use_case.calls == 2


@pytest.mark.parametrize('payload', [
    {'message_id': ' '}, {'message_id': 'm1'}, {'message_sequence': 1},
    {'message_sequence': -1, 'message_id': 'm1', 'conversation_id': conversation_id},
])
def test_banca_invalid_message_identity_is_rejected(payload):
    app = _make_app()
    with TestClient(app) as client:
        install_store(app)
        assert client.post('/test/send', json={'text': 'pastilha', **payload}).status_code == 422


def test_banca_out_of_order_message_does_not_change_conversation():
    use_case = CountingUseCase()
    app = _make_app(turn_wait_seconds=1)
    app.dependency_overrides[get_process_inbound_message_use_case] = lambda: use_case
    with TestClient(app) as client:
        install_store(app)
        payload = dict(conversation_id=conversation_id, text='pastilha', message_id='m2', message_sequence=2)
        assert client.post('/test/send', json=payload).status_code == 200
        stale = client.post('/test/send', json={**payload, 'message_id': 'm1', 'message_sequence': 1})
        assert stale.status_code == 409
        assert client.post('/test/send', json=payload).status_code == 200
    assert use_case.calls == 1


def test_banca_concurrent_duplicates_run_once_and_distinct_turns_serialize():
    async def scenario():
        use_case = CountingUseCase()
        app = _make_app(turn_wait_seconds=1)
        app.dependency_overrides[get_process_inbound_message_use_case] = lambda: use_case
        async with app.router.lifespan_context(app):
            install_store(app)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url='http://test') as client:
                payload = dict(conversation_id=conversation_id, text='pastilha', message_id='m1')
                replies = await asyncio.gather(*(client.post('/test/send', json=payload) for _ in range(5)))
                assert len({reply.json()['trace_id'] for reply in replies}) == 1
                await asyncio.gather(*(client.post('/test/send', json={**payload, 'message_id': f'm{i}'}) for i in range(2, 5)))
        assert use_case.calls == 4 and use_case.max_active == 1
    asyncio.run(scenario())
