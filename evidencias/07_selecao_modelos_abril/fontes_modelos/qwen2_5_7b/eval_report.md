# Relatorio Completo De Avaliacao

## Escopo

Este relatorio consolida os dois fluxos principais de avaliacao do projeto:

- avaliacao offline do validador/LLM
- bateria real do endpoint `/respond`

## Configuracao

- `llm_model`: `qwen2.5:7b`
- `llm_num_predict`: `220`
- `llm_base_url`: `http://ollama:11434`
- `catalog_db_enabled`: `True`

## MVP Offline

- dataset: `docs/assets/datasets/pre_search_eval_dataset_mvp.json`
- dataset_size: `20`
- decision_accuracy_pct: `35.0`
- slot_extraction_accuracy_pct: `71.7`
- next_question_utility_pct: `25.0`
- amostra de falhas:
  - pergunta=`bandenja ecosport 2008` | expected=`search` | actual=`ask`
  - pergunta=`bandeja ecosport` | expected=`search` | actual=`ask`
  - pergunta=`bandeja esq ecosport 2008` | expected=`search` | actual=`ask`
  - pergunta=`filtro oleo gol 2015` | expected=`search` | actual=`ask`
  - pergunta=`filtro ar gol` | expected=`search` | actual=`ask`
  - pergunta=`pastilha freio onix 2018` | expected=`search` | actual=`ask`
  - pergunta=`amortecedor corolla 2014 dianteiro` | expected=`search` | actual=`ask`
  - pergunta=`coxim motor civic` | expected=`search` | actual=`ask`
  - pergunta=`bomba combustivel s10 2012` | expected=`search` | actual=`ask`
  - pergunta=`rolamento roda palio 2009` | expected=`search` | actual=`ask`

## Golden Benchmark

- dataset: `docs/assets/datasets/pre_search_num_predict_golden_set.json`
- cases_total: `13`
- case_pass_pct: `100.0`
- decision_accuracy_pct: `100.0`
- criteria_accuracy_pct: `100.0`
- missing_fields_accuracy_pct: `100.0`
- next_question_key_accuracy_pct: `100.0`
- latency_avg_ms: `33496.07`
- latency_p50_ms: `32828.35`
- latency_p95_ms: `37864.1`

## Bateria Real

- origem: `.tmp/model_comparison_2026-04-17/qwen2_5_7b/real_battery.json`
- cases_total: `50`
- http_200: `48`
- errors: `2`
- request_info_cases: `18`
- show_items_cases: `24`
- handoff_cases: `6`
- latency_avg_ms: `55237.99`
- latency_max_ms: `94062.2`
- categories: `{'complete': 5, 'typo_complete': 4, 'complete_alias': 7, 'partial': 13, 'partial_generic': 2, 'follow_up': 14, 'follow_up_text_engine': 1, 'validation_error': 2, 'typo_partial': 2}`
- amostra de casos:
  - `case_001` | `complete` | status=`200` | handoff=`False` | show_items=`10`
  - `case_002` | `complete` | status=`200` | handoff=`False` | show_items=`10`
  - `case_003` | `typo_complete` | status=`200` | handoff=`False` | show_items=`10`
  - `case_004` | `complete_alias` | status=`200` | handoff=`False` | show_items=`10`
  - `case_005` | `complete` | status=`200` | handoff=`False` | show_items=`8`
  - `case_006` | `typo_complete` | status=`200` | handoff=`False` | show_items=`8`
  - `case_007` | `complete_alias` | status=`200` | handoff=`False` | show_items=`8`
  - `case_008` | `complete_alias` | status=`200` | handoff=`False` | show_items=`8`
  - `case_009` | `complete` | status=`200` | handoff=`False` | show_items=`10`
  - `case_010` | `typo_complete` | status=`200` | handoff=`False` | show_items=`10`
  - `case_011` | `complete_alias` | status=`200` | handoff=`False` | show_items=`10`
  - `case_012` | `complete_alias` | status=`200` | handoff=`False` | show_items=`10`
  - `case_013` | `complete` | status=`200` | handoff=`False` | show_items=`10`
  - `case_014` | `complete_alias` | status=`200` | handoff=`False` | show_items=`10`
  - `case_015` | `complete_alias` | status=`200` | handoff=`False` | show_items=`10`

## Operacao Recomendada

Use apenas dois entrypoints operacionais em `scripts/eval/`:

- `generate_eval_report.py` para consolidar avaliacao offline e, opcionalmente, resumir a bateria real
- `run_real_respond_battery.py` para testar a API real e gerar evidencias de ponta a ponta

