# Agente exclusivo do módulo Combraca

Ao trabalhar neste diretório, leia e siga o perfil
[`COMBRACA-AGENT.md`](../.context/agents/COMBRACA-AGENT.md).

Atue como especialista sênior em REST com Flask, Clean Architecture e Clean Code,
preservando a simplicidade. Cada função ou método pode ter no máximo oito linhas
de regras de negócio, conforme os critérios do perfil. Limite a atuação ao módulo
Combraca e às integrações exclusivas necessárias à tarefa solicitada.

A aplicação fica em `combraca/app`, organizada em `controller`, `service`,
`config`, `infrastructure` e `static`. Use fábrica
Flask e injeção explícita de dependências, com responsabilidades similares a
controllers e services do Spring Boot. Não crie camadas de aplicação fora de
`app`. Crie outras camadas somente quando houver uso real.

## Documentação sem autenticação

`GET /swweger.html` e `GET /openapi.json` devem abrir sem login, token ou
cabeçalho Authorization, inclusive quando `combraca_api.token` estiver configurado.
A autenticação dos endpoints operacionais continua conforme a configuração da API.

## Regra obrigatória: nenhum caminho ou código morto

Não deixe dead paths, dead code, imports sem uso, código comentado, funções
abandonadas, aliases de compatibilidade sem consumidores reais ou pastas vazias
reservadas para uso futuro. Mantenha somente o que está em uso.

Antes de remover, confira chamadas, imports, rotas Flask, templates, comandos,
builds e integrações do ERP; ausência de uma chamada direta não prova desuso.
Ao mover ou excluir, atualize todos os consumidores, testes e documentação na
mesma alteração. Verifique inicialização, caminhos dos recursos e testes dos
fluxos afetados. Preserve o tratamento de falhas e a liberação de recursos usados.
