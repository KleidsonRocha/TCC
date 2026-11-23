# Comparativo De Modelos - 2026-04-17

## Escopo

Comparacao executada em cima de:

- bateria real `scripts/eval/run_real_respond_battery.py`
- MVP offline + golden set via `scripts/eval/generate_eval_report.py --skip-num-predict-sweep --skip-real-battery`

Modelos com bateria real completa:

- `qwen2.5:7b`
- `qwen3:8b`
- `llama3.1:8b`

Modelo nao concluido:

- `gemma3:12b`
  Motivo: latencia operacional muito alta; durante a execucao os casos observados entraram em faixa de aproximadamente `185-203 s` por chamada, o que projeta mais de `2h30` para a bateria completa de 50 casos.

## Tabela Consolidada

| Modelo | MVP Decision % | MVP Slot % | MVP Next Q % | Golden Pass % | Golden Decision % | Golden Criteria % | Golden Missing % | Golden Next Q % | Golden Avg ms | Golden P95 ms | Real HTTP 200 | Real show_items | Real handoff | Real Avg ms | Real Max ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `qwen2.5:7b` | 35.0 | 71.7 | 25.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 33496.07 | 37864.1 | 48 | 24 | 6 | 55237.99 | 94062.2 |
| `qwen3:8b` | 15.0 | 67.92 | 25.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 45242.11 | 49567.98 | 48 | 21 | 5 | 45987.43 | 76402.47 |
| `llama3.1:8b` | 20.0 | 67.92 | 31.25 | 84.62 | 100.0 | 100.0 | 83.33 | 84.62 | 39900.92 | 53942.87 | 48 | 20 | 6 | 43567.39 | 78733.6 |

## Leitura Objetiva

- `qwen2.5:7b`
  - Melhor desempenho no MVP offline entre os tres.
  - Empata com `qwen3:8b` no golden set.
  - Foi o mais lento na bateria real completa.

- `qwen3:8b`
  - Empata com `qwen2.5:7b` no golden set, sem perda nessa bateria controlada.
  - Foi claramente mais rapido no fluxo real que `qwen2.5:7b`.
  - Reduziu `handoff` de `6` para `5`.
  - No MVP offline caiu mais do que o baseline, indicando necessidade de recalibrar prompt/regras se a troca virar definitiva.

- `llama3.1:8b`
  - Foi o mais rapido entre os tres que fecharam a bateria real.
  - Piorou no golden set, caindo para `84.62%` de `case_pass`.
  - Os erros residuais apareceram principalmente em `missing_fields` e `next_question_key`.
  - Nos logs/offline apareceram sinais de comportamento menos confiavel, como montar `part_query` textual demais ou sugerir `part_code` inventado no bruto antes da validacao final.

## Recomendacao

Se o criterio principal for equilibrio entre qualidade e operacao:

1. `qwen3:8b`
2. `qwen2.5:7b`
3. `llama3.1:8b`

Justificativa:

- `qwen3:8b` manteve `100%` no golden set e melhorou sensivelmente a latencia real frente ao baseline.
- `qwen2.5:7b` continua sendo o baseline mais seguro no estado atual do projeto, especialmente pelo MVP offline melhor.
- `llama3.1:8b` e atraente em latencia, mas perdeu confiabilidade no benchmark controlado.
- `gemma3:12b` nao se mostrou operacionalmente viavel para essa bateria no hardware/stack atual.

## Artefatos

- `qwen2.5:7b`
  - `.tmp/model_comparison_2026-04-17/qwen2_5_7b/real_battery.json`
  - `.tmp/model_comparison_2026-04-17/qwen2_5_7b/real_battery.md`
  - `.tmp/model_comparison_2026-04-17/qwen2_5_7b/eval_report.json`
  - `.tmp/model_comparison_2026-04-17/qwen2_5_7b/eval_report.md`

- `qwen3:8b`
  - `.tmp/model_comparison_2026-04-17/qwen3_8b/real_battery.json`
  - `.tmp/model_comparison_2026-04-17/qwen3_8b/real_battery.md`
  - `.tmp/model_comparison_2026-04-17/qwen3_8b/eval_report.json`
  - `.tmp/model_comparison_2026-04-17/qwen3_8b/eval_report.md`

- `llama3.1:8b`
  - `.tmp/model_comparison_2026-04-17/llama3_1_8b/real_battery.json`
  - `.tmp/model_comparison_2026-04-17/llama3_1_8b/real_battery.md`
  - `.tmp/model_comparison_2026-04-17/llama3_1_8b/eval_report.json`
  - `.tmp/model_comparison_2026-04-17/llama3_1_8b/eval_report.md`
