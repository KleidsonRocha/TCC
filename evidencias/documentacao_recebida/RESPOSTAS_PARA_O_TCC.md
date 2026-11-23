# Respostas para o TCC e alcance das evidências

Versão editorial reconciliada em 23/11/2026. Substitui a redação anterior sobre
participação profissional. Os resultados numéricos não foram modificados.
A descrição vigente está em [Metodologia da revisão](../METODOLOGIA_DA_REVISAO.md).

## O que foi realizado e o que continua limitado

| Questão | Evidência disponível | Limite |
| --- | --- | --- |
| Participação incremental da LLM | Ablação pareada D/H, com as mesmas regras e fonte | O ponto residual em D encaminha; não representa a melhor implementação determinística possível |
| Qualidade comercial | Coorte positiva revisada pelo autor e três rubricas auxiliares por IA | As rubricas não são pareceres profissionais individuais ou uma taxa geral de acerto |
| Participação profissional | Conferência qualitativa e discussão conjunta de três profissionais, conforme declaração do autor | Não há pareceres ou cobertura individual documentados |
| Versão consolidada | Código congelado em 52e4d74, três repetições e 3.408 registros de caso | Repetições verificam estabilidade, sem aumentar a independência amostral |

## Texto vigente sobre as rubricas e os profissionais

As três rubricas auxiliares de balcão, aplicação e auditoria foram geradas
por IA com perfis fictícios e inspecionadas pelo autor. Carlos, Márcia e Renato
são nomes dessas personas computacionais e não identificam profissionais da
empresa. As classificações não são avaliações dos profissionais e não possuem
independência entre perspectivas.

Conforme declaração do autor, três profissionais ligados ao atendimento
comercial e à aplicação de peças receberam os conjuntos experimentais,
analisaram os resultados e discutiram conclusões conjuntamente, em uma
conferência qualitativa. Não foram preservados pareceres ou escores
individuais que permitam reconstruir a contribuição, a cobertura ou a
concordância de cada participante.

O registro disponível identifica função e experiência declaradas de vendas
(dez anos) e aplicação (sete anos). A função e a experiência do participante
adicional não estão individualizadas. Não se atribuem a cada pessoa a revisão
integral dos 371 casos, aprovação de produtos, cegamento ou autoria das notas
exportadas. O [registro vigente](REGISTRO_DA_REVISAO_PROFISSIONAL.json) mantém
os campos desconhecidos explícitos.

## Metodologia e participação da LLM

A condição D manteve os caminhos determinísticos existentes e adotou
encaminhamento humano conservador no ponto residual. A condição H acrescentou
Qwen2.5:7b Q4_K_M, seguido das validações e coerções do backend. A execução
local em CPU usou a mesma fonte e regras, com três repetições e ordem
contrabalançada. O efeito pertence ao ramo híbrido validado e não apenas ao
raciocínio isolado da LLM.

H acionou o modelo em 45/371 casos (12,1%). Em 326 conversas, a assinatura de
conteúdo foi igual. D apresentou produtos em 165 casos e H em 172. Os sete
identificadores com apresentação adicional correspondem a seis pedidos
iniciais distintos. Esses dados mostram ganho localizado de cobertura, sem
demonstrar superioridade comercial geral.

Os 19,1% de participação da LLM pertencem ao experimento de fine-tuning de
19/10, com 71/371 conversas, e não à ablação final de 26–27/10. D/H da ablação
não significa modelo antigo versus modelo com fine-tuning.

## Classificações auxiliares preservadas

As contagens abaixo são as classificações computacionais arquivadas. Não são
escores atribuídos pelos profissionais, votos independentes ou uma medida
única de precisão comercial. Classes parciais e indeterminadas não foram
convertidas em aprovação.

| Rubrica | Condição | Adequadas | Parciais | Inadequadas | Indeterminadas | Total |
| --- | --- | --- | --- | --- | --- | --- |
| Aplicação | D | 122 | 135 | 29 | 85 | 371 |
| Aplicação | H | 119 | 131 | 34 | 87 | 371 |
| Auditoria | D | 103 | 125 | 143 | 0 | 371 |
| Auditoria | H | 106 | 113 | 152 | 0 | 371 |
| Balcão | D | 103 | 127 | 141 | 0 | 371 |
| Balcão | H | 106 | 115 | 150 | 0 | 371 |

H obteve três adequações adicionais em balcão/auditoria e três a menos em
aplicação. As dimensões têm critérios diferentes. Nos sete IDs com produtos
adicionais, cinco Top-1 possuem sustentação cadastral e dois permanecem
indeterminados na revisão auxiliar. Um candidato sustentado não aprova
necessariamente a composição do pedido ou a lista inteira.

## Congelamento, repetições e independência

O código da execução final é o commit
`52e4d7460009d9635445c8ca69c604488b5dacef`. Foram executados 371 casos por
categoria, 170 cenários estruturais e 27 golden, em duas condições e três
repetições, totalizando 3.408 registros e 4.695 turnos. As 294 inferências
registradas ocorreram em H. Os controles arquivados registram 604 testes do
agente e 33 do gateway aprovados.

A execução foi interrompida pelo ambiente Docker e retomada nos casos
incompletos, preservando 1.809 registros concluídos. Catálogo e modelo foram
conferidos; o reaquecimento não compõe as métricas e o par que atravessou a
interrupção está documentado. Os tempos incluem cache de prefixo e não medem
capacidade da VPS, latência do canal ou resolução por vendedor.

A independência estrita entre desenvolvimento e avaliação não pôde ser
certificada. Seis mensagens golden coincidem exatamente com treino/validação
do experimento anterior; o desenvolvimento já havia utilizado a bateria para
ajustar regras. Os dez controles sintéticos adicionais documentados não
foram executados e não substituem uma amostra prospectiva independente.

## Fonte cadastral, integridade e limites

A fonte experimental de 19/10 contém 52.798 produtos e 1.779.443 aplicações.
Não é o snapshot operacional de 14/09, com 1.776.907 aplicações. Compatibilidade
cadastral não comprova encaixe físico, preço, estoque, venda concluída ou
satisfação do cliente.

A auditoria original conferiu CRC e hashes internos do pacote recebido,
identificadores A/B e contagens. Uma ausência de bytecode opcional foi
explicitada, sem ausência da fonte correspondente. Esses controles de
integridade não produzem pareceres comerciais humanos.

`02_rubricas.zip`, os scripts originais e as métricas foram preservados. Seu
aviso de ausência de revisão humana descreve a geração computacional dos
escores. Não contradiz, por si, uma discussão qualitativa posterior, mas
também não a documenta. As instruções históricas de envio a profissionais
dentro dos anexos não comprovam que uma revisão individual tenha ocorrido.

## Resposta curta para a defesa

Os experimentos compararam o fluxo determinístico e o híbrido e preservaram
três repetições da versão congelada. As rubricas foram geradas por IA com
perfis fictícios e inspecionadas pelo autor. Os profissionais participaram,
conforme relato do autor, de uma conferência qualitativa e discussão conjunta,
sem pareceres individuais preservados. Por isso, as contagens das rubricas
não são apresentadas como avaliações humanas independentes. O trabalho
sustenta a viabilidade da integração e a contribuição localizada da LLM,
mantendo explícitas as limitações comerciais e metodológicas.
