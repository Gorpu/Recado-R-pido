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
    static/              # swweger.html, openapi.json e recursos locais do Swagger UI
  __main__.py            # entrada python -m combraca
  build_entry.py         # entrada e diagnóstico do executável
```

Fluxo: `controller → service → adaptadores de infrastructure`. A fábrica injeta as
dependências explicitamente. Services não importam Flask ou Playwright. Não há
contêiner de injeção, decorators de Spring nem banco na API de transporte.
Persistência será adicionada somente quando houver uma necessidade real.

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
operação, inclusive `/health`, continuam exigindo Bearer quando há token.
Sem token configurado, a interface não exibe Authorize nem cadeados de autenticação.
Se houver token para as operações, Authorize aparece apenas para testar essas operações;
a página e seus recursos continuam públicos. O token não é persistido no navegador.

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

Testes sem Chrome ou interface gráfica, executados na raiz:

```sh
.venv-linux/bin/python -m unittest tests.test_combraca_architecture tests.test_combraca_api
```

Os testes existentes de QR em `tests/test_combraca_qr.py` também abrangem a interface
Tkinter e exigem as bibliotecas Tk e um ambiente gráfico. Os testes novos cobrem
o fluxo de QR do servidor sem essa dependência.

Execute os comandos na raiz do projeto (um nível acima da pasta `combraca`),
no computador que tem Chrome e a sessão do WhatsApp. Não os execute a partir da
própria pasta `combraca`.

Linux:

```sh
source .venv-linux/bin/activate
python -m pip install -r combraca/requirements.txt
python -m combraca
```

Windows PowerShell:

```powershell
.\.venv-windows\Scripts\python.exe -m pip install -r combraca/requirements.txt
.\.venv-windows\Scripts\python.exe -m combraca
```

O serviço usa Flask com Waitress, um único processo e quatro threads. Uma trava
impede dois envios simultâneos no mesmo perfil do Chrome (HTTP 409).
Não execute múltiplos processos com o mesmo perfil.

## Executável Linux em arquivo único

No Linux, instale o PyInstaller no `.venv-linux` e gere o binário:

```sh
.venv-linux/bin/python -m pip install pyinstaller -r combraca/requirements.txt
bash combraca/build-linux.sh
```

O resultado é `output/combraca-linux/Combraca`, em formato PyInstaller `one-file`.
O build valida o executável sem iniciar o Chrome ou enviar mensagens. Para usar
configurações personalizadas, coloque um `config.yaml` ao lado do binário; o build
não copia configurações do projeto para evitar duplicar credenciais.

## Build do executável Windows

Na raiz do projeto:

```powershell
.\.venv-windows\Scripts\python.exe -m pip install pyinstaller -r combraca/requirements.txt
.\combraca\build.cmd
```

O wrapper executa `combraca/build.ps1` com suporte a caminhos UNC. Também é
possível chamar o script diretamente pelo PowerShell com `-ExecutionPolicy Bypass`.
O script usa a `.venv-windows` da raiz e gera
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

O bloco `database` do YAML possui os mesmos campos de `config.json`: `host`,
`port`, `user`, `password`, `database`. O ERP prioriza esse bloco e usa o JSON
como compatibilidade quando o bloco não existe. A API de transporte não consulta
o banco: seleção, preparação e confirmação dos boletos permanecem no ERP.

## Contrato

- `GET /health`: retorna `{"status":"ok"}` sem iniciar o Chrome.
- `POST /mensagens`: JSON com `phone_no`, `contact_name`, `message`.
- `POST /documentos`: multipart/form-data com `phone_no`, `contact_name` e
  exatamente um arquivo no campo `file` (conteúdo binário, não caminho local).
- Ambos aceitam `wait_time` e `window_time` em segundos, entre 0 e 3600.
- Enquanto o envio está em andamento: HTTP 202, `status: "enviando"` e `request_id`.
- Sem login: HTTP 428, `status: "aguardando_login"`, `request_id` e `qr_code`
  no formato `data:image/png;base64,...`. É o QR do WhatsApp.
- `GET /envios/<request_id>` retorna o estado atual e o QR renovado. Usa a mesma
  autenticação por token. Todas as respostas têm `Cache-Control: no-store`.
- Sucesso: HTTP 200 e `{"sent":true}`. Falhas: 400, 401, 409, 413, 500 ou 502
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
