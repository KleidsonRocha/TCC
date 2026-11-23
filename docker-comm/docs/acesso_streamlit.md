# Acesso à interface e implantação na VPS

## Decisão e alcance

Em 23/11/2026 foi implementado login obrigatório para o Streamlit. A chave de
serviço das APIs identifica a integração entre containers; ela não identifica a
pessoa que usa a interface. Agora as contas são individuais, com estes perfis:

| Perfil | Acesso |
| --- | --- |
| `operator` | Conversa |
| `reviewer` | Conversa e fila de revisão |
| `admin` | Conversa, revisão, uso e gestão de usuários |

O revisor autorizado pode consultar a fila compartilhada, inclusive conversas de
outros canais. Não há isolamento de fila por filial ou por equipe. O painel Uso
mantém as estatísticas da sessão atual, não se tornou um relatório consolidado.
O canal Omni/Convert e a API usada por ele não passam a exigir login de usuário
Streamlit: continuam com suas autenticações de serviço existentes.

A solução local usa SQLite em volume próprio, sem um serviço externo de
identidade e sem alterar o catálogo, Redis ou os modelos. Ela se destina a uma
instância da interface. Para várias réplicas/SSO/MFA, adotar um provedor OIDC e
armazenamento compartilhado apropriado será uma evolução separada.

## Controles implementados

- Login antes de carregar dados e conferência de permissão antes das chamadas HTTP.
- Hash de senha PBKDF2-HMAC-SHA256, 600 mil iterações, salt aleatório por senha e
  comparação em tempo constante. Senhas de 15 a 256 caracteres, aceitando frases.
- Sessão com token aleatório de 256 bits no estado do servidor e somente seu
  digest no banco. Não há senha padrão, cadastro público, token na URL ou cookie
  de autenticação próprio. Atualizar/reabrir o navegador pode exigir novo login.
- Expiração absoluta de oito horas e inatividade de trinta minutos por padrão.
  A verificação periódica a cada trinta segundos não renova a inatividade.
- Troca de senha, perfil ou atividade da conta revoga todas as sessões dela.
  Cada ação nova consulta a sessão. Uma tela aberta sem interação é limpa na
  próxima verificação periódica, normalmente em até trinta segundos. Uma
  requisição já enviada ao agente não pode ser desfeita por essa revogação.
- Cinco falhas por usuário em quinze minutos bloqueiam temporariamente a conta.
  Também há um teto compartilhado de 120 falhas em cinco minutos. Os contadores
  persistem no banco; não dependem de recarregar a página. O bloqueio pode ser
  usado para causar indisponibilidade, razão adicional para manter VPN/login
  do proxy e controles de tráfego existentes.
- Administração exige sessão de administrador e confirmação de sua senha.
  O último administrador ativo não pode ser desativado ou rebaixado pela interface.
- Eventos recentes de acesso e gestão ficam no banco, limitados a 2.000 entradas,
  sem senhas ou tokens. A tela exibe as últimas cem entradas. Não é um serviço
  externo imutável de auditoria.
- Logout e término de sessão limpam o estado privado do navegador no Streamlit.
- O avaliador enviado à API é o usuário autenticado, sem nome livre que permita
  atribuir a revisão a outra pessoa.
- As URLs internas de APIs vêm do ambiente. Campos editáveis de URL foram
  removidos para impedir envio de chaves de serviço a um destino informado na UI.
  O identificador de conversa também é gerado pelo servidor e não editável.

Referências: [autenticação OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html),
[armazenamento de senhas OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
e [fragmentos Streamlit](https://docs.streamlit.io/develop/api-reference/execution-flow/st.fragment).

## Atualização controlada da VPS

Os comandos abaixo são para a VPS, na stack já existente. Esta alteração local
não foi implantada. Primeiro faça o commit/push do código para a branch usada
na VPS. Uma mensagem compatível com o projeto é:

```text
feat(auth): controlar acesso ao Streamlit com usuários e perfis
```

### 1. Conferir o checkout e guardar a versão anterior

```bash
cd /opt/apps/TCC
git status --short
git rev-parse HEAD
git fetch origin
git log --oneline HEAD..origin/main
```

Se houver alterações rastreadas locais, reconcilie antes de puxar. Os backups e
arquivos não rastreados antigos não precisam ser apagados. Anote o SHA anterior.

```bash
git pull --ff-only
cd /opt/apps/TCC/docker-comm
docker compose config --quiet
docker compose ps
docker inspect docker-comm-ui --format '{{.Image}}'
```

Anote também o ID da imagem anterior. Guarde cópia do `.env` fora do Git, em
diretório restrito. Não publique `docker compose config` completo, pois ele pode
mostrar as chaves resolvidas. Mantenha as configurações de bind local existentes
e não altere a porta usada pelo proxy.

### 2. Construir apenas a interface

```bash
docker compose build docker-comm-ui
```

O código do gateway e do agente não precisa ser reiniciado para habilitar esse
login. Confirme a presença das chaves sem exibir os valores:

```bash
docker compose run --rm --no-deps docker-comm-ui python -c 'import os; assert os.getenv("COMM_API_KEY"), "Falta a chave da API do gateway"; assert os.getenv("REVIEW_API_KEY"), "Falta a chave da API de revisao"; print("Chaves presentes")'
```

Se as chaves estiverem ausentes, ajuste o `.env` privado antes de expor a UI.
`API_KEY` é copiada para `COMM_API_KEY` pelo Compose; `REVIEW_API_KEY` deve
coincidir com a chave configurada no agente. Nenhuma chave deve ser entregue
como senha de usuário.

### 3. Provisionar o primeiro administrador antes da troca

```bash
docker compose run --rm --no-deps docker-comm-ui python -m ui.manage_users bootstrap-admin --username kleidson
```

O terminal pedirá e confirmará a senha sem mostrá-la. Não a passe como argumento,
variável de comando ou mensagem de chat. Esse container temporário compartilha o
novo volume de contas com a interface. Não substitui a instância em execução.
Se o primeiro administrador já existir, o comando recusará criar outro.
Comandos de senha recusam entrada sem terminal interativo; não acrescente `-T`.

Configurações opcionais no `.env`:

```dotenv
STREAMLIT_AUTH_DB=/data/ui-auth/users.sqlite3
STREAMLIT_AUTH_SESSION_SECONDS=28800
STREAMLIT_AUTH_IDLE_SECONDS=1800
```

Mantenha o banco dentro de `/data/ui-auth` para persistir no volume montado.

### 4. Atualizar somente o container da UI

```bash
docker compose up -d --no-deps docker-comm-ui
docker compose ps docker-comm-ui
docker compose logs --tail=80 docker-comm-ui
```

Não use `down -v`, `docker volume rm` nem recrie os volumes do catálogo, Ollama,
Redis ou autenticação. O acesso ao catálogo e as conversas existentes são
preservados. Sessões de navegador da interface antiga precisarão de login.

### 5. Conferir no endereço publicado

Em `https://chat.clayforgestudio.com.br/`:

1. Janela anônima deve apresentar somente login, sem fila, dados ou diagnóstico.
2. Entre como administrador e abra Usuários. Crie uma conta de operador e uma
   de revisor com senhas individuais.
3. Operador deve ter apenas Conversa. Revisor pode abrir Revisão de IA. As
   revisões devem registrar o usuário autenticado.
4. Abra outra sessão com uma conta de teste, desative-a pelo administrador e
   confira que não consegue mais operar. A tela parada será limpa na verificação
   periódica. Teste também Sair e confirme que o histórico não aparece na tela de login.
5. Faça uma busca simples e um reteste pelo Omni/Convert para confirmar que a
   atualização da UI não afetou a integração do canal.

O domínio deve continuar com HTTPS e suporte a WebSocket no proxy. Preserve o
login/VPN já existente, as verificações CORS/XSRF do Streamlit e o bind
`127.0.0.1:8501`. Não exponha a porta 8501 diretamente à internet para contornar
o proxy. Login da UI não protege uma API que esteja publicamente exposta sem
sua própria chave.

## Backup e recuperação de acesso

Após a implantação, crie uma cópia consistente do banco:

```bash
cd /opt/apps/TCC/docker-comm
docker compose exec docker-comm-ui python -m ui.manage_users backup --output /tmp/ui-auth-backup.sqlite3
```

Copie a cópia para um diretório externo ao repositório, restrito ao administrador,
usando `docker cp docker-comm-ui:/tmp/ui-auth-backup.sqlite3 CAMINHO_PRIVADO`.
Escolha um caminho novo a cada backup. Proteja o arquivo: ele contém hashes de
senha e dados de acesso. A cópia inclui eventos e sessões; uma restauração pode
reintroduzir sessões revogadas depois do backup, portanto revogue-as antes de
reabrir o acesso restaurado.

Para recuperar senha sem depender da sessão web, usando acesso administrativo à VPS:

```bash
docker compose exec docker-comm-ui python -m ui.manage_users reset-password --username kleidson
```

O comando pede a senha sem mostrá-la e revoga as sessões dessa conta. Não
reativa contas desativadas nem altera seu perfil. Contas não são excluídas pela
interface, preservando os nomes usados no histórico das revisões.

## Reversão

Se houver problema de login, mantenha o controle de acesso do proxy/VPN e
interrompa somente a UI com `docker compose stop docker-comm-ui` enquanto
investiga. O canal e o gateway continuam disponíveis. Não apague o banco para
resolver falha de senha: use a recuperação local.

Para uma reversão excepcional, use o SHA/imagem anterior anotado e recrie
somente a UI, preservando os volumes. A versão anterior não tem este login
individual. Portanto, só a publique atrás da restrição de acesso já existente
no proxy/VPN. Alterações futuras no esquema de contas exigirão um plano próprio
de compatibilidade antes de restaurar backups.

## Desenvolvimento local e testes

Com Docker, os testes usam um container temporário e o código local:

```bash
docker compose run --rm --no-deps -v "$PWD:/app" docker-comm python -m pytest -q
```

Para Streamlit fora do Docker, escolha um caminho privado e ignorado pelo Git,
por exemplo `STREAMLIT_AUTH_DB=.tmp/ui-auth/users.sqlite3`, e execute o
provisionamento com `python -m ui.manage_users` a partir de `docker-comm`.
Nunca existe modo de desenvolvimento que pule a autenticação.

Os testes cobrem hash, persistência, perfis, bloqueios, expiração, logout,
revogação, último administrador, administração pela UI e rejeição antes do HTTP.
Chamadas ao ERP/agente são simuladas nos testes da interface. A implantação,
HTTPS/WebSocket, o backup operacional e os testes no canal dependem do reteste
na VPS e não são declarados concluídos pela suíte local.

Validação local de 23/11/2026: 45 testes aprovados e dois testes Redis ignorados
por dependerem de `RUN_REDIS_INTEGRATION=1`. O Compose também passou por
`docker compose config --quiet`. Não houve deploy nem reinício dos serviços da
VPS ou da stack local; os testes executaram em containers temporários.
