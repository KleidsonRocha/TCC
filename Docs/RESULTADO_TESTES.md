# Resultados dos testes

A validação realizada em 11/12/2026 abrangeu as suítes do agente e do gateway,
com PostgreSQL e Redis nos testes de integração. A versão corrigida obteve
**697 testes aprovados, sem falhas ou testes ignorados**.

## Suítes completas

| Serviço | Versão | Aprovados | Falhas | Ignorados |
|---|---|---:|---:|---:|
| Agente | Anterior às correções | 604 | 0 | 0 |
| Agente | Após as correções | 631 | 0 | 0 |
| Gateway | Anterior às correções | 45 | 0 | 2 |
| Gateway | Após as correções | 66 | 0 | 0 |

As suítes incluem testes de contexto conversacional, desambiguação, atributos
obrigatórios, busca, mensagens duplicadas, concorrência, expiração no Redis,
encaminhamento para atendimento humano e telemetria.

## Casos acrescentados após a banca

Os mesmos casos foram executados sobre o código anterior e sobre a versão
corrigida. A comparação considerou 20 casos de contexto e termos populares e
oito casos de idempotência.

| Grupo | Aprovados antes | Falhas antes | Aprovados depois | Falhas depois |
|---|---:|---:|---:|---:|
| Contexto e termos populares | 6 | 14 | 20 | 0 |
| Idempotência | 0 | 8 | 8 | 0 |
| Total | 6 | 22 | 28 | 0 |

Os **28 casos comparados passaram após as correções**. Os testes adicionais de
telemetria, famílias sem regra definida e repetição de chamadas HTTP integram
as suítes completas.

## Registros e reprodução

- [Entradas, expectativas e resultados obtidos](evidencias/regressoes.json).
- [Versão-base, hashes do código e resultados das execuções](evidencias/validacao.json).
- [Comandos de reprodução](REPRODUCAO.ps1).

As execuções emitiram um aviso de depreciação do Starlette/AnyIO, sem falha
nos testes.

## Alcance da avaliação

A bateria omnichannel teve sua seleção conferida em modo `--dry-run`, com
250 cenários e 451 turnos. A inferência desse conjunto e o atendimento pelo
canal Omni/Convert não foram reexecutados nesta avaliação. Os resultados
comprovam os comportamentos cobertos pelos testes; a compatibilidade comercial
das peças depende da validação de suas aplicações.
