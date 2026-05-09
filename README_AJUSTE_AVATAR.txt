ATUALIZAÇÃO: AJUSTE DE ENQUADRAMENTO DO AVATAR

O que foi acrescentado:

1. Novos campos no banco de dados, criados automaticamente ao rodar o app.py:
   - avatar_pos_x REAL DEFAULT 50
   - avatar_pos_y REAL DEFAULT 50
   - avatar_zoom REAL DEFAULT 1

2. Na tela Meu Perfil:
   - o usuário escolhe uma carta como avatar;
   - depois pode ajustar horizontal, vertical e zoom;
   - o ajuste aparece em tempo real na prévia circular;
   - o botão "Salvar ajuste da imagem" grava tudo no banco.

3. No topo do site:
   - o avatar circular passa a respeitar o enquadramento salvo.

Como instalar:

1. Substitua os arquivos do projeto pelos arquivos deste ZIP.
2. Rode o app.py normalmente no PyCharm.
3. Entre no site, acesse Meu Perfil e escolha/ajuste a carta.
4. O banco será migrado automaticamente, sem apagar usuários ou cartas já salvas.

Observação:
O ajuste não recorta nem altera a imagem original. Ele salva apenas posição horizontal, posição vertical e zoom, mantendo a imagem pequena da carta salva no perfil.
