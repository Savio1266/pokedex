ATUALIZAÇÃO - INDICADOR PT-BR NAS CARTAS

Arquivos atualizados:
- app.py
- templates/colecao.html

O que foi adicionado:
1. Nova rota interna no Flask:
   /api/ptbr-disponibilidade/<set_id>

2. Consulta auxiliar à TCGdex em Português-BR:
   https://api.tcgdex.net/v2/pt-br

3. Indicador visual em cada carta dentro da coleção:
   - PT-BR confirmado
   - PT-BR não localizado
   - PT-BR verificando/indisponível

4. Filtros extras na tela da coleção:
   - PT-BR
   - Sem PT-BR

5. Informação dentro do modal da carta, mostrando se há registro PT-BR e, quando disponível, o nome localizado.

Observação importante:
A Pokémon TCG API continua sendo a base principal das coleções, imagens e cartas. A TCGdex é usada apenas como apoio para confirmar disponibilidade/localização em Português-BR.

Instalação:
Substitua o app.py atual e a pasta templates pelos arquivos deste pacote. Não é necessário instalar biblioteca nova, pois a consulta foi feita com bibliotecas nativas do Python.
