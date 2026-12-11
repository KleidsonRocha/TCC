import asyncio

import httpx
import pytest

from app.core.domain.errors import AgentUnavailableError
from app.core.domain.models import AgentRequestPayload
from app.infra.agent_client_http import HttpAgentClient


@pytest.mark.parametrize('failure', [502, 503, 'read-error'])
def test_response_or_read_failure_does_not_resubmit_inference(failure):
    class Client:
        calls = 0

        async def post(self, *args, **kwargs):
            self.calls += 1
            if failure == 'read-error':
                raise httpx.ReadError('synthetic disconnect after dispatch')
            return httpx.Response(failure)

    agent = HttpAgentClient(agent_url='http://agent.local/respond', timeout_seconds=1, retry_count=2)
    fake = Client()
    agent._client = fake
    payload = AgentRequestPayload.model_validate(dict(trace_id='synthetic', conversation_id='synthetic',
        channel={'name': 'test'}, message={'text': 'pastilha'}, context={'last_messages': []},
        runtime={'locale': 'pt-BR', 'timezone': 'America/Sao_Paulo'}, business={'branch_id': 1}))
    with pytest.raises(AgentUnavailableError):
        asyncio.run(agent.send(payload, 'synthetic'))
    assert fake.calls == 1
