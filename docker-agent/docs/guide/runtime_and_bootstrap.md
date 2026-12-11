# Runtime E Bootstrap

## Versao E Revisao Pos-Banca

python -m scripts.catalog.validate_catalog_sources confere fontes e exporta
requisitos, lacunas e checksums com --output. O loader registra hash do catalogo
carregado; familias sem regra explicita nao liberam busca ate curadoria.
Aliases populares ambiguos pedem componente/funcao. Alterar CSV nao atualiza
sozinho banco existente. A revisao de 11/12/2026 fez somente preview com rollback.


## Objetivo

Este guia resume como o ambiente sobe, como o catalogo deterministico nasce no Postgres e quais arquivos formam o runtime minimo do projeto.

## Runtime

Os arquivos centrais de execucao estao em:

- `app/`
- `docker-compose.yml`
- `.env`

Isso cobre:
- subida do `docker-agent`
- integracao com `ollama`
- leitura do catalogo no Postgres
- fluxo `/respond`
- decisao entre `ask`, `search` e `handoff`

## Seguranca E Prontidao

Em `APP_ENV=production`, a API nao inicia sem `REVIEW_API_KEY` e
`RESPOND_GATEWAY_API_KEY`. A primeira protege `/review/*` pelo header
`X-Review-Key`; a segunda protege historico e `ConversationState` enviados a
`/respond` pelo header `X-Agent-Gateway-Key`. O `docker-comm` deve receber o
mesmo segundo valor em `AGENT_GATEWAY_API_KEY`.

Os limites de entrada sao 2.000 caracteres por mensagem, 20 mensagens de
historico, 10 itens por estado e 50 candidatos guardados para desambiguacao.
`GET /health` nao consulta dependencias. `GET /ready` verifica catalogo, ERP
habilitado e Ollama, com `READINESS_TIMEOUT_S` por dependencia; `503` significa
`degraded`, sem impedir que `/health` continue respondendo.

## Portas Da VPS

Na VPS, Nginx e o unico ponto publico da stack. O Compose fixa em
`127.0.0.1` as portas de manutencao do agente (`8001`), catalogo (`5433`),
Ollama (`11434`), `docker-comm` e Streamlit (`8501`). Redis nao publica porta
no host: os containers o acessam pela rede Docker. O Nginx do chat continua
encaminhando para `127.0.0.1:8501`.

A conexao ao ERP quente e de saida, iniciada pelo `docker-agent`; nao exige
porta `5430` no Nginx nem regra de entrada na VPS.

## Bootstrap Do Catalogo

A fonte operacional do schema e:

- `db/init/pre_search_init.sql`

Os dados de bootstrap ficam em:

- `db/init/csv/`

Uso pratico:
- `db/init/csv/` contem os seeds reais consumidos pelo banco
- `pre_search_part_alias.csv` concentra cobertura lexical curada
- `pre_search_variant_alias.csv` concentra aliases de versao por modelo;
  o bootstrap os grava em `pre_search_variant_alias`. A extracao preserva
  versoes explicitas como Onix JOY e Parati SURF e a busca valida a aplicacao
  na mesma linha de modelo/ano, sem inferir ano pelo alias.
- `vehicle_model_brand.csv` e a fonte curada da relacao modelo→montadora; o
  bootstrap liga cada registro correspondente em `pre_search_model.brand_id`
  ao registro de `pre_search_brand`
- qualquer mudanca estrutural de catalogo deve ser refletida no SQL consolidado e nos CSVs de bootstrap
- para reaplicar aliases/regras em volume existente, usar o atualizador transacional com preview; nao recriar volumes

O vinculo modelo→montadora faz parte do proprio `pre_search_init.sql`; nao
existe SQL auxiliar nem dependencia de ordem entre arquivos. Reiniciar o
container com o mesmo volume nao recria nem perde o catalogo. Para reaplicar
todo o catalogo em um volume ja existente, execute o SQL consolidado dentro do
container Postgres depois de atualizar o checkout:

```bash
docker compose exec -T --user postgres presearch-db sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -f /docker-entrypoint-initdb.d/pre_search_init.sql'
```

Para aplicar aliases versionados de peca/versao e curadoria de familias em volume
existente, use `python -m scripts.catalog.apply_catalog_alias_updates` para
validar com rollback e depois repita com `--apply`. O script usa o schema do
SQL consolidado, atualiza em transacao e preserva catalogo restante, snapshot,
fila, datasets e estados. Reinicie o agente para reler o catalogo.

Os CSVs `pre_search_family_concept.csv`, `pre_search_alias_decision.csv` e
`pre_search_family_scope.csv` sao a origem da curadoria. Alimentam
`pre_search_family_concept`, `pre_search_alias_decision` e
`pre_search_part_family_scope`, tanto no bootstrap quanto no atualizador.
Conceitos/aliases nao alteram as views do ERP. Um alias compartilhado nao
herda classificacoes de outra familia; somente scopes explicitos as ampliam.
Regras vazias no CSV preservam a regra existente; valores booleanos alteram
somente a familia indicada. Nao executar o bootstrap inteiro para este lote.

Antes de ampliar o seed, gere a fila de revisao sem atribuir marcas por
heuristica:

```bash
python -m scripts.catalog.generate_model_brand_review
```

O resultado fica em `.tmp/catalog/model_brand_review.csv`, ordenado pela
recorrencia do modelo em `engine_option.csv`. Revise a montadora e promova
somente registros confirmados para `vehicle_model_brand.csv`.

Se a fila preenchida usar IDs do `pre_search_brand` local, exporte-os e importe
a revisao pelo utilitario. O seed final recebe nomes de montadora, portanto
continua portavel entre bancos:

```bash
docker exec presearch-db psql -U presearch -d presearch -At -F ',' \
  -c 'SELECT id, name FROM pre_search_brand ORDER BY id' \
  > .tmp/catalog/pre_search_brand_ids.csv
python -m scripts.catalog.import_model_brand_review \
  --review .tmp/catalog/model_brand_review_preenchido.csv \
  --brand-ids .tmp/catalog/pre_search_brand_ids.csv \
  --apply
```

## Bootstrap Da Busca Local

O fallback ERP usa o contrato v2 em `soccol.item_search_candidates` e
`soccol.item_search_applications`. O bloco `ERP FALLBACK V2` de
`db/init/pre_search_init.sql` carrega os dois CSVs
comprimidos de `db/init/fallback/v2/`, valida seus checksums e mantem uma chave
estrangeira entre aplicacao e item. O snapshot deve estar presente antes de
inicializar um volume novo. O antigo CSV agregado nao e aceito pelo runtime v2.

Para atualizar somente a busca em volume existente, use
`python -m scripts.erp.install_search_snapshot --apply` no container. O
instalador valida em schema separado e preserva as tabelas anteriores em um
schema de backup; nao e preciso recriar o volume nem perder a fila de revisao.
Sem `--apply`, a validacao termina com rollback.

O DDL do ERP externo e administrado no banco quente, fora do Git deste projeto.
Consulte [integracao ERP](erp_search_integration.md) e
[comandos de operacao](operational_commands.md#busca-erp-v2-e-snapshot-local).

## Fine-Tuning

O fluxo de dataset e treino vive em:

- `scripts/training/`
- `trainer/`
- `docs/training/pre_search_fine_tuning.md`

## Comandos

Para operacao do dia a dia:

- `operational_commands.md`

## Fluxo Funcional

Para entender o caminho de texto livre ate pergunta ou pesquisa:

- `pre_search_runtime_flow.md`
