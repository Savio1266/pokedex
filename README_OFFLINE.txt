MINHA POKÉDEX TCG - VERSÃO HÍBRIDA WEB + OFFLINE

O que foi adicionado:
1. Service Worker: /static/sw.js
   - Salva páginas visitadas no aparelho.
   - Salva respostas da Pokémon TCG API e TCGdex quando houver internet.
   - Permite abrir páginas já visitadas quando estiver offline.

2. Modo offline global: /static/offline_app.js
   - Guarda usuário, cartas coletadas e cache de APIs no localStorage do aparelho.
   - Permite marcar/remover cartas offline.
   - Cria fila de sincronização e envia ao servidor quando a internet voltar.

3. Login offline: /static/offline_login.js
   - Depois que o usuário fizer login uma vez com internet naquele aparelho, ele poderá entrar offline.
   - O login offline vale para o aparelho em que o login foi salvo.

4. Novas rotas no app.py:
   - /manifest.webmanifest
   - /sw.js
   - /offline.html
   - /api/auth/login
   - /api/auth/cadastrar
   - /api/usuario-atual
   - /api/offline/bootstrap
   - /api/offline/sync

Limites importantes:
- O cadastro manual de cartas e a visualização de páginas/dados já abertos antes funcionam offline.
- O scanner com IA/Claude e a busca oficial por novas cartas precisam de internet, pois dependem de APIs externas.
- Para uma coleção aparecer offline, o usuário precisa ter aberto essa coleção pelo menos uma vez com internet.
- Ao voltar a internet, as cartas registradas offline são sincronizadas com o banco SQLite do servidor.

Como usar no PythonAnywhere:
1. Suba app.py para a pasta principal do projeto.
2. Suba a pasta templates completa.
3. Suba a pasta static completa.
4. Recarregue o Web App no PythonAnywhere.
5. Abra o site no celular com internet uma primeira vez, faça login e visite as coleções que deseja usar offline.
6. Depois crie o app no Web2App apontando para a URL do site.
