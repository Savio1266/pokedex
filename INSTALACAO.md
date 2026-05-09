# 🃏 TCG Vault — Guia de Instalação

## Estrutura do Projeto

```
pokedex_tcg/
├── app.py                  ← Backend Flask
├── wsgi.py                 ← Entry point PythonAnywhere
├── requirements.txt        ← Dependências
├── pokedex.db              ← Banco de dados (criado automaticamente)
└── templates/
    ├── base.html
    ├── index.html          ← Tela de login/cadastro
    ├── colecoes.html       ← Lista de coleções
    ├── colecao.html        ← Cartas de uma coleção
    └── minha_colecao.html  ← Suas cartas coletadas
```

---

## Instalação no PythonAnywhere

### 1. Upload dos arquivos
- No painel do PythonAnywhere → **Files**
- Crie a pasta `/home/seuusuario/pokedex_tcg/`
- Faça upload de todos os arquivos (respeitando a pasta `templates/`)

### 2. Instalar dependências
No console **Bash** do PythonAnywhere:
```bash
pip3.10 install flask requests --user
```

### 3. Configurar o Web App
- Painel → **Web** → **Add a new web app**
- Escolha: **Manual configuration** → Python 3.10
- **Source code**: `/home/seuusuario/pokedex_tcg`
- Clique no link do **WSGI file** e substitua todo o conteúdo por:

```python
import sys
project_path = '/home/seuusuario/pokedex_tcg'
if project_path not in sys.path:
    sys.path.insert(0, project_path)
from app import app as application
```

- Clique em **Save** e depois em **Reload**

### 4. Acessar
Abra: `https://seuusuario.pythonanywhere.com`

Crie sua conta e comece a colecionar! 🎴

---

## Problemas Comuns

| Problema | Solução |
|---|---|
| `ModuleNotFoundError: flask` | `pip3.10 install flask --user` |
| Cartas não carregam | Adicione `api.pokemontcg.io` na whitelist do PythonAnywhere (Painel → Network) |
| Erro 500 | Verifique os logs em Painel → Web → Error log |
