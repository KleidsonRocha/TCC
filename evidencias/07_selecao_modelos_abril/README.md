# Tabela 10 — seleção histórica de modelos, abril/2026

Os relatórios originais de 17/04/2026 estão em [fontes_modelos](fontes_modelos/).
O [comparativo original](fontes_modelos/comparison_original_20260417.md) contém
a recomendação da época; [métricas e condições](metricas_e_condicoes.json) e
[CSV](metricas_modelos.csv) são a consolidação documental preparada em 17/11.
Não se trata de nova execução nem de avaliação da versão final de outubro.

| Modelo | Decisão MVP (20) | Golden (13) | Média ponta a ponta (50 entradas) |
|---|---:|---:|---:|
| Qwen2.5:7B | 35% | 13/13 | 55,238 s |
| Qwen3:8B | 15% | 13/13 | 45,987 s |
| Llama3.1:8B | 20% | 11/13 | 43,567 s |
| Gemma3:12B | Não concluído | Não concluído | Sem média comparável |

Cada bateria ponta a ponta preserva 50 registros: 48 HTTP 200 e dois controles
negativos HTTP 400. A média acima inclui as 50 entradas. Os três conjuntos
preservam os mesmos identificadores e mensagens. O MVP e o golden são protocolos
distintos, sem equivalência com uma taxa de acerto comercial.

## Condições e limites

- Registrados: Ollama em Docker, `num_predict=220`, catálogo e ERP habilitados.
- Não preservados integralmente: hardware exato, digests/quantização dos modelos,
  contexto, temperatura, threads, commit/snapshot e controles de aquecimento/cache.
- MVP: agregado e exemplos de falhas disponíveis, sem saídas completas dos 20
  casos para uma recomputação independente de todos os rótulos.
- Golden: 13 resultados individuais por modelo, com aprovação e latência.
- Ponta a ponta: 50 registros individuais por modelo, com mensagens, respostas e tempo.
- Gemma: somente relato histórico de interrupção após chamadas de aproximadamente
  185–203 s; não há bateria completa ou acurácia comparável.

Qwen2.5 foi mantido como baseline conservador por ter melhor decisão/extração
no MVP e empatar no golden. Não foi o mais rápido. O relatório original recomenda
Qwen3 para equilíbrio entre qualidade e operação; essa recomendação está preservada,
sem reescrever o resultado para justificar retrospectivamente uma escolha universal.

```text
python -X utf8 evidencias/reproducao/conferir_selecao_modelos.py
```

O conferidor reconta o golden, recalcula médias e compara as entradas ponta a
ponta. Para o MVP, apenas confere o agregado contra a consolidação documental.
Não recupera condições ausentes nem realiza inferência.

## Referência na Tabela 13 do artigo

A linha “Modelos e fine-tuning” da Tabela 13 aponta para `03_fine_tuning/`.
O [índice desse diretório](../03_fine_tuning/README.md) também referencia este
conjunto de abril, separando-o do experimento LoRA de 19/10. Para um link direto
na próxima edição do artigo, acrescente `evidencias/07_selecao_modelos_abril/`
à mesma linha. O artigo e os slides recebidos não foram editados nesta revisão.
