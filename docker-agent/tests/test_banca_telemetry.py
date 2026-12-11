import json
import logging
from dataclasses import replace

from app.infra.logger import JsonFormatter
from scripts.eval.summarize_telemetry import summarize
from test_banca_regressions import catalog, validator, original_catalog, execute


def test_catalog_version_changes_with_rules_but_is_stable_for_set_order(catalog):
    assert catalog.fingerprint() == replace(catalog, needs_engine=set(reversed(sorted(catalog.needs_engine)))).fingerprint()
    assert catalog.fingerprint() != replace(catalog, needs_engine=catalog.needs_engine | {'pastilhas de freio'}).fingerprint()


def test_metrics_count_deterministic_ask_without_logging_customer_data(validator, caplog):
    with caplog.at_level(logging.INFO, logger='banca'):
        execute(validator, 'radiador Onix 2018')
    record = next(record for record in caplog.records if record.msg == 'agent_turn_metrics')
    assert record.path == 'deterministic_ask'
    assert record.llm_residual == record.search == record.handoff == 0
    assert record.catalog_version == validator.catalog_version
    serialized = JsonFormatter().format(record)
    assert 'Onix' not in serialized and 'radiador' not in serialized and 'synthetic' not in serialized


def test_telemetry_separates_catalog_versions_and_requires_twenty_samples_for_p95():
    rows = [json.dumps(dict(message='agent_turn_metrics', path='llm', catalog_version='a',
        latency_ms=value, llm_residual=1, search=1)) for value in range(1, 21)]
    rows += [json.dumps(dict(message='agent_turn_metrics', path='deterministic_ask', catalog_version='b', latency_ms=2))]
    report = summarize(rows + ['invalid', 'null'])
    assert report[0]['samples'] == report[0]['llm_residual'] == 20
    assert report[0]['median_ms'] == 10.5 and report[0]['p95_ms'] == 19
    assert report[1]['p95_ms'] is None and report[1]['deterministic_ask'] == 1


def test_metrics_count_residual_llm_attempt_even_when_it_returns_a_question(validator, caplog):
    validator._post_chat_or_generate = lambda **kw: ({'message': {'content': json.dumps({
        'decision': 'ask', 'criteria': {'part_query': 'radiador', 'vehicle_model': 'ONIX', 'vehicle_year': 2018},
        'missing_fields': ['engine'], 'confidence': .9})}}, '/api/chat')
    with caplog.at_level(logging.INFO, logger='banca'):
        execute(validator, 'radiadpr Onix 2018')
    record = next(record for record in caplog.records if record.msg == 'agent_turn_metrics')
    assert record.path == 'llm' and record.llm_residual == 1 and record.search == 0


def test_json_log_never_serializes_message_filters_products_or_exception_text():
    record = logging.LogRecord('app', logging.ERROR, '', 0, 'safe_event', (), None)
    record.criteria = {'customer': 'PRIVATE', 'price': 'COMMERCIAL'}
    record.conversation_id = 'PRIVATE'
    try:
        raise RuntimeError('PRIVATE password')
    except RuntimeError:
        import sys
        record.exc_info = sys.exc_info()
    result = JsonFormatter().format(record)
    assert 'PRIVATE' not in result and 'COMMERCIAL' not in result and 'password' not in result
    assert json.loads(result)['error_type'] == 'RuntimeError'
