# Adaptações após a banca

As alterações descritas neste documento foram verificadas em 11/12/2026.
Os resultados e os procedimentos de reprodução estão em
[RESULTADO_TESTES.md](RESULTADO_TESTES.md).

## 1. Contexto conversacional

A correção de um atributo substitui seu valor anterior. O extrator percorre as
mensagens do usuário em ordem e reconhece expressões como `perdão`,
`corrigindo` e `na verdade`, inclusive na mesma frase. A peça e os atributos
que não foram corrigidos permanecem no contexto.

Quando um filtro muda, os candidatos e os resultados recuperados para o item
ativo são invalidados. Em pedidos com várias peças, os demais itens conservam
seus critérios e resultados.

A troca do modelo do veículo elimina ano, motor, versão, combustível e
transmissão herdados. A troca do ano elimina motor e versão herdados. Os valores
informados na correção passam a valer na nova consulta. Respostas que contêm
`4X4` ou `460` continuam sendo interpretadas no contexto da pergunta de versão
ou motorização, sem substituir o modelo do veículo.

Exemplo:

> Preciso de pastilha dianteira para Onix 2018 1.4. Perdão, quero a traseira.

Nesse caso, a busca utiliza `position=rear` e mantém o veículo informado.

## 2. Identificação e processamento das mensagens

O endpoint `POST /test/send` recebe o `message_id` da mensagem de origem.
A identificação do turno combina origem, conversa e ID. O conteúdo, a filial
e a sequência são usados para detectar conflitos no reaproveitamento do ID.

O reenvio do mesmo ID recupera o resultado armazenado. Textos iguais com IDs
diferentes representam dois turnos. Se um ID for reutilizado com conteúdo,
filial ou sequência diferentes, o gateway retorna HTTP 409. A interface e o
executor dos testes mantêm um ID por envio.

Clientes sem `message_id` recebem um UUID novo em cada chamada. A consulta a
um processamento já iniciado utiliza `trace_id`. Na integração Omni/Convert,
o campo deve ser associado ao identificador da mensagem fornecido pelo canal.

O campo opcional `message_sequence` registra a ordem da origem. Uma sequência
menor ou igual à última concluída recebe HTTP 409 antes da chamada ao agente.
Quando a origem não fornece sequência, os turnos seguem a ordem de aquisição
do bloqueio da conversa.

O Redis mantém um bloqueio por mensagem e outro por conversa. O primeiro evita
processamento duplicado; o segundo serializa a leitura do estado, a chamada ao
agente e a persistência. Os bloqueios são renovados durante o processamento.

A retenção padrão dos resultados é de 86400 segundos, configurável no arquivo
`.env`. Após a expiração, o mesmo ID pode ser processado novamente. A solução
não garante execução única global em caso de falha entre um efeito externo e
a gravação do resultado. Respostas HTTP 502/503 e erros de leitura não repetem
a inferência automaticamente. As novas tentativas automáticas se restringem
a falhas de conexão anteriores ao envio.

## 3. Termos populares de autopeças

Os termos `burrinho`, `burrinhos`, `cebolão` e `cebolões` foram registrados
como ambíguos no catálogo. O sistema pergunta pelo componente e pela função
antes de pesquisar ou acionar a LLM.

A associação de um termo popular a uma família exige validação de domínio,
com evidência, responsável e justificativa. Os testes devem cobrir tanto o
termo genérico quanto os qualificadores que permitam identificar a peça.

## 4. Regras e manutenção do catálogo

O validador dos arquivos de origem confere referências, valores booleanos,
decisões duplicadas e justificativas. Essa verificação também é executada pelo
atualizador transacional antes de aplicar alterações.

A execução sem `--apply` validou 2422 aliases, dois aliases de versão,
24 escopos e 309 regras. A transação terminou com rollback. Os arquivos do
catálogo contêm 49 decisões de alias.

Foram identificadas **29 famílias com aliases e sem regra explícita de
atributos obrigatórios**, tanto nos CSVs quanto no banco do ambiente de testes.
A relação está em [catalogo.json](evidencias/catalogo.json). Essas famílias
são encaminhadas para atendimento humano até a definição dos requisitos.
O bloqueio também se aplica aos itens de pedidos múltiplos. Conceitos com todos
os requisitos definidos pela curadoria podem resolver essa condição. A busca
por código literal comprovado mantém seu contrato específico.

A ordem das perguntas é peça, modelo, ano, motor, lado, posição, eixo e versão.
Quando a família exige motorização, esse dado é solicitado antes da consulta.
Os critérios são verificados individualmente para cada item.

O catálogo carregado e os arquivos de origem possuem hashes próprios.
A identificação do código em [validacao.json](evidencias/validacao.json)
também registra as regras complementares de bandejas, discos e pontuação
mantidas no runtime.

### Responsabilidades

| Objeto | Responsável | Procedimento |
|---|---|---|
| Sinônimos e requisitos | Mantenedor do repositório e revisor de domínio | Registrar fonte e justificativa, validar arquivos e executar regressões |
| Aplicações e itens do ERP | Responsável autorizado pelo ERP | Conferir identidade, aplicação e referência comercial |
| Catálogo do ambiente | Operador com credenciais de manutenção | Conferir destino e backup, validar com rollback e aplicar em transação |
| Branch principal no Forge | Mantenedor autorizado | Conferir alterações, testes, manifesto e proteção de branch |

A conta `presearch` do ambiente de testes possui privilégio de superusuário e
permissão para alterar aliases e regras. Em produção, a manutenção do catálogo
deve usar credenciais distintas das leituras e das escritas necessárias à
captura e à revisão. As permissões remotas do Forge e do ERP não fizeram parte
desta verificação.

## 5. Testes de regressão

As suítes completas foram executadas com os testes de integração PostgreSQL e
Redis. Os casos acrescentados após a banca também foram executados sobre uma
cópia isolada do código anterior.

Antes das correções, os 20 casos de contexto e termos populares apresentaram
14 falhas; os oito casos de idempotência apresentaram oito falhas. Na versão
corrigida, os 28 casos foram aprovados. As entradas, as expectativas e as saídas
estão em [regressoes.json](evidencias/regressoes.json).

A seleção da bateria omnichannel confirmou 250 cenários e 451 turnos em modo
`--dry-run`. A inferência desse conjunto não foi reexecutada. A conferência
dos registros históricos do artigo validou 64 arquivos e 3408 registros do
experimento, sem alterar os resultados publicados no trabalho.

## 6. Telemetria e privacidade

Cada execução emite o evento `agent_turn_metrics`, com identificação do catálogo,
caminho executado, latência, acionamentos da LLM residual, busca, encaminhamento
e erro. A contagem da LLM ocorre antes da chamada e é isolada por requisição.

Os campos `search` e `handoff` contam turnos que executaram busca ou
encaminhamento. O caminho `deterministic_ask` identifica as perguntas resolvidas
pelas regras. O agregador separa os registros por versão do catálogo e caminho,
calcula a mediana e apresenta P95 pelo método nearest-rank a partir de
20 amostras. Com menos amostras, o percentil recebe `null`.

```powershell
cd docker-agent
python -m scripts.eval.summarize_telemetry caminho/do/log.jsonl --output .tmp/eval/telemetria.json
```

Os logs registram apenas os campos operacionais selecionados. Textos das
mensagens, filtros, produtos, URLs, identificadores de conversa e conteúdo das
exceções são omitidos. O tipo da exceção é mantido. A captura de interações
para curadoria permanece separada dos logs de monitoramento e sujeita aos
controles de acesso existentes.

## 7. Documentação e distribuição

O artigo e a apresentação estão reunidos nesta pasta. Os registros dos
experimentos do trabalho permanecem em [evidencias/](../evidencias/README.md),
na raiz do repositório. O [manifesto da entrega](evidencias/MANIFESTO.json)
permite conferir a integridade dos arquivos por SHA-256.

A inspeção de segurança procurou padrões de chaves privadas, tokens e
credenciais nos arquivos de texto destinados ao repositório. O relatório
registra localização e tipo de ocorrência, sem expor o valor encontrado.
O histórico completo do Git e o conteúdo de todos os binários e arquivos ZIP
não integram o alcance dessa inspeção.

Os novos casos de regressão são sintéticos. Os conjuntos de conversas existentes
mantêm sua origem e seu status de revisão. As alterações no código não
substituem os resultados dos experimentos históricos.

A distribuição utiliza o repositório `mlucas/tcc-105087-kleidson`. O
espelhamento é realizado pelo workflow do projeto, com os limites de LFS
descritos no README principal. A ativação das alterações requer atualização
transacional do catálogo e reconstrução dos serviços. A execução dos testes
não constitui validação de implantação ou do canal de atendimento.
