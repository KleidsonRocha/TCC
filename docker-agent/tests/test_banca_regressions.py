"""Synthetic cases from the final defense; no live LLM or customer data."""
import asyncio
import csv
import logging
import json
from dataclasses import replace
from pathlib import Path

import pytest

from app.api.schemas.contract_v1 import AgentRequestV1
from app.config import Settings
from app.core.domain.models import ConversationState, ItemSearchResult, PartItem
from app.core.domain.pre_search import SearchCriteria
from app.core.usecases.process_agent_request import ProcessAgentRequestUseCase
from app.infra.pre_search_dictionary_extractor import DictionaryPreSearchExtractor
from app.infra.pre_search_family_curation import curate_catalog
from app.infra.pre_search_validator_llm import LLMPreSearchValidator
from test_request_identity_follow_up import catalog as original_catalog


observations = []


@pytest.fixture(autouse=True)
def record_case_observations(request):
    observations.clear()
    yield
    if observations:
        request.node.user_properties.append(('observations', json.dumps(observations, ensure_ascii=True)))


@pytest.fixture
def catalog(original_catalog):
    decisions = list(csv.DictReader(Path('db/init/csv/pre_search_alias_decision.csv').open(encoding='utf-8')))
    # Apply only the new ambiguity decisions to this small controlled catalog.
    decisions = [row for row in decisions if row['alias_normalized'] in {'burrinho', 'burrinhos', 'cebolao', 'ceboloes'}]
    return curate_catalog(replace(original_catalog,
        model_aliases={**original_catalog.model_aliases, 'ONIX': ('onix',), 'CORSA': ('corsa',)},
        needs_position={'pastilhas de freio'}), [], decisions)


@pytest.fixture
def validator(catalog):
    validator = LLMPreSearchValidator(settings=Settings(CATALOG_DB_ENABLED=False),
        catalog=catalog, logger=logging.getLogger('banca'))
    validator._post_chat_or_generate = lambda **kw: pytest.fail('Unexpected residual LLM')
    return validator


class Tools:
    def __init__(self):
        self.calls = []

    def search_parts(self, query, branch_id, criteria):
        self.calls.append(criteria)
        return [PartItem(item_id='SYNTHETIC-1', title='Produto sintetico', score=.8)]


class Recorder:
    def record_interaction(self, **kwargs):
        pass


def execute(validator, text, state=None, history=None):
    tools = Tools()
    use_case = ProcessAgentRequestUseCase(tools=tools, pre_search_validator=validator,
        settings=Settings(PRE_SEARCH_REVIEW_CAPTURE_ENABLED=False),
        logger=logging.getLogger('banca'), review_recorder=Recorder())
    payload = AgentRequestV1.model_validate(dict(schema_version='1.0', trace_id='synthetic',
        conversation_id='synthetic', message={'text': text}, business={'branch_id': 1},
        context={'last_messages': history or [], 'conversation_state': state}))
    result = asyncio.run(use_case.execute(payload))
    observations.append(dict(input=text, incoming_criteria=state.criteria.model_dump() if state else None,
        searched_criteria=[criteria.model_dump() for criteria in tools.calls],
        catalog_version=getattr(validator, 'catalog_version', None),
        tool_trace=result.tool_trace.model_dump(),
        obtained_criteria=result.conversation_state.criteria.model_dump() if result.conversation_state else None,
        actions=result.actions, handoff=result.handoff.required))
    return result, tools


@pytest.mark.parametrize('text,field,expected', [
    ('Preciso de pastilha dianteira para Onix 2018 1.4. Perdao, quero a traseira.', 'position', 'rear'),
    ('pastilha dianteira Onix 2018 1.4, corrigindo motor 1.0', 'engine', '1.0'),
    ('pastilha dianteira Onix 2018 1.4, na verdade Corsa 2010 1.6', 'vehicle_model', 'CORSA'),
    ('pastilha dianteira Onix 2018 1.4, corrigindo ano 2019', 'vehicle_year', 2019),
])
def test_banca_inline_correction_replaces_one_attribute(validator, text, field, expected):
    result, tools = execute(validator, text)
    assert len(tools.calls) == 1
    criteria = tools.calls[0]
    assert getattr(criteria, field) == expected
    assert criteria.part_query == 'pastilhas de freio'
    if field == 'position':
        assert (criteria.vehicle_model, criteria.vehicle_year, criteria.engine) == ('ONIX', 2018, '1.4')
    if field == 'vehicle_year':
        assert criteria.engine is None


@pytest.mark.parametrize('text,field,expected', [
    ('traseira', 'position', 'rear'), ('Perdao, quero a traseira', 'position', 'rear'),
    ('1.0', 'engine', '1.0'), ('2019', 'vehicle_year', 2019),
    ('Corsa 2010 1.6', 'vehicle_model', 'CORSA'),
])
def test_banca_short_correction_replaces_state_and_old_history(validator, text, field, expected):
    criteria = SearchCriteria(part_query='pastilhas de freio', vehicle_model='ONIX', vehicle_year=2018,
        engine='1.4', position='front')
    result, tools = execute(validator, text, ConversationState(criteria=criteria, last_decision='search'),
        [{'role': 'user', 'text': 'pastilha dianteira Onix 2018 1.4'}])
    assert len(tools.calls) == 1
    assert getattr(tools.calls[0], field) == expected


def test_banca_history_uses_latest_user_correction_and_ignores_assistant(catalog):
    criteria = DictionaryPreSearchExtractor(catalog=catalog).extract('traseira', last_messages=[
        {'role': 'user', 'text': 'pastilha dianteira Onix 2018 1.4'},
        {'role': 'user', 'text': 'corrigindo 2019 motor 1.0'},
        {'role': 'assistant', 'text': 'Corsa 2000 motor 2.0'},
    ])
    observations.append(dict(input='traseira', obtained_criteria=criteria.model_dump(), context='Historico sintetico de dois turnos de usuario e um de assistant descrito no teste'))
    assert (criteria.vehicle_model, criteria.vehicle_year, criteria.engine, criteria.position) == ('ONIX', 2019, '1.0', 'rear')


def test_banca_vehicle_change_requires_new_application(validator):
    criteria = SearchCriteria(part_query='radiador', vehicle_model='ONIX', vehicle_year=2018, engine='1.4')
    result, tools = execute(validator, 'corrigindo Corsa', ConversationState(criteria=criteria, last_decision='search'))
    assert not tools.calls
    assert result.conversation_state.criteria.vehicle_model == 'CORSA'
    assert result.conversation_state.criteria.engine is None
    assert result.conversation_state.criteria.vehicle_year is None


def test_banca_correction_changes_only_active_item_and_invalidates_its_products(validator):
    sibling = SearchCriteria(part_query='radiador', vehicle_model='GOL', vehicle_year=2010, engine='1.0')
    active = SearchCriteria(part_query='pastilhas de freio', vehicle_model='ONIX', vehicle_year=2018, position='front')
    product = PartItem(item_id='SIBLING', title='Radiador sintetico', score=.9)
    state = ConversationState(criteria=active, items=[sibling, active], active_item_index=1,
        item_results=[ItemSearchResult(item=sibling, status='found', products=[product]),
                      ItemSearchResult(item=active, status='found', products=[product])], last_decision='search')
    result, tools = execute(validator, 'traseira', state)
    assert len(tools.calls) == 1 and tools.calls[0].position == 'rear'
    assert result.conversation_state.items[0] == sibling
    assert result.conversation_state.items[1].position == 'rear'
    assert result.item_results[0].products == [product]
    assert result.item_results[1].products[0].item_id == 'SYNTHETIC-1'


@pytest.mark.parametrize('alias', ['burrinho', 'burrinhos', 'cebolao', 'ceboloes', 'cebol\u00e3o', 'cebol\u00f5es'])
def test_banca_popular_terms_ask_before_search_or_llm(validator, alias):
    result, tools = execute(validator, 'Preciso de um ' + alias + ' para o meu carro')
    assert not tools.calls
    assert result.actions[0]['key'] == 'part_query'
    assert 'funcao' in result.reply_text


def test_banca_mandatory_engine_is_asked_before_product_search(validator):
    result, tools = execute(validator, 'radiador Onix 2018')
    assert not tools.calls
    assert result.actions[0]['key'] == 'engine'


def test_banca_unknown_engine_handoff_preserves_confirmed_context(validator):
    state = ConversationState(criteria=SearchCriteria(part_query='radiador', vehicle_model='ONIX', vehicle_year=2018),
        pending_slot='engine', last_decision='ask')
    result, tools = execute(validator, 'nao sei a motorizacao', state)
    assert not tools.calls and result.handoff.required
    assert result.conversation_state.criteria.vehicle_model == 'ONIX'


def test_banca_family_without_reviewed_rule_never_searches(catalog):
    validator = LLMPreSearchValidator(settings=Settings(CATALOG_DB_ENABLED=False),
        catalog=replace(catalog, unreviewed_families={'radiador'}), logger=logging.getLogger('banca'))
    validator._post_chat_or_generate = lambda **kw: pytest.fail('Unreviewed rule reached LLM')
    result, tools = execute(validator, 'radiador Onix 2018 motor 1.4')
    assert result.handoff.required and not tools.calls
    gate = validator.validate_item_for_search(SearchCriteria(part_query='radiador', vehicle_model='ONIX',
        vehicle_year=2018, engine='1.4'), message_text='radiador Onix 2018 motor 1.4')
    assert gate.decision == 'handoff'
