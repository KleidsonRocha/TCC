# Relatorio Completo De Avaliacao

## Escopo

Este relatorio consolida os dois fluxos principais de avaliacao do projeto:

- avaliacao offline do validador/LLM
- bateria real do endpoint `/respond`

## Configuracao

- `llm_model`: `llama3.1:8b`
- `llm_num_predict`: `220`
- `llm_base_url`: `http://ollama:11434`
- `catalog_db_enabled`: `True`

## MVP Offline

- dataset: `docs/assets/datasets/pre_search_eval_dataset_mvp.json`
- dataset_size: `20`
- decision_accuracy_pct: `20.0`
- slot_extraction_accuracy_pct: `67.92`
- next_question_utility_pct: `31.25`
- amostra de falhas:
  - pergunta=`bandenja ecosport 2008` | expected=`search` | actual=`ask`
  - pergunta=`bandeja ecosport` | expected=`search` | actual=`ask`
  - pergunta=`bandeja esq ecosport 2008` | expected=`search` | actual=`ask`
  - pergunta=`filtro oleo gol 2015` | expected=`search` | actual=`ask`
  - pergunta=`filtro ar gol` | expected=`search` | actual=`search`
  - pergunta=`pastilha freio onix 2018` | expected=`search` | actual=`ask`
  - pergunta=`amortecedor corolla 2014 dianteiro` | expected=`search` | actual=`ask`
  - pergunta=`coxim motor civic` | expected=`search` | actual=`ask`
  - pergunta=`bomba combustivel s10 2012` | expected=`search` | actual=`ask`
  - pergunta=`rolamento roda palio 2009` | expected=`search` | actual=`ask`

## Golden Benchmark

- dataset: `docs/assets/datasets/pre_search_num_predict_golden_set.json`
- cases_total: `13`
- case_pass_pct: `84.62`
- decision_accuracy_pct: `100.0`
- criteria_accuracy_pct: `100.0`
- missing_fields_accuracy_pct: `83.33`
- next_question_key_accuracy_pct: `84.62`
- latency_avg_ms: `39900.92`
- latency_p50_ms: `38224.69`
- latency_p95_ms: `53942.87`

## Operacao Recomendada

Use apenas dois entrypoints operacionais em `scripts/eval/`:

- `generate_eval_report.py` para consolidar avaliacao offline e, opcionalmente, resumir a bateria real
- `run_real_respond_battery.py` para testar a API real e gerar evidencias de ponta a ponta

