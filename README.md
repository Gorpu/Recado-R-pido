# Combraca API

## Arquitetura do módulo

A aplicação fica integralmente em `combraca/app`, com fábrica Flask e separação
por responsabilidades inspirada em controllers e services do Spring Boot:

```text
combraca/
  app/
    __init__.py          # expõe create_app para o Flask
    __main__.py          # inicialização do servidor Waitress
    api.py               # fábrica e composição das dependências
    controller/          # endpoints e adaptação HTTP
    service/             # operações, validações e coordenação dos envios
    config/              # configuração, autenticação e tratamento HTTP de erros
    infrastructure/      # navegador, login, uploads temporários e logs
    data/                # conexão, entidades, repositories e migrations MySQL
    use_cases/           # regras transacionais envolvendo múltiplas tabelas
    static/              # swweger.html, openapi.json e recursos locais do Swagger UI
  __main__.py            # entrada python -m combraca
  build_entry.py         # entrada e diagnóstico do executável
```

Fluxo de envio: `controller → service → infrastructure`. A persistência usa
`controller → use_cases → data/repositories`; repositories retornam entidades,
e use cases validam operações envolvendo mais de uma tabela. A fábrica injeta as
dependências explicitamente. Services não importam Flask ou Playwright.

A inicialização Flask também funciona com `flask --app combraca.app:create_app run`.
Os imports da aplicação usam exclusivamente `combraca.app`; não há aliases dos
caminhos antigos nem pastas reservadas sem implementação em uso.
Funções novas ou modificadas seguem o limite de oito linhas de regras de negócio;
a automação legada foi movida sem uma reescrita de suas regras.

Referências de organização: [pacotes Flask](https://flask.palletsprojects.com/en/stable/patterns/packages/)
e [estrutura Spring Boot](https://docs.spring.io/spring-boot/reference/using/structuring-your-code.html).

## Front-end Swagger

Com a API em execução, abra `http://127.0.0.1:5000/swweger.html` (ou o endereço
e a porta configurados no servidor). O contrato está em `/openapi.json`.
A documentação é pública e não contém o token configurado. Os endpoints de
operação, inclusive `/health`, exigem Bearer quando há token configurado. As rotas
`/database/*` sempre exigem `combraca_api.token`. O painel `/painel.html` e suas
rotas de dados entram automaticamente sem token, mesmo quando os demais
endpoints exigem autenticação. Como o painel expõe histórico e destinatários,
publique-o somente em uma rede confiável ou limite o acesso por firewall.

A interface permite enviar JSON, selecionar arquivos para upload e consultar
`request_id`. Executar um POST nessa tela realiza um envio real. Após HTTP 202
ou 428, use `GET /envios/{request_id}` para acompanhar o envio original, sem
repetir o POST. O campo `qr_code` contém a imagem em base64 durante o login.

O HTML e o contrato são incluídos nos executáveis Linux e Windows e verificados
pelo diagnóstico offline. Os recursos do Swagger UI 5.17.14 ficam em
`app/static/swagger-ui`, com licença Apache 2.0, e são servidos localmente. A página
não depende de CDN nem de internet para mostrar as rotas.

Abra a URL da API, não o arquivo pelo explorador ou por Live Server. O HTML aberto
por `file://` mostra um link para o servidor local; o contrato é carregado por HTTP
para refletir a configuração real de autenticação. Não há pasta de templates, pois
a documentação não usa Jinja.

Referências: [fábricas Flask](https://flask.palletsprojects.com/en/stable/patterns/appfactories/)
e [Swagger UI](https://swagger.io/docs/open-source-tools/swagger-ui/usage/installation/).

Testes unitários sem Chrome ou interface gráfica. Execute na pasta `combraca`,
com a pasta pai no `PYTHONPATH`:

```sh
PYTHONPATH=.. .venv-linux/bin/python -m unittest tests.test_combraca_architecture tests.test_combraca_api tests.test_combraca_database
```

Os testes cobrem validações, serviços, uploads e rotas HTTP. Eles não iniciam
Chrome, interface Tkinter, ERP nem serviços externos.

No Linux, execute os comandos a seguir na raiz do repositório, onde ficam
`app/`, `requirements.txt` e `.venv-linux/`, no computador que tem Chrome e a
sessão do WhatsApp.

Linux:

```sh
./.venv-linux/bin/python -m pip install -r requirements.txt
./.venv-linux/bin/python -m app
```

Windows PowerShell:

Na raiz que contém a pasta `combraca`:

```powershell
.\.venv-windows\Scripts\python.exe -m pip install -r combraca/requirements.txt
.\.venv-windows\Scripts\python.exe -m combraca
```

O serviço usa Flask com Waitress, um único processo e oito threads. A fila
serializa envios para proteger o perfil do Chrome e limita a espera a 100 itens
pendentes (HTTP 429 quando cheia). Não execute múltiplos processos com o mesmo perfil.

## Executável Linux em arquivo único

No Linux, instale o PyInstaller no `.venv-linux` e gere o binário:

```sh
./.venv-linux/bin/python -m pip install pyinstaller -r requirements.txt
./build-linux.sh
```

O resultado é a pasta `output/combraca-linux`, dentro da raiz do repositório, contendo `Combraca` em formato
PyInstaller `one-file` e `install-service-debian.sh` lado a lado. O build valida o
executável sem iniciar o Chrome ou enviar mensagens. Não copia o `config.yaml` para
evitar distribuir credenciais; prepare essa configuração no servidor.

## Serviço systemd no Debian

O pacote `output/combraca-linux` contém o executável `Combraca` e o instalador
`install-service-debian.sh`. O instalador coloca o executável em
`/opt/Combraca/Combraca` e registra `combraca.service` no systemd para iniciar
esse binário. O executável procura `config.yaml` ao lado dele.

Copie o executável e o instalador juntos para o servidor, crie uma configuração
`config.yaml` ao lado deles (ou previamente em `/opt/Combraca/config.yaml`) e
ajuste os caminhos do Chrome, perfil e banco para esse servidor. O instalador
preserva uma configuração já existente em `/opt/Combraca`; se ainda não existir,
copia a que estiver ao lado do instalador. Não coloque credenciais no pacote de
build. Instale previamente um Chrome/Chromium compatível e `sudo`; Python e o
ambiente virtual não são necessários no servidor. Execute na pasta do pacote:

```sh
sudo bash ./install-service-debian.sh
```

O instalador valida o binário, instala-o em `/opt/Combraca/Combraca` e remove a
cópia de origem após iniciar o serviço com sucesso. Em reinstalações, se o binário
já tiver sido movido, usa o que está em `/opt/Combraca/Combraca`. Por padrão, o
serviço roda como o usuário que chamou `sudo`; use
`sudo bash ./install-service-debian.sh --user USUARIO` para escolher outro. Esse
usuário precisa conseguir ler a configuração e acessar o perfil persistente do
navegador. O diretório `/opt/Combraca` e a configuração permanecem no servidor
durante atualizações.

Comandos de operação:

```sh
sudo systemctl status combraca.service
sudo journalctl -u combraca.service -f
sudo systemctl restart combraca.service
sudo systemctl stop combraca.service
```

## Build do executável Windows

Na raiz do projeto:

```powershell
uv venv --python 3.15 .venv-win-python3-15
. .\.venv-win-python3-15\Scripts\Activate.ps1
uv pip install -r requirements.txt 'pyinstaller>=6.21,<7'
.\build.cmd
```

O wrapper executa `build.ps1` com suporte a caminhos UNC. Também é
possível chamar o script diretamente pelo PowerShell com `-ExecutionPolicy Bypass`.
O script usa a `.venv-win-python3-15` da raiz e gera
`output/combraca/Combraca.exe`, com console para acompanhar os logs da API.
Inclui Flask, Waitress e o driver Playwright. O Chrome instalado continua
necessário no servidor.

O build valida o executável sem abrir navegador, acessar banco ou enviar mensagens.
Somente depois publica o `.exe`. Copia `config.yaml` para a mesma pasta na primeira
compilação; uma configuração já existente é preservada. Logs de compilação e
diagnóstico ficam em `output/combraca/pyinstaller-build.log` e
`output/combraca/build-self-test.log`. Nenhuma configuração ou sessão WhatsApp
é embutida no binário.

Execute `Combraca.exe` para iniciar a API. Para repetir apenas o diagnóstico:

```powershell
.\output\combraca\Combraca.exe --build-self-test
```

Configure o endereço do servidor em `web-services` no `config.json` do ERP:

```json
{
  "web-services": [
    {"combraca": "http://192.168.100.50:5000"}
  ]
}
```

Adicione esse campo ao objeto existente, preservando os demais campos do JSON.
O cliente usa esse endereço para mensagens, arquivos e acompanhamento do QR.
O arquivo é lido na raiz do projeto ou ao lado de `ComposeERP.exe`, independentemente
do diretório de execução. Novos serviços podem ter suas próprias entradas nessa lista.
Uma entrada ausente ou inválida gera erro de configuração; não há retorno automático
para um Combraca local.

No `config.yaml`, `combraca_api.host` e `port` definem onde o serviço escuta.
`token`, quando preenchido em ambos
os computadores, é enviado em `Authorization: Bearer ...`. `timeout` é o limite
de espera HTTP do cliente, em segundos; `max_upload_mb` limita uploads no servidor.
As opções `chrome_path`, `headless_browser`, `headless_logs` pertencem ao servidor.
`chrome_path` aceita texto para um único caminho ou um mapa por sistema, por exemplo:

```yaml
chrome_path:
  linux: /opt/chrome/chrome
  windows: 'C:\Program Files\Google\Chrome\Application'
chrome_user_data_dir:
  linux: '~/.local/share/compose-erp/whatsapp-session'
```

No Linux, configure um Chrome/Chromium compatível já instalado ou portátil; não é
necessário executar `python -m playwright install chrome` quando `chrome_path`
aponta para o binário existente. `chrome_user_data_dir` é opcional; use-o para
armazenar o perfil fora de volumes como exFAT que não suportam os links
simbólicos necessários ao Chromium. A primeira execução nesse novo diretório
criará um perfil separado e poderá exigir novo login pelo QR code.
Quando o WhatsApp estiver desconectado, o QR de autenticação aparece no ERP,
inclusive com `headless_browser: true`. Não é necessário abrir uma janela do
Chrome no computador do usuário. `combraca_api.login_timeout` define o tempo
para autenticar, em segundos (padrão: 300).

O bloco `database` do YAML usa os campos `host`, `port`, `user`, `password` e
`database`. A integração MySQL usa PyMySQL e compartilha as tabelas existentes
do ERP: `boletos_a_receber`, `fornecedores`, `mensagens` e `notificacao_entidade`.
As entidades e repositories estão em `app/data`; regras que validam vínculos
entre tabelas ficam em `app/use_cases/database.py`.

As rotas CRUD `/database/boletos`, `/database/fornecedores`, `/database/mensagens`
e `/database/notificacoes` oferecem `GET` (findAll), `GET /<id>` (findById),
`POST`, `PUT /<id>` e `DELETE /<id>`. Configure `combraca_api.token` antes de
usá-las: essas rotas sempre exigem Bearer token e respondem HTTP 503 quando ele
não está configurado. A documentação Swagger continua pública.
Os payloads usam os campos dos models em `app/data/entities.py`; o ID de
`notificacoes` é `id_fornecedor`. Exclusões de mensagens vinculadas e fornecedores
com histórico são recusadas para preservar referências usadas pelo ERP.

As migrations SQL em `app/data/migrations` acrescentam colunas compatíveis com
o ERP, criam `notificacao_entidade` somente se ausente e adicionam o histórico
`envios_whatsapp` com a migration 006. Com `database` configurado, a fábrica
aplica migrations pendentes no startup antes de habilitar as rotas; o ledger
MySQL evita reaplicações e detecta alterações em migrations já aplicadas. O
usuário do banco precisa de permissões de DDL (`CREATE`/`ALTER`); falhas impedem
o startup, em vez de deixar o painel ou envios falharem depois. Faça backup e
revise os SQLs antes da primeira inicialização. Para aplicação manual, use
`PYTHONPATH=.. .venv-linux/bin/python -m combraca.app.data.migrate` na pasta
`combraca` ou `Combraca --migrate` no executável.

Após aplicar automaticamente a migration 006, cada mensagem e arquivo aceito é gravado em
`envios_whatsapp` antes de entrar na fila. O conteúdo de texto ou o nome do
arquivo, destinatário, entidade opcional, status, erro e horários ficam no
histórico. A fila processa até um envio por vez e aceita até 100 pendentes; os
estados persistidos são `FILA`, `ENVIANDO`, `AGUARDANDO_LOGIN`, `ENVIADO` e
`FALHOU`. Configure `id_entidade` nas requisições quando quiser vincular o envio
a um cadastro do ERP.

Abra `/painel.html`; o snapshot e o stream iniciam automaticamente, sem pedir
token. A página mantém um stream
Server-Sent Events (SSE) para receber mudanças e heartbeat a cada 20 segundos;
não faz polling nem consulta repetidamente o MySQL. Até três abas podem manter
o stream aberto simultaneamente. O Waitress usa oito threads para acomodar os
streams e as chamadas HTTP. A foto é capturada como melhor esforço do avatar
visível no WhatsApp Web na próxima sessão de envio autenticada; se o seletor da
interface não estiver disponível, o painel mostra um placeholder.

## Contrato

- `GET /health`: retorna `{"status":"ok"}` sem iniciar o Chrome.
- `POST /mensagens`: JSON com `phone_no`, `contact_name`, `message`.
- `POST /documentos`: multipart/form-data com `phone_no`, `contact_name` e
  exatamente um arquivo no campo `file` (conteúdo binário, não caminho local).
- Ambos aceitam `wait_time` e `window_time` em segundos, entre 0 e 3600.
- Enquanto aguarda a vez ou está em andamento: HTTP 202, `status: "fila"` ou
  `status: "enviando"` e `request_id`.
- Sem login: HTTP 428, `status: "aguardando_login"`, `request_id` e `qr_code`
  no formato `data:image/png;base64,...`. É o QR do WhatsApp.
- `GET /envios/<request_id>` retorna o estado atual e o QR renovado. Usa a mesma
  autenticação por token. Todas as respostas têm `Cache-Control: no-store`.
- Sucesso: HTTP 200 e `{"sent":true}`. Falhas: 400, 401, 413, 429, 500 ou 502
  com campo `error`. Não há repetição automática de POST: um timeout pode ocorrer
  depois de o WhatsApp ter recebido o envio.

O navegador permanece na mesma thread e com a mesma página enquanto o usuário
lê o QR. O envio original continua após o login, sem novo POST. Os documentos
temporários são mantidos até a conclusão ou falha. O cliente consulta o estado
em segundo plano e a tela `Conectar WhatsApp` atualiza a imagem automaticamente.
A tela fecha após a autenticação; boletos só são marcados como enviados após
a confirmação final. O QR não é escrito nos logs; o estado local temporário
usado pelo ERP é removido ao encerrar o acompanhamento do processo.

Exemplo de documento:

```powershell
curl.exe http://servidor:5000/documentos -F "phone_no=+5511999999999" -F "contact_name=Cliente" -F "file=@boleto.pdf"
```

O `WebTool` original está em `combraca/app/infrastructure/web_tool.py`, com os métodos de
automação preservados. Em `app/tools/combraca`, os métodos de envio mantêm as
assinaturas e o retorno booleano, delegando ao cliente HTTP. Os fluxos existentes
de boletos, Pix e fila de recibos permanecem responsáveis pelas regras e pelo
estado de envio. Instale `requests` no ambiente do ERP com
`python -m pip install -r app/tools/combraca/requirements.txt`.

Uploads usam temporários isolados e nomes normalizados, conforme o mecanismo
de [uploads do Flask](https://flask.palletsprojects.com/en/stable/patterns/fileuploads/).
