"""Conferência parcial da Tabela 10 a partir dos registros históricos de abril.

Não reexecuta modelos; MVP é transcrito do agregado, pois faltam saídas completas.
"""
from __future__ import annotations

from collections import Counter
import json
import math
from pathlib import Path
from statistics import mean


def verify(evidence=None):
    evidence = Path(evidence) if evidence else Path(__file__).resolve().parents[1]
    source = evidence / '07_selecao_modelos_abril'
    consolidated = json.loads((source / 'metricas_e_condicoes.json').read_text(encoding='utf-8'))
    folders = ['qwen2_5_7b', 'qwen3_8b', 'llama3_1_8b']
    result = []
    requests = []
    for folder, expected in zip(folders, consolidated['models_complete'], strict=True):
        root = source / 'fontes_modelos' / folder
        report = json.loads((root / 'eval_report.json').read_text(encoding='utf-8'))
        battery = json.loads((root / 'real_battery.json').read_text(encoding='utf-8'))
        golden = report['golden_benchmark']
        cases = golden['cases']
        assert len(cases) == golden['cases_total'] == expected['golden_cases'] == 13
        assert sum(c['case_pass'] for c in cases) == expected['golden_passes']
        assert math.isclose(100 * sum(c['case_pass'] for c in cases) / len(cases), golden['case_pass_pct'], abs_tol=.005)
        assert math.isclose(mean(c['latency_ms'] for c in cases), golden['latency_avg_ms'], abs_tol=.005)
        assert math.isclose(golden['latency_avg_ms'] / 1000, expected['golden_mean_s'], abs_tol=.00001)
        assert len(battery) == expected['real_cases'] == 50
        assert Counter(c['status_code'] for c in battery) == {200: 48, 400: 2}
        elapsed = mean(c['elapsed_ms'] for c in battery) / 1000
        assert math.isclose(elapsed, expected['real_mean_s'], abs_tol=.00001)
        assert report['mvp_eval']['dataset_size'] == expected['mvp_cases'] == 20
        assert report['mvp_eval']['decision_accuracy_pct'] == expected['mvp_decision_pct']
        assert report['mvp_eval']['slot_extraction_accuracy_pct'] == expected['mvp_slot_pct']
        assert report['settings'] == expected['settings_recorded']
        requests.append([(c['case_id'], c['request']['message']['text']) for c in battery])
        result.append({'model': expected['model'], 'golden_passes': expected['golden_passes'],
                       'golden_cases': 13, 'endpoint_cases': 50, 'endpoint_mean_s': elapsed,
                       'mvp_full_recalculation': False})
    assert requests[0] == requests[1] == requests[2], 'Different endpoint cases/messages'
    assert consolidated['gemma3_12b']['completed'] is False
    assert consolidated['gemma3_12b']['comparable_accuracy'] is None
    return {'models': result, 'gemma_complete': False,
            'scope': 'Archived golden recount and endpoint means; MVP aggregate cross-check only. No new inference.'}


if __name__ == '__main__':
    print(json.dumps(verify(), ensure_ascii=False, indent=2))
