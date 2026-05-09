from flask import Flask, render_template, redirect, url_for, session, jsonify, request, flash, make_response
import sqlite3
import hashlib
import os
import json
import re
import base64
import urllib.request
import urllib.error
import urllib.parse
import secrets
from datetime import datetime, timedelta
from functools import lru_cache

app = Flask(__name__)
app.secret_key = "tcgvault-chave-secreta-2025"

POKEMON_TCG_API_KEY = "94af63e4-e212-4a67-be09-bdae8765ffb9"
DB_PATH = os.path.join(os.path.dirname(__file__), "pokedex.db")

# ─── Chave Anthropic ──────────────────────────────────────────────────────────
# Coloque sua chave Anthropic aqui ou defina a variável de ambiente ANTHROPIC_API_KEY
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "SUA_CHAVE_ANTHROPIC_AQUI")

# ─── Recuperação de senha por e-mail ──────────────────────────────────────────
# Não coloque sua chave real direto no código. Use variáveis de ambiente.
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
MAIL_FROM = os.environ.get("MAIL_FROM", "Minha Pokédex TCG <onboarding@resend.dev>")
SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:5000").rstrip("/")

# ─── Banco de Dados ───────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Cria e atualiza o banco sem apagar dados existentes."""
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT UNIQUE NOT NULL,
                email TEXT,
                senha_hash TEXT NOT NULL,
                reset_token TEXT,
                reset_expira_em TEXT,
                nome_exibicao TEXT,
                avatar_card_id TEXT,
                avatar_imagem TEXT,
                avatar_pos_x REAL DEFAULT 50,
                avatar_pos_y REAL DEFAULT 50,
                avatar_zoom REAL DEFAULT 1,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS cartas_coletadas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER NOT NULL,
                card_id TEXT NOT NULL,
                set_id TEXT NOT NULL,
                coletada_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(usuario_id, card_id),
                FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS wishlist_cartas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER NOT NULL,
                card_id TEXT NOT NULL,
                set_id TEXT NOT NULL,
                nome TEXT,
                imagem TEXT,
                raridade TEXT,
                criada_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(usuario_id, card_id),
                FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS avatar_search_cache (
                query TEXT PRIMARY KEY,
                resposta_json TEXT NOT NULL,
                atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS pokemon_card_cache (
                card_id TEXT PRIMARY KEY,
                resposta_json TEXT NOT NULL,
                atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Migração segura para bancos antigos já existentes
        colunas = [r[1] for r in conn.execute("PRAGMA table_info(usuarios)").fetchall()]
        if "email" not in colunas:
            conn.execute("ALTER TABLE usuarios ADD COLUMN email TEXT")
        if "reset_token" not in colunas:
            conn.execute("ALTER TABLE usuarios ADD COLUMN reset_token TEXT")
        if "reset_expira_em" not in colunas:
            conn.execute("ALTER TABLE usuarios ADD COLUMN reset_expira_em TEXT")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_usuarios_email_unico ON usuarios(email) WHERE email IS NOT NULL AND email != ''")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_usuarios_reset_token ON usuarios(reset_token)")
        if "nome_exibicao" not in colunas:
            conn.execute("ALTER TABLE usuarios ADD COLUMN nome_exibicao TEXT")
        if "avatar_card_id" not in colunas:
            conn.execute("ALTER TABLE usuarios ADD COLUMN avatar_card_id TEXT")
        if "avatar_imagem" not in colunas:
            conn.execute("ALTER TABLE usuarios ADD COLUMN avatar_imagem TEXT")
        if "avatar_pos_x" not in colunas:
            conn.execute("ALTER TABLE usuarios ADD COLUMN avatar_pos_x REAL DEFAULT 50")
        if "avatar_pos_y" not in colunas:
            conn.execute("ALTER TABLE usuarios ADD COLUMN avatar_pos_y REAL DEFAULT 50")
        if "avatar_zoom" not in colunas:
            conn.execute("ALTER TABLE usuarios ADD COLUMN avatar_zoom REAL DEFAULT 1")

        conn.execute("UPDATE usuarios SET nome_exibicao = nome WHERE nome_exibicao IS NULL OR TRIM(nome_exibicao) = ''")
        conn.execute("UPDATE usuarios SET avatar_pos_x = 50 WHERE avatar_pos_x IS NULL")
        conn.execute("UPDATE usuarios SET avatar_pos_y = 50 WHERE avatar_pos_y IS NULL")
        conn.execute("UPDATE usuarios SET avatar_zoom = 1 WHERE avatar_zoom IS NULL OR avatar_zoom <= 0")
        conn.commit()

init_db()

def hash_senha(senha):
    return hashlib.sha256(senha.encode()).hexdigest()


def usuario_para_sessao(usuario):
    """Converte a linha do SQLite em um dicionário seguro para a sessão."""
    nome_exibicao = usuario["nome_exibicao"] if "nome_exibicao" in usuario.keys() and usuario["nome_exibicao"] else usuario["nome"]
    return {
        "id": usuario["id"],
        "nome": usuario["nome"],
        "email": usuario["email"] if "email" in usuario.keys() else None,
        "nome_exibicao": nome_exibicao,
        "avatar_card_id": usuario["avatar_card_id"] if "avatar_card_id" in usuario.keys() else None,
        "avatar_imagem": usuario["avatar_imagem"] if "avatar_imagem" in usuario.keys() else None,
        "avatar_pos_x": float(usuario["avatar_pos_x"]) if "avatar_pos_x" in usuario.keys() and usuario["avatar_pos_x"] is not None else 50,
        "avatar_pos_y": float(usuario["avatar_pos_y"]) if "avatar_pos_y" in usuario.keys() and usuario["avatar_pos_y"] is not None else 50,
        "avatar_zoom": float(usuario["avatar_zoom"]) if "avatar_zoom" in usuario.keys() and usuario["avatar_zoom"] is not None else 1,
    }


def atualizar_sessao_usuario(usuario):
    dados = usuario_para_sessao(usuario)
    session["usuario"] = dados
    session["usuario_id"] = dados["id"]
    session["usuario_nome"] = dados["nome"]
    session["nome_exibicao"] = dados["nome_exibicao"]
    return dados


def usuario_logado():
    uid = session.get("usuario_id") or (session.get("usuario") or {}).get("id")
    if not uid:
        return None
    with get_db() as conn:
        usuario = conn.execute("SELECT * FROM usuarios WHERE id = ?", (uid,)).fetchone()
    if not usuario:
        return None
    dados = usuario_para_sessao(usuario)
    session["usuario"] = dados
    session["usuario_id"] = dados["id"]
    session["usuario_nome"] = dados["nome"]
    session["nome_exibicao"] = dados["nome_exibicao"]
    return dados


@app.context_processor
def inject_usuario_atual():
    return {"usuario_atual": usuario_logado()}

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "usuario" not in session and "usuario_id" not in session:
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return decorated

# ─── Autenticação ─────────────────────────────────────────────────────────────

@app.route("/")
def index():
    if "usuario" in session:
        return redirect(url_for("colecoes"))
    return render_template("index.html")

def email_valido(email):
    return bool(re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email or ""))


@app.route("/cadastrar", methods=["POST"])
def cadastrar():
    nome = request.form.get("nome", "").strip()
    email = request.form.get("email", "").strip().lower()
    senha = request.form.get("senha", "").strip()

    if not nome or not email or not senha:
        flash("Preencha nome, e-mail e senha.", "erro")
        return redirect(url_for("index"))
    if len(nome) < 3:
        flash("Nome deve ter pelo menos 3 caracteres.", "erro")
        return redirect(url_for("index"))
    if not email_valido(email):
        flash("Informe um e-mail válido.", "erro")
        return redirect(url_for("index"))
    if len(senha) < 4:
        flash("Senha deve ter pelo menos 4 caracteres.", "erro")
        return redirect(url_for("index"))

    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO usuarios (nome, email, senha_hash, nome_exibicao) VALUES (?, ?, ?, ?)",
                (nome, email, hash_senha(senha), nome)
            )
            conn.commit()
            usuario = conn.execute("SELECT * FROM usuarios WHERE nome = ?", (nome,)).fetchone()
        atualizar_sessao_usuario(usuario)
        return redirect(url_for("colecoes"))
    except sqlite3.IntegrityError:
        flash("Esse nome de usuário ou e-mail já está em uso.", "erro")
        return redirect(url_for("index"))

@app.route("/entrar", methods=["POST"])
def entrar():
    identificador = request.form.get("nome", "").strip().lower()
    senha = request.form.get("senha", "").strip()

    with get_db() as conn:
        usuario = conn.execute(
            "SELECT * FROM usuarios WHERE (LOWER(nome) = ? OR LOWER(COALESCE(email, '')) = ?) AND senha_hash = ?",
            (identificador, identificador, hash_senha(senha))
        ).fetchone()

    if usuario:
        atualizar_sessao_usuario(usuario)
        return redirect(url_for("colecoes"))
    else:
        flash("Nome ou senha incorretos.", "erro")
        return redirect(url_for("index"))

@app.route("/sair")
def sair():
    session.clear()
    return redirect(url_for("index"))


# ─── API de Autenticação para modo offline/híbrido ───────────────────────────
@app.route("/api/auth/login", methods=["POST"])
def api_auth_login():
    data = request.get_json(silent=True) or {}
    identificador = (data.get("nome") or data.get("email") or "").strip().lower()
    senha = (data.get("senha") or "").strip()

    if not identificador or not senha:
        return jsonify({"ok": False, "erro": "Preencha usuário/e-mail e senha."}), 400

    with get_db() as conn:
        usuario = conn.execute(
            "SELECT * FROM usuarios WHERE (LOWER(nome) = ? OR LOWER(COALESCE(email, '')) = ?) AND senha_hash = ?",
            (identificador, identificador, hash_senha(senha))
        ).fetchone()

    if not usuario:
        return jsonify({"ok": False, "erro": "Nome ou senha incorretos."}), 401

    dados = atualizar_sessao_usuario(usuario)
    return jsonify({
        "ok": True,
        "usuario": dados
    })


@app.route("/api/auth/cadastrar", methods=["POST"])
def api_auth_cadastrar():
    data = request.get_json(silent=True) or {}
    nome = (data.get("nome") or "").strip()
    email = (data.get("email") or "").strip().lower()
    senha = (data.get("senha") or "").strip()

    if not nome or not email or not senha:
        return jsonify({"ok": False, "erro": "Preencha nome, e-mail e senha."}), 400
    if len(nome) < 3:
        return jsonify({"ok": False, "erro": "Nome deve ter pelo menos 3 caracteres."}), 400
    if not email_valido(email):
        return jsonify({"ok": False, "erro": "Informe um e-mail válido."}), 400
    if len(senha) < 4:
        return jsonify({"ok": False, "erro": "Senha deve ter pelo menos 4 caracteres."}), 400

    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO usuarios (nome, email, senha_hash, nome_exibicao) VALUES (?, ?, ?, ?)",
                (nome, email, hash_senha(senha), nome)
            )
            conn.commit()
            usuario = conn.execute("SELECT * FROM usuarios WHERE nome = ?", (nome,)).fetchone()
    except sqlite3.IntegrityError:
        return jsonify({"ok": False, "erro": "Esse nome de usuário ou e-mail já está em uso."}), 409

    dados = atualizar_sessao_usuario(usuario)
    return jsonify({
        "ok": True,
        "usuario": dados
    })


# ─── Recuperação de senha ────────────────────────────────────────────────────

def enviar_email_recuperacao(destinatario, nome, link):
    assunto = "Recuperação de senha — Minha Pokédex TCG"
    html = f"""
    <div style="font-family:Arial,sans-serif;background:#070a10;padding:24px;color:#e8faff;">
      <div style="max-width:560px;margin:auto;background:#111827;border:2px solid #d62828;border-radius:18px;padding:24px;">
        <h2 style="color:#ffd166;margin-top:0;">Minha Pokédex TCG</h2>
        <p>Olá, <strong>{nome}</strong>.</p>
        <p>Recebemos uma solicitação para redefinir sua senha.</p>
        <p>Este link expira em <strong>15 minutos</strong>.</p>
        <p style="margin:28px 0;">
          <a href="{link}" style="background:#ffd166;color:#171002;padding:14px 18px;border-radius:12px;text-decoration:none;font-weight:bold;">Redefinir minha senha</a>
        </p>
        <p style="font-size:13px;color:#aab;">Se você não pediu isso, ignore este e-mail.</p>
      </div>
    </div>
    """

    if not RESEND_API_KEY:
        print("\n[DEV] RESEND_API_KEY não configurada. Link de recuperação:", link, "\n")
        return False, "API key do Resend não configurada. Em desenvolvimento, veja o link no console do PyCharm."

    payload = json.dumps({
        "from": MAIL_FROM,
        "to": [destinatario],
        "subject": assunto,
        "html": html
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.resend.com/emails",
        data=payload,
        headers={
            "Authorization": f"Bearer {RESEND_API_KEY}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            if resp.status in (200, 201, 202):
                return True, "E-mail enviado."
            return False, f"Resposta inesperada do Resend: HTTP {resp.status}"
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        return False, f"Erro Resend HTTP {e.code}: {body[:300]}"
    except Exception as e:
        return False, f"Erro ao enviar e-mail: {str(e)}"


@app.route("/esqueci-senha", methods=["GET", "POST"])
def esqueci_senha():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if not email_valido(email):
            flash("Informe um e-mail válido.", "erro")
            return redirect(url_for("esqueci_senha"))

        with get_db() as conn:
            usuario = conn.execute("SELECT * FROM usuarios WHERE LOWER(COALESCE(email, '')) = ?", (email,)).fetchone()

            # Resposta genérica para não revelar se o e-mail existe.
            if usuario:
                token = secrets.token_urlsafe(32)
                expira = (datetime.utcnow() + timedelta(minutes=15)).isoformat(timespec="seconds")
                conn.execute(
                    "UPDATE usuarios SET reset_token = ?, reset_expira_em = ? WHERE id = ?",
                    (token, expira, usuario["id"])
                )
                conn.commit()
                link = f"{SITE_URL}{url_for('redefinir_senha', token=token)}"
                ok, detalhe = enviar_email_recuperacao(email, usuario["nome_exibicao"] or usuario["nome"], link)
                if not ok:
                    flash(detalhe, "erro")
                    return redirect(url_for("esqueci_senha"))

        flash("Se este e-mail estiver cadastrado, enviaremos um link de recuperação.", "sucesso")
        return redirect(url_for("index"))

    return render_template("esqueci_senha.html")


@app.route("/redefinir-senha/<token>", methods=["GET", "POST"])
def redefinir_senha(token):
    token = (token or "").strip()
    with get_db() as conn:
        usuario = conn.execute("SELECT * FROM usuarios WHERE reset_token = ?", (token,)).fetchone()

    if not usuario or not usuario["reset_expira_em"]:
        flash("Link inválido ou expirado. Solicite uma nova recuperação.", "erro")
        return redirect(url_for("esqueci_senha"))

    try:
        expira = datetime.fromisoformat(usuario["reset_expira_em"])
    except ValueError:
        expira = datetime.utcnow() - timedelta(minutes=1)

    if expira < datetime.utcnow():
        with get_db() as conn:
            conn.execute("UPDATE usuarios SET reset_token = NULL, reset_expira_em = NULL WHERE id = ?", (usuario["id"],))
            conn.commit()
        flash("Este link expirou. Solicite uma nova recuperação.", "erro")
        return redirect(url_for("esqueci_senha"))

    if request.method == "POST":
        senha = request.form.get("senha", "").strip()
        confirmar = request.form.get("confirmar", "").strip()
        if len(senha) < 4:
            flash("A nova senha deve ter pelo menos 4 caracteres.", "erro")
            return redirect(url_for("redefinir_senha", token=token))
        if senha != confirmar:
            flash("As senhas não conferem.", "erro")
            return redirect(url_for("redefinir_senha", token=token))

        with get_db() as conn:
            conn.execute(
                "UPDATE usuarios SET senha_hash = ?, reset_token = NULL, reset_expira_em = NULL WHERE id = ?",
                (hash_senha(senha), usuario["id"])
            )
            conn.commit()
        flash("Senha redefinida com sucesso. Faça login novamente.", "sucesso")
        return redirect(url_for("index"))

    return render_template("redefinir_senha.html", token=token)

# ─── Páginas ──────────────────────────────────────────────────────────────────

@app.route("/colecoes")
@login_required
def colecoes():
    return render_template("colecoes.html", usuario=session["usuario"])

@app.route("/colecao/<set_id>")
@login_required
def colecao(set_id):
    return render_template("colecao.html", usuario=session["usuario"], set_id=set_id)

@app.route("/minhas-cartas")
@login_required
def minha_colecao():
    usuario_id = session["usuario"]["id"]
    with get_db() as conn:
        cartas = conn.execute(
            "SELECT card_id, set_id FROM cartas_coletadas WHERE usuario_id = ? ORDER BY set_id",
            (usuario_id,)
        ).fetchall()
    return render_template("minha_colecao.html", usuario=session["usuario"], cartas=[dict(c) for c in cartas])

@app.route("/wishlist")
@login_required
def wishlist():
    usuario_id = session["usuario"]["id"]
    with get_db() as conn:
        desejadas = conn.execute(
            """
            SELECT card_id, set_id, nome, imagem, raridade, criada_em
              FROM wishlist_cartas
             WHERE usuario_id = ?
             ORDER BY criada_em DESC
            """,
            (usuario_id,)
        ).fetchall()
    return render_template("wishlist.html", usuario=session["usuario"], desejadas=[dict(c) for c in desejadas])


@app.route("/album")
@login_required
def album():
    """Álbum visual em formato de binder, organizado por páginas de 9 cartas."""
    usuario_id = session["usuario"]["id"]
    with get_db() as conn:
        cartas = conn.execute(
            "SELECT card_id, set_id FROM cartas_coletadas WHERE usuario_id = ? ORDER BY set_id, card_id",
            (usuario_id,)
        ).fetchall()
        total_cartas = conn.execute(
            "SELECT COUNT(*) AS total FROM cartas_coletadas WHERE usuario_id = ?",
            (usuario_id,)
        ).fetchone()["total"]
        total_sets = conn.execute(
            "SELECT COUNT(DISTINCT set_id) AS total FROM cartas_coletadas WHERE usuario_id = ?",
            (usuario_id,)
        ).fetchone()["total"]
    return render_template(
        "album.html",
        usuario=session["usuario"],
        cartas=[dict(c) for c in cartas],
        total_cartas=total_cartas,
        total_sets=total_sets
    )


def montar_conquistas(total_cartas, total_sets, total_wishlist):
    conquistas = [
        {"titulo": "Primeiro registro", "icone": "fa-seedling", "ok": total_cartas >= 1, "descricao": "Adicione sua primeira carta."},
        {"titulo": "Treinador em evolução", "icone": "fa-bolt", "ok": total_cartas >= 10, "descricao": "Tenha 10 cartas registradas."},
        {"titulo": "Colecionador dedicado", "icone": "fa-medal", "ok": total_cartas >= 50, "descricao": "Tenha 50 cartas registradas."},
        {"titulo": "Mestre da Pokédex", "icone": "fa-crown", "ok": total_cartas >= 150, "descricao": "Tenha 150 cartas registradas."},
        {"titulo": "Explorador de coleções", "icone": "fa-layer-group", "ok": total_sets >= 3, "descricao": "Registre cartas de 3 coleções diferentes."},
        {"titulo": "Caçador de sonhos", "icone": "fa-heart", "ok": total_wishlist >= 1, "descricao": "Adicione uma carta à lista de desejos."},
    ]
    return conquistas

# ─── Perfil do Usuário ───────────────────────────────────────────────────────

@app.route("/perfil", methods=["GET", "POST"])
@login_required
def perfil():
    usuario = usuario_logado()
    if not usuario:
        session.clear()
        return redirect(url_for("index"))

    if request.method == "POST":
        nome_exibicao = request.form.get("nome_exibicao", "").strip()
        email = request.form.get("email", "").strip().lower()
        if not nome_exibicao:
            flash("Informe um nome de exibição.", "erro")
            return redirect(url_for("perfil"))
        if len(nome_exibicao) > 40:
            flash("O nome de exibição deve ter até 40 caracteres.", "erro")
            return redirect(url_for("perfil"))
        if not email_valido(email):
            flash("Informe um e-mail válido para permitir recuperação de senha.", "erro")
            return redirect(url_for("perfil"))

        with get_db() as conn:
            try:
                conn.execute(
                    "UPDATE usuarios SET nome_exibicao = ?, email = ? WHERE id = ?",
                    (nome_exibicao, email, session["usuario_id"])
                )
            except sqlite3.IntegrityError:
                flash("Este e-mail já está sendo usado por outro perfil.", "erro")
                return redirect(url_for("perfil"))
            conn.commit()
            usuario_db = conn.execute("SELECT * FROM usuarios WHERE id = ?", (session["usuario_id"],)).fetchone()
        atualizar_sessao_usuario(usuario_db)
        flash("Perfil atualizado com sucesso.", "sucesso")
        return redirect(url_for("perfil"))

    with get_db() as conn:
        total_cartas = conn.execute(
            "SELECT COUNT(*) AS total FROM cartas_coletadas WHERE usuario_id = ?",
            (session["usuario_id"],)
        ).fetchone()["total"]
        total_sets = conn.execute(
            "SELECT COUNT(DISTINCT set_id) AS total FROM cartas_coletadas WHERE usuario_id = ?",
            (session["usuario_id"],)
        ).fetchone()["total"]
        total_wishlist = conn.execute(
            "SELECT COUNT(*) AS total FROM wishlist_cartas WHERE usuario_id = ?",
            (session["usuario_id"],)
        ).fetchone()["total"]

    return render_template(
        "perfil.html",
        usuario=usuario,
        total_cartas=total_cartas,
        total_sets=total_sets,
        total_wishlist=total_wishlist,
        conquistas=montar_conquistas(total_cartas, total_sets, total_wishlist)
    )


def _tcg_request(url, timeout=12):
    headers = {"User-Agent": "MinhaPokedexTCG/1.0"}
    if POKEMON_TCG_API_KEY:
        headers["X-Api-Key"] = POKEMON_TCG_API_KEY
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


@app.route("/api/perfil")
@login_required
def api_perfil():
    usuario = usuario_logado()
    return jsonify({"ok": True, "usuario": usuario})


@app.route("/api/perfil/buscar-avatar")
@login_required
def api_buscar_avatar():
    termo = request.args.get("q", "").strip()
    if len(termo) < 2:
        return jsonify({"ok": False, "erro": "Digite pelo menos 2 letras para pesquisar."}), 400

    chave_cache = termo.lower()
    with get_db() as conn:
        cache = conn.execute(
            "SELECT resposta_json FROM avatar_search_cache WHERE query = ?",
            (chave_cache,)
        ).fetchone()
        if cache:
            return jsonify({"ok": True, "data": json.loads(cache["resposta_json"]), "cache": True})

    try:
        q = f'name:"{termo}*"'
        url = "https://api.pokemontcg.io/v2/cards?q=" + urllib.parse.quote(q) + "&pageSize=24&orderBy=name"
        resposta = _tcg_request(url)
        cards = resposta.get("data", [])

        dados_limpos = []
        for c in cards:
            img = (c.get("images") or {}).get("small") or ""
            if not img:
                continue
            item = {
                "id": c.get("id"),
                "name": c.get("name"),
                "number": c.get("number"),
                "rarity": c.get("rarity"),
                "set": {
                    "id": (c.get("set") or {}).get("id"),
                    "name": (c.get("set") or {}).get("name")
                },
                "images": {"small": img}
            }
            dados_limpos.append(item)

        with get_db() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO avatar_search_cache (query, resposta_json, atualizado_em) VALUES (?, ?, CURRENT_TIMESTAMP)",
                (chave_cache, json.dumps(dados_limpos, ensure_ascii=False))
            )
            for item in dados_limpos:
                conn.execute(
                    "INSERT OR REPLACE INTO pokemon_card_cache (card_id, resposta_json, atualizado_em) VALUES (?, ?, CURRENT_TIMESTAMP)",
                    (item["id"], json.dumps(item, ensure_ascii=False))
                )
            conn.commit()

        return jsonify({"ok": True, "data": dados_limpos, "cache": False})
    except Exception as e:
        return jsonify({"ok": False, "erro": f"Erro ao buscar cartas: {str(e)}"}), 500


@app.route("/api/perfil/avatar", methods=["POST"])
@login_required
def api_salvar_avatar():
    data = request.get_json(silent=True) or {}
    card_id = (data.get("card_id") or "").strip()
    avatar_imagem = (data.get("avatar_imagem") or "").strip()

    try:
        avatar_pos_x = float(data.get("avatar_pos_x", 50))
        avatar_pos_y = float(data.get("avatar_pos_y", 50))
        avatar_zoom = float(data.get("avatar_zoom", 1))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "erro": "Ajuste de imagem inválido."}), 400

    avatar_pos_x = max(0, min(100, avatar_pos_x))
    avatar_pos_y = max(0, min(100, avatar_pos_y))
    avatar_zoom = max(1, min(2.5, avatar_zoom))

    if not card_id or not avatar_imagem:
        return jsonify({"ok": False, "erro": "Escolha uma carta válida."}), 400

    # Segurança: salva apenas no usuário da sessão atual.
    with get_db() as conn:
        conn.execute(
            """
            UPDATE usuarios
               SET avatar_card_id = ?,
                   avatar_imagem = ?,
                   avatar_pos_x = ?,
                   avatar_pos_y = ?,
                   avatar_zoom = ?
             WHERE id = ?
            """,
            (card_id, avatar_imagem, avatar_pos_x, avatar_pos_y, avatar_zoom, session["usuario_id"])
        )
        conn.commit()
        usuario_db = conn.execute("SELECT * FROM usuarios WHERE id = ?", (session["usuario_id"],)).fetchone()

    dados = atualizar_sessao_usuario(usuario_db)
    return jsonify({"ok": True, "usuario": dados})


# ─── Scanner de Cartas Físicas ────────────────────────────────────────────────

@app.route("/scanner")
@login_required
def scanner():
    return render_template("scanner.html", usuario=session["usuario"])


@app.route("/api/scanner/identificar", methods=["POST"])
@login_required
def scanner_identificar():
    """
    Recebe uma imagem em base64 de uma carta física Pokémon TCG,
    usa Claude Vision para extrair nome + número + coleção,
    depois confirma na Pokémon TCG API oficial e retorna os dados completos.
    """
    data = request.get_json()
    imagem_b64 = data.get("imagem_base64", "")

    if not imagem_b64:
        return jsonify({"ok": False, "erro": "Imagem não recebida."})

    if not ANTHROPIC_API_KEY or ANTHROPIC_API_KEY == "SUA_CHAVE_ANTHROPIC_AQUI":
        return jsonify({"ok": False, "erro": "Chave da API Anthropic não configurada no servidor."})

    # ── 1. Claude Vision: extrai informações da carta ─────────────────────────
    try:
        claude_payload = json.dumps({
            "model": "claude-opus-4-5",
            "max_tokens": 400,
            "messages": [{
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/jpeg",
                            "data": imagem_b64
                        }
                    },
                    {
                        "type": "text",
                        "text": (
                            "Esta é uma carta física do jogo de cartas Pokémon TCG. "
                            "Analise a imagem e extraia EXATAMENTE as seguintes informações visíveis na carta:\n\n"
                            "Responda APENAS em JSON válido, sem texto extra, sem markdown, no formato:\n"
                            '{"nome": "Nome do Pokémon ou carta em inglês", '
                            '"numero": "Número da carta exatamente como aparece (ex: 025/198 ou TG15)", '
                            '"colecao": "Nome exato da coleção/expansão em inglês (ex: Obsidian Flames, Paldea Evolved)", '
                            '"set_codigo": "Código da coleção se visível (ex: PAL, OBF, MEW, PAR)", '
                            '"tipo": "Pokémon ou Trainer ou Energy", '
                            '"confianca": "alta ou media ou baixa"}'
                            "\n\nSe algum campo não for visível, use null. "
                            "O nome da coleção geralmente aparece no canto inferior da carta ao lado do número."
                        )
                    }
                ]
            }]
        }).encode("utf-8")

        req_claude = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=claude_payload,
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json"
            },
            method="POST"
        )

        with urllib.request.urlopen(req_claude, timeout=30) as resp:
            claude_data = json.loads(resp.read().decode("utf-8"))

        # Extrai o texto da resposta Claude
        texto = ""
        for bloco in claude_data.get("content", []):
            if bloco.get("type") == "text":
                texto += bloco["text"]

        # Limpa possível markdown residual
        texto = texto.strip()
        if texto.startswith("```"):
            texto = re.sub(r"^```[a-z]*\n?", "", texto)
            texto = re.sub(r"```$", "", texto).strip()

        info_carta = json.loads(texto)

    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")
        return jsonify({"ok": False, "erro": f"Erro na API Claude (HTTP {e.code}): {body[:200]}"})
    except urllib.error.URLError as e:
        return jsonify({"ok": False, "erro": f"Erro de conexão com Claude: {e.reason}"})
    except json.JSONDecodeError:
        return jsonify({"ok": False, "erro": "Não foi possível interpretar a imagem. Tente com melhor iluminação e enquadramento."})
    except Exception as e:
        return jsonify({"ok": False, "erro": f"Erro inesperado na leitura: {str(e)}"})

    nome = info_carta.get("nome")
    numero = info_carta.get("numero")
    colecao = info_carta.get("colecao")
    set_codigo = info_carta.get("set_codigo")

    if not nome:
        return jsonify({"ok": False, "erro": "Carta não identificada. Verifique a iluminação e tente novamente."})

    # ── 2. Pokémon TCG API: confirma e busca a carta oficial ─────────────────
    try:
        card = None

        # Estratégia 1: nome + coleção exata
        if nome and colecao:
            q = f'name:"{nome}" set.name:"{colecao}"'
            url_busca = f"https://api.pokemontcg.io/v2/cards?q={urllib.parse.quote(q)}&pageSize=20"
            req_tcg = urllib.request.Request(url_busca, headers={"X-Api-Key": POKEMON_TCG_API_KEY})
            with urllib.request.urlopen(req_tcg, timeout=12) as resp:
                tcg_data = json.loads(resp.read().decode("utf-8"))
            cards = tcg_data.get("data", [])

            # Filtra por número se disponível
            if numero and cards:
                num_limpo = _normalizar_numero_carta(numero).split("/")[0]
                for c in cards:
                    if _normalizar_numero_carta(str(c.get("number", ""))).split("/")[0] == num_limpo:
                        card = c
                        break

            if not card and cards:
                card = cards[0]

        # Estratégia 2: nome + código do set
        if not card and nome and set_codigo:
            q2 = f'name:"{nome}" set.id:"{set_codigo.lower()}"'
            url2 = f"https://api.pokemontcg.io/v2/cards?q={urllib.parse.quote(q2)}&pageSize=10"
            req2 = urllib.request.Request(url2, headers={"X-Api-Key": POKEMON_TCG_API_KEY})
            with urllib.request.urlopen(req2, timeout=12) as resp2:
                d2 = json.loads(resp2.read().decode("utf-8"))
            cards2 = d2.get("data", [])
            if cards2:
                card = cards2[0]

        # Estratégia 3: só nome, mais recente
        if not card and nome:
            q3 = f'name:"{nome}"'
            url3 = f"https://api.pokemontcg.io/v2/cards?q={urllib.parse.quote(q3)}&orderBy=-set.releaseDate&pageSize=5"
            req3 = urllib.request.Request(url3, headers={"X-Api-Key": POKEMON_TCG_API_KEY})
            with urllib.request.urlopen(req3, timeout=12) as resp3:
                d3 = json.loads(resp3.read().decode("utf-8"))
            cards3 = d3.get("data", [])
            if cards3:
                card = cards3[0]

        if not card:
            return jsonify({
                "ok": False,
                "erro": f"'{nome}' identificada mas não encontrada no banco oficial. Tente buscar manualmente na coleção."
            })

    except Exception as e:
        return jsonify({"ok": False, "erro": f"Erro ao consultar banco de cartas: {str(e)}"})

    # ── 3. Verifica se já está na coleção do usuário ──────────────────────────
    usuario_id = session["usuario"]["id"]
    ja_coletada = False
    with get_db() as conn:
        existe = conn.execute(
            "SELECT id FROM cartas_coletadas WHERE usuario_id = ? AND card_id = ?",
            (usuario_id, card["id"])
        ).fetchone()
        if existe:
            ja_coletada = True

    return jsonify({
        "ok": True,
        "card": card,
        "set_id": card.get("set", {}).get("id", ""),
        "ja_coletada": ja_coletada,
        "info_reconhecida": info_carta
    })


# ─── Integração PT-BR (TCGdex) ───────────────────────────────────────────────

TCGDEX_BASE_URL = "https://api.tcgdex.net/v2/pt-br"


def _normalizar_numero_carta(numero):
    """Padroniza números para comparar dados da Pokémon TCG API com a TCGdex."""
    if numero is None:
        return ""
    valor = str(numero).strip().upper()
    valor = valor.replace(" ", "")

    if valor.isdigit():
        return str(int(valor))

    m = re.match(r"^([A-Z]+)0*([0-9]+)(.*)$", valor)
    if m:
        return f"{m.group(1)}{int(m.group(2))}{m.group(3)}"
    return valor


def _candidatos_tcgdex_set_id(set_id):
    set_id = (set_id or "").strip()
    candidatos = []

    def add(v):
        if v and v not in candidatos:
            candidatos.append(v)

    add(set_id)

    m = re.match(r"^(sv)(\d+)(?:pt(\d+))?$", set_id, re.I)
    if m:
        prefixo = m.group(1).lower()
        num = int(m.group(2))
        parte = m.group(3)
        add(f"{prefixo}{num:02d}")
        add(f"{prefixo}{num}")
        if parte:
            add(f"{prefixo}{num:02d}.{parte}")
            add(f"{prefixo}{num}.{parte}")
            add(f"{prefixo}{num:02d}pt{parte}")
            add(f"{prefixo}{num}pt{parte}")

    m = re.match(r"^([a-z]+)(\d+)pt(\d+)$", set_id, re.I)
    if m:
        add(f"{m.group(1).lower()}{int(m.group(2))}.{m.group(3)}")

    return candidatos


@lru_cache(maxsize=256)
def _buscar_set_tcgdex_ptbr(set_id):
    ultimo_erro = None
    for candidato in _candidatos_tcgdex_set_id(set_id):
        url = f"{TCGDEX_BASE_URL}/sets/{candidato}"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "MinhaPokedexTCG/1.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    return candidato, data
        except urllib.error.HTTPError as e:
            ultimo_erro = f"HTTP {e.code}"
            continue
        except Exception as e:
            ultimo_erro = str(e)
            continue
    return None, {"erro": ultimo_erro or "Set PT-BR não encontrado"}


@app.route("/api/ptbr-disponibilidade/<set_id>")
@login_required
def ptbr_disponibilidade(set_id):
    tcgdex_id, data = _buscar_set_tcgdex_ptbr(set_id)
    if not tcgdex_id or not isinstance(data, dict):
        return jsonify({
            "ok": False,
            "set_id": set_id,
            "tcgdex_set_id": None,
            "numeros_ptbr": [],
            "nomes_ptbr": {},
            "mensagem": "Não foi possível confirmar versões PT-BR para esta coleção."
        })

    cards = data.get("cards") or []
    numeros = []
    nomes = {}
    for c in cards:
        local_id = _normalizar_numero_carta(c.get("localId"))
        if local_id:
            numeros.append(local_id)
            nomes[local_id] = c.get("name") or ""

    return jsonify({
        "ok": True,
        "set_id": set_id,
        "tcgdex_set_id": tcgdex_id,
        "nome_set_ptbr": data.get("name"),
        "total_ptbr": len(numeros),
        "numeros_ptbr": numeros,
        "nomes_ptbr": nomes
    })




# ─── Proxy com cache para Pokémon TCG API ────────────────────────────────────
def _json_response_cacheado(data, max_age=21600):
    """Retorna JSON com cache HTTP para deixar o carregamento mais rápido."""
    resp = jsonify(data)
    resp.headers["Cache-Control"] = f"public, max-age={max_age}"
    return resp

@lru_cache(maxsize=512)
def _tcg_get_json(url):
    """Busca dados na Pokémon TCG API e guarda em cache de memória no servidor."""
    req = urllib.request.Request(url, headers={"X-Api-Key": POKEMON_TCG_API_KEY, "User-Agent": "Mozilla/5.0 MinhaPokedexTCG/1.0"})
    with urllib.request.urlopen(req, timeout=18) as resp:
        return json.loads(resp.read().decode("utf-8"))

@app.route("/api/tcg/sets")
@login_required
def api_tcg_sets():
    """Coleções oficiais. Usado no lugar da chamada direta no navegador."""
    url = "https://api.pokemontcg.io/v2/sets?orderBy=-releaseDate"
    try:
        return _json_response_cacheado(_tcg_get_json(url), max_age=21600)
    except Exception as e:
        return jsonify({"data": [], "erro": str(e)}), 502

@app.route("/api/tcg/set/<set_id>")
@login_required
def api_tcg_set(set_id):
    """Dados de uma coleção específica."""
    safe_set_id = urllib.parse.quote(set_id)
    url = f"https://api.pokemontcg.io/v2/sets/{safe_set_id}"
    try:
        return _json_response_cacheado(_tcg_get_json(url), max_age=21600)
    except Exception as e:
        return jsonify({"data": None, "erro": str(e)}), 502

@app.route("/api/tcg/cards/<set_id>")
@login_required
def api_tcg_cards_set(set_id):
    """Cartas de uma coleção. Retorna todas, ordenadas por número, com cache."""
    q = urllib.parse.quote(f"set.id:{set_id}")
    url = f"https://api.pokemontcg.io/v2/cards?q={q}&orderBy=number&pageSize=500"
    try:
        return _json_response_cacheado(_tcg_get_json(url), max_age=21600)
    except Exception as e:
        return jsonify({"data": [], "erro": str(e)}), 502

@app.route("/api/cache/limpar")
@login_required
def api_cache_limpar():
    """Opcional: limpa o cache se alguma informação da API ficar presa/desatualizada."""
    _tcg_get_json.cache_clear()
    _buscar_set_tcgdex_ptbr.cache_clear()
    return jsonify({"ok": True, "mensagem": "Cache limpo com sucesso."})

# ─── PWA / Modo offline ──────────────────────────────────────────────────────
@app.route("/manifest.webmanifest", endpoint="manifest_webmanifest")
def manifest_webmanifest():
    manifest = {
        "name": "Minha Pokédex TCG",
        "short_name": "Pokédex TCG",
        "description": "Catálogo pessoal de cartas Pokémon TCG com modo híbrido online/offline.",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#070a10",
        "theme_color": "#d62828",
        "orientation": "portrait",
        "icons": [
            {"src": "/static/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png"}
        ]
    }
    resp = jsonify(manifest)
    resp.headers["Content-Type"] = "application/manifest+json; charset=utf-8"
    return resp

@app.route("/sw.js")
def service_worker():
    return app.send_static_file("sw.js")

@app.route("/offline.html")
def offline_page():
    return app.send_static_file("offline.html")

@app.route("/api/offline/bootstrap")
@login_required
def api_offline_bootstrap():
    usuario_id = session["usuario"]["id"]
    with get_db() as conn:
        cartas = conn.execute(
            "SELECT card_id, set_id FROM cartas_coletadas WHERE usuario_id = ? ORDER BY coletada_em DESC",
            (usuario_id,)
        ).fetchall()
    return jsonify({
        "ok": True,
        "usuario": session["usuario"],
        "cartas": [dict(c) for c in cartas]
    })

@app.route("/api/offline/sync", methods=["POST"])
@login_required
def api_offline_sync():
    data = request.get_json(silent=True) or {}
    acoes = data.get("acoes") or []
    usuario_id = session["usuario"]["id"]

    with get_db() as conn:
        for acao in acoes:
            card_id = acao.get("card_id")
            set_id = acao.get("set_id")
            tipo = acao.get("tipo") or acao.get("acao")
            if not card_id or not set_id:
                continue

            if tipo in ("remover", "remove", "removida"):
                conn.execute(
                    "DELETE FROM cartas_coletadas WHERE usuario_id = ? AND card_id = ?",
                    (usuario_id, card_id)
                )
            else:
                conn.execute(
                    "INSERT OR IGNORE INTO cartas_coletadas (usuario_id, card_id, set_id) VALUES (?, ?, ?)",
                    (usuario_id, card_id, set_id)
                )
        conn.commit()

    return jsonify({"ok": True, "sincronizadas": len(acoes)})

# ─── Lista de Desejos / Wishlist ─────────────────────────────────────────────
@app.route("/api/wishlist/<set_id>")
@login_required
def api_wishlist_set(set_id):
    usuario_id = session["usuario"]["id"]
    with get_db() as conn:
        rows = conn.execute(
            "SELECT card_id FROM wishlist_cartas WHERE usuario_id = ? AND set_id = ?",
            (usuario_id, set_id)
        ).fetchall()
    return jsonify({"desejadas": [r["card_id"] for r in rows]})

@app.route("/api/wishlist", methods=["POST"])
@login_required
def api_wishlist_toggle():
    data = request.get_json(silent=True) or {}
    card_id = (data.get("card_id") or "").strip()
    set_id = (data.get("set_id") or "").strip()
    nome = (data.get("nome") or "").strip()
    imagem = (data.get("imagem") or "").strip()
    raridade = (data.get("raridade") or "").strip()
    usuario_id = session["usuario"]["id"]

    if not card_id or not set_id:
        return jsonify({"ok": False, "erro": "Carta inválida."}), 400

    with get_db() as conn:
        existe = conn.execute(
            "SELECT id FROM wishlist_cartas WHERE usuario_id = ? AND card_id = ?",
            (usuario_id, card_id)
        ).fetchone()
        if existe:
            conn.execute("DELETE FROM wishlist_cartas WHERE usuario_id = ? AND card_id = ?", (usuario_id, card_id))
            conn.commit()
            return jsonify({"ok": True, "status": "removida"})
        conn.execute(
            """
            INSERT OR IGNORE INTO wishlist_cartas
            (usuario_id, card_id, set_id, nome, imagem, raridade)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (usuario_id, card_id, set_id, nome, imagem, raridade)
        )
        conn.commit()
    return jsonify({"ok": True, "status": "adicionada"})

# ─── API Interna ──────────────────────────────────────────────────────────────

@app.route("/api/colecionar", methods=["POST"])
@login_required
def colecionar():
    data = request.get_json()
    card_id = data.get("card_id")
    set_id = data.get("set_id")
    usuario_id = session["usuario"]["id"]

    with get_db() as conn:
        existente = conn.execute(
            "SELECT id FROM cartas_coletadas WHERE usuario_id = ? AND card_id = ?",
            (usuario_id, card_id)
        ).fetchone()

        if existente:
            conn.execute("DELETE FROM cartas_coletadas WHERE usuario_id = ? AND card_id = ?", (usuario_id, card_id))
            conn.commit()
            return jsonify({"status": "removida"})
        else:
            conn.execute(
                "INSERT INTO cartas_coletadas (usuario_id, card_id, set_id) VALUES (?, ?, ?)",
                (usuario_id, card_id, set_id)
            )
            conn.commit()
            return jsonify({"status": "coletada"})

@app.route("/api/minhas-cartas/<set_id>")
@login_required
def minhas_cartas_set(set_id):
    usuario_id = session["usuario"]["id"]
    with get_db() as conn:
        cartas = conn.execute(
            "SELECT card_id FROM cartas_coletadas WHERE usuario_id = ? AND set_id = ?",
            (usuario_id, set_id)
        ).fetchall()
    return jsonify({"coletadas": [c["card_id"] for c in cartas]})

@app.route("/api/stats")
@login_required
def stats():
    usuario_id = session["usuario"]["id"]
    with get_db() as conn:
        total = conn.execute(
            "SELECT COUNT(*) as total FROM cartas_coletadas WHERE usuario_id = ?",
            (usuario_id,)
        ).fetchone()["total"]
        sets = conn.execute(
            "SELECT set_id, COUNT(*) as qtd FROM cartas_coletadas WHERE usuario_id = ? GROUP BY set_id",
            (usuario_id,)
        ).fetchall()
        wishlist_total = conn.execute(
            "SELECT COUNT(*) as total FROM wishlist_cartas WHERE usuario_id = ?",
            (usuario_id,)
        ).fetchone()["total"]
    return jsonify({"total": total, "wishlist": wishlist_total, "por_set": [dict(s) for s in sets]})

@app.route("/api/key")
@login_required
def api_key():
    return jsonify({"key": POKEMON_TCG_API_KEY})

if __name__ == "__main__":
    app.run(debug=True)