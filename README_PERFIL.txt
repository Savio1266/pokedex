POKÉDEX TCG - VERSÃO COM PERFIL DE USUÁRIO

COMO USAR:
1. Substitua os arquivos do seu projeto pelos arquivos deste pacote.
2. Mantenha a mesma estrutura:
   - app.py na raiz do projeto
   - pasta templates com os HTMLs
   - pasta static com os arquivos offline/PWA
3. Rode normalmente no PyCharm:
   python app.py
4. Acesse o site, faça login e clique em "Perfil" no menu superior.

O QUE FOI ACRESCENTADO:
- Rota /perfil
- Edição do nome de exibição
- Escolha de avatar usando cartas da Pokémon TCG API
- Avatar circular no topo do site
- Cache SQLite para pesquisas de avatar
- Migração automática do banco antigo

ALTERAÇÕES NO BANCO:
A tabela usuarios recebe automaticamente os campos:
- nome_exibicao TEXT
- avatar_card_id TEXT
- avatar_imagem TEXT

Também foram criadas tabelas de cache:
- avatar_search_cache
- pokemon_card_cache

OBSERVAÇÃO:
Não é necessário apagar o banco pokedex.db. Ao iniciar o app.py, ele atualiza o banco automaticamente.
