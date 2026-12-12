"""Contas adultas autodeclaradas e sessões do piloto."""
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import smtplib
import sqlite3
import ssl
import time
from email.message import EmailMessage
from uuid import uuid4

from .moderacao import termo_improprio
from .persistencia import ApiError

AGES = ("18-24", "25-34", "35-44", "45-59", "60+")
GENDERS = ("", "mulher", "homem", "outro", "nao_informar")
SESSION_SECONDS = 7 * 24 * 60 * 60
# Mesma lista de esportes dos encontros (encontros.js). Preferências são
# opcionais e só pré-selecionam filtros; nunca escondem resultados.
SPORTS = (
    "Futebol", "Futsal", "Vôlei", "Vôlei de areia", "Basquete", "Tênis",
    "Beach tennis", "Futevôlei", "Caminhada", "Corrida", "Skate",
    "Exercícios no PEC", "Alongamento", "Natação", "Bocha paralímpica",
    "Goalball", "Atletismo", "Tênis em cadeira de rodas", "Basquete em cadeira de rodas",
)
MAX_SPORTS = 5
ADMIN_LOGIN = "admin"
PASSWORD_MIN = 8
# Até 64: cabe uma frase-senha, que é mais fácil de lembrar e mais difícil de adivinhar.
PASSWORD_MAX = 64
RESET_SECONDS = 60 * 60
EMAIL_MAX = 254
EMAIL_RE = re.compile(r"[^\s@<>\r\n]+@[^\s@<>\r\n]+\.[^\s@<>\r\n]+")
REMETENTE = "pontoativo.org@gmail.com"
log = logging.getLogger(__name__)


def clean_email(value):
    """E-mail de recuperação, em minúsculas; vazio quando não veio."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ApiError(400, "Informe um e-mail válido.")
    value = value.strip().casefold()
    if value and (len(value) > EMAIL_MAX or not EMAIL_RE.fullmatch(value)):
        raise ApiError(400, "Informe um e-mail válido.")
    return value


def recuperacao_configurada():
    return bool(os.environ.get("PONTOATIVO_GMAIL_APP_PASSWORD", "").strip())


def enviar_link_redefinicao(email, apelido, link):
    """Manda o link pelo Gmail do projeto. Roda numa thread: falhas só vão para o log."""
    senha = os.environ.get("PONTOATIVO_GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
    mensagem = EmailMessage()
    mensagem["From"] = f"PontoAtivo <{REMETENTE}>"
    mensagem["To"] = email
    mensagem["Subject"] = "PontoAtivo — redefinir sua senha"
    mensagem.set_content(
        f"Olá, {apelido}!\n\n"
        "Recebemos um pedido para redefinir a senha da sua conta no PontoAtivo.\n"
        f"Para escolher uma senha nova, abra este link (vale por 1 hora e só uma vez):\n\n{link}\n\n"
        "Se não foi você, ignore este e-mail: sua senha continua a mesma.\n"
    )
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15,
                              context=ssl.create_default_context()) as smtp:
            smtp.login(REMETENTE, senha)
            smtp.send_message(mensagem, from_addr=REMETENTE, to_addrs=[email])
    except (OSError, smtplib.SMTPException) as erro:
        log.warning("Falha ao enviar o e-mail de redefinição: %s", type(erro).__name__)


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return salt + ":" + digest.hex()


def public_user(row, preferences=None):
    if row["login"] == ADMIN_LOGIN:
        return {"admin": True, "id": row["id"], "apelido": row["nickname"]}
    user = {
        "admin": False,
        "id": row["id"], "apelido": row["nickname"], "idade": row["age"],
        "genero": row["gender"] if "gender" in row.keys() else "",
        "genero_visivel": bool(row["gender_visible"]),
        "preferencias": preferences or {"esportes": [], "regiao": ""},
    }
    # Só a própria pessoa recebe o e-mail (as consultas de perfil não leem essa coluna).
    if "email" in row.keys():
        user["email"] = row["email"]
    return user


def _read_preferences(db, user_id):
    row = db.execute("SELECT sports, region FROM preferences WHERE user_id=?", (user_id,)).fetchone()
    if not row:
        return {"esportes": [], "regiao": ""}
    return {"esportes": json.loads(row["sports"]), "regiao": row["region"]}


def _open_session(db, user_id, now):
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires < ?", (now,))
    db.execute("INSERT INTO sessions VALUES(?,?,?)",
               (hashlib.sha256(token.encode()).hexdigest(), user_id, now + SESSION_SECONDS))
    return token


class Accounts:
    def __init__(self, db, regions=()):
        self.db = db
        # Regiões válidas para a preferência (as mesmas do mapa); vazio aceita qualquer nome curto.
        self.regions = frozenset(regions)
        self.dummy_password = password_hash("invalid-password-placeholder")

    def list_profiles(self):
        with self.db.transaction() as db:
            return [dict(row) for row in db.execute(
                "SELECT id, nickname AS apelido FROM users WHERE login<>? ORDER BY nickname COLLATE NOCASE, id",
                (ADMIN_LOGIN,),
            )]

    def read_profile(self, user_id):
        with self.db.transaction() as db:
            row = db.execute(
                "SELECT id, login, nickname, age, gender, gender_visible FROM users WHERE id=? AND login<>?",
                (user_id, ADMIN_LOGIN),
            ).fetchone()
            if row is None:
                raise ApiError(404, "Pessoa não encontrada.")
            profile = public_user(row, _read_preferences(db, user_id))
            if not profile.pop("genero_visivel"):
                profile.pop("genero")
            return profile

    def clean_preferences(self, data):
        sports = data.get("esportes", [])
        region = data.get("regiao", "")
        if isinstance(sports, str):
            sports = [sports] if sports else []
        if not isinstance(sports, list) or not all(isinstance(s, str) for s in sports):
            raise ApiError(400, "Escolha os esportes da lista.")
        sports = list(dict.fromkeys(sports))  # sem repetição, na ordem escolhida
        if len(sports) > MAX_SPORTS or any(s not in SPORTS for s in sports):
            raise ApiError(400, f"Escolha até {MAX_SPORTS} esportes da lista.")
        if not isinstance(region, str):
            raise ApiError(400, "Escolha uma região da lista.")
        region = region.strip()
        if region and (len(region) > 60 or (self.regions and region not in self.regions)):
            raise ApiError(400, "Escolha uma região da lista.")
        return {"esportes": sports, "regiao": region}

    def _save_preferences(self, db, user_id, preferences):
        db.execute(
            """INSERT INTO preferences VALUES(?,?,?)
               ON CONFLICT(user_id) DO UPDATE SET sports=excluded.sports, region=excluded.region""",
            (user_id, json.dumps(preferences["esportes"], ensure_ascii=False), preferences["regiao"]),
        )

    @staticmethod
    def clean_gender(data):
        gender = data.get("genero", "")
        if gender is None:
            gender = ""
        if not isinstance(gender, str) or gender not in GENDERS:
            raise ApiError(400, "Escolha o gênero da lista ou deixe em branco.")
        return gender

    def update_preferences(self, user_id, data):
        preferences = self.clean_preferences(data)
        gender = self.clean_gender(data) if "genero" in data else None
        visible = self.clean_gender_visibility(data) if "genero_visivel" in data else None
        with self.db.transaction() as db:
            self._save_preferences(db, user_id, preferences)
            if gender is not None:
                db.execute("UPDATE users SET gender=? WHERE id=?", (gender, user_id))
                preferences["genero"] = gender
            if visible is not None:
                db.execute("UPDATE users SET gender_visible=? WHERE id=?", (visible, user_id))
                preferences["genero_visivel"] = visible
        return preferences

    @staticmethod
    def clean_gender_visibility(data):
        visible = data.get("genero_visivel", False)
        if not isinstance(visible, bool):
            raise ApiError(400, "Escolha se o gênero aparece no perfil.")
        return visible

    def register(self, data):
        login = str(data.get("login", "")).strip().casefold()
        password = data.get("senha")
        nickname = str(data.get("apelido", "")).strip()
        age = data.get("idade")
        if not re.fullmatch(r"[a-z0-9_.-]{3,50}", login):
            raise ApiError(400, "O usuário deve ter de 3 a 50 letras, números, pontos ou traços.")
        if login == ADMIN_LOGIN:
            raise ApiError(409, "Esse usuário já está cadastrado.")
        if not isinstance(password, str) or not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
            raise ApiError(400, f"Escolha uma senha de {PASSWORD_MIN} a {PASSWORD_MAX} caracteres.")
        if not 2 <= len(nickname) <= 50 or age not in AGES:
            raise ApiError(400, "Informe um apelido e uma faixa etária a partir de 18 anos.")
        # O apelido aparece para todos nos cartões dos encontros.
        termo = termo_improprio(nickname)
        if termo:
            raise ApiError(400, f'O apelido tem um termo impróprio ("{termo}"). Escolha outro.')
        termo = termo_improprio(login)
        if termo:
            raise ApiError(400, f'O usuário tem um termo impróprio ("{termo}"). Escolha outro.')
        preferences = self.clean_preferences(data)
        gender = self.clean_gender(data)
        if not gender:
            raise ApiError(400, "Selecione um gênero ou a opção Prefiro não informar.")
        visible = self.clean_gender_visibility(data)
        email = clean_email(data.get("email"))
        user_id = uuid4().hex
        hashed = password_hash(password)
        try:
            with self.db.transaction() as db:
                db.execute(
                    "INSERT INTO users(id, login, nickname, age, password, gender, gender_visible, email)"
                    " VALUES(?,?,?,?,?,?,?,?)",
                    (user_id, login, nickname, age, hashed, gender, visible, email),
                )
                if preferences["esportes"] or preferences["regiao"]:
                    self._save_preferences(db, user_id, preferences)
        except sqlite3.IntegrityError:
            raise ApiError(409, "Esse usuário já está cadastrado.") from None
        return {"id": user_id, "apelido": nickname, "idade": age, "genero": gender,
                "genero_visivel": visible, "preferencias": preferences, "email": email}

    def ensure_admin(self, password):
        if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
            raise ValueError(f"PONTOATIVO_ADMIN_PASSWORD deve ter de {PASSWORD_MIN} a {PASSWORD_MAX} caracteres.")
        with self.db.transaction() as db:
            db.execute(
                "INSERT INTO users (id, login, nickname, age, password) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(login) DO NOTHING",
                (secrets.token_hex(16), ADMIN_LOGIN, "Administrador", "25-34", password_hash(password)),
            )

    def login(self, login, password, address):
        if not isinstance(login, str) or not isinstance(password, str) or len(password) > 128:
            raise ApiError(401, "Usuário ou senha incorretos.")
        login = login.strip().casefold()
        key = hashlib.sha256((address + "|" + login).encode()).hexdigest()
        now = time.time()
        with self.db.transaction() as db:
            db.execute("DELETE FROM login_attempts WHERE expires < ?", (now,))
            attempt = db.execute("SELECT count FROM login_attempts WHERE key=?", (key,)).fetchone()
            if attempt and attempt["count"] >= 5:
                raise ApiError(429, "Muitas tentativas. Aguarde 15 minutos para tentar novamente.")
            row = db.execute("SELECT * FROM users WHERE login=?", (login,)).fetchone()
            stored = row["password"] if row else self.dummy_password
            valid = hmac.compare_digest(password_hash(password, stored.split(":")[0]), stored)
            if row and valid:
                db.execute("DELETE FROM login_attempts WHERE key=?", (key,))
                token = _open_session(db, row["id"], now)
                preferences = _read_preferences(db, row["id"]) if login != ADMIN_LOGIN else None
                user = public_user(row, preferences)
            else:
                db.execute("""INSERT INTO login_attempts VALUES(?,1,?)
                              ON CONFLICT(key) DO UPDATE SET count=count+1""", (key, now + 900))
                token = None
        if token is None:
            raise ApiError(401, "Usuário ou senha incorretos.")
        return token, user

    def current(self, token):
        if not token:
            return None
        with self.db.transaction() as db:
            row = db.execute("""SELECT users.* FROM users JOIN sessions ON users.id=sessions.user_id
                                WHERE token=? AND expires>?""",
                             (hashlib.sha256(token.encode()).hexdigest(), time.time())).fetchone()
            if row is None:
                return None
            preferences = _read_preferences(db, row["id"]) if row["login"] != ADMIN_LOGIN else None
            return public_user(row, preferences)

    def _check_password(self, db, user_id, password, address, purpose):
        """Confere a senha atual com o mesmo limite de 5 erros em 15 minutos do login."""
        key = hashlib.sha256(f"{address}|{purpose}|{user_id}".encode()).hexdigest()
        now = time.time()
        db.execute("DELETE FROM login_attempts WHERE expires < ?", (now,))
        attempt = db.execute("SELECT count FROM login_attempts WHERE key=?", (key,)).fetchone()
        if attempt and attempt["count"] >= 5:
            raise ApiError(429, "Muitas tentativas. Aguarde 15 minutos para tentar novamente.")
        row = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
        stored = row["password"] if row else self.dummy_password
        ok = (isinstance(password, str) and len(password) <= 128
              and hmac.compare_digest(password_hash(password, stored.split(":")[0]), stored))
        if not (row and ok):
            db.execute("""INSERT INTO login_attempts VALUES(?,1,?)
                          ON CONFLICT(key) DO UPDATE SET count=count+1""", (key, now + 900))
            return None
        db.execute("DELETE FROM login_attempts WHERE key=?", (key,))
        return row

    def change_password(self, user_id, current, new, address):
        """Troca a senha, encerra as outras sessões e devolve uma sessão nova."""
        if not isinstance(new, str) or not PASSWORD_MIN <= len(new) <= PASSWORD_MAX:
            raise ApiError(400, f"Escolha uma senha nova de {PASSWORD_MIN} a {PASSWORD_MAX} caracteres.")
        if new == current:
            raise ApiError(400, "A senha nova deve ser diferente da atual.")
        with self.db.transaction() as db:
            row = self._check_password(db, user_id, current, address, "senha")
            if row is not None:
                db.execute("UPDATE users SET password=? WHERE id=?", (password_hash(new), user_id))
                db.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
                return _open_session(db, user_id, time.time())
        raise ApiError(403, "A senha atual está incorreta.")

    def set_email(self, user_id, email, password, address):
        """Grava (ou apaga, se vier vazio) o e-mail de recuperação; pede a senha atual."""
        email = clean_email(email)
        with self.db.transaction() as db:
            if self._check_password(db, user_id, password, address, "email") is not None:
                db.execute("UPDATE users SET email=? WHERE id=? AND login<>?", (email, user_id, ADMIN_LOGIN))
                return email
        raise ApiError(403, "A senha está incorreta.")

    def request_reset(self, identificacao):
        """Cria um link para cada conta com esse usuário (ou e-mail) que tenha e-mail.

        Devolve [(email, apelido, token)] para enviar; a resposta ao navegador é sempre a
        mesma, para não revelar se a conta existe. Cada pedido novo invalida o anterior."""
        if not isinstance(identificacao, str) or not identificacao.strip() or len(identificacao) > EMAIL_MAX:
            raise ApiError(400, "Informe seu usuário ou e-mail.")
        valor = identificacao.strip().casefold()
        coluna = "email" if "@" in valor else "login"
        now = time.time()
        pedidos = []
        with self.db.transaction() as db:
            db.execute("DELETE FROM password_resets WHERE expires < ?", (now,))
            rows = db.execute(f"SELECT id, nickname, email FROM users WHERE {coluna}=? AND email<>'' AND login<>?",
                              (valor, ADMIN_LOGIN)).fetchall()
            for row in rows:
                token = secrets.token_urlsafe(32)
                db.execute("DELETE FROM password_resets WHERE user_id=?", (row["id"],))
                db.execute("INSERT INTO password_resets VALUES(?,?,?)",
                           (hashlib.sha256(token.encode()).hexdigest(), row["id"], now + RESET_SECONDS))
                pedidos.append((row["email"], row["nickname"], token))
        return pedidos

    def reset_password(self, token, new):
        """Troca a senha pelo link do e-mail, encerra todas as sessões e abre uma nova."""
        if not isinstance(new, str) or not PASSWORD_MIN <= len(new) <= PASSWORD_MAX:
            raise ApiError(400, f"Escolha uma senha nova de {PASSWORD_MIN} a {PASSWORD_MAX} caracteres.")
        if isinstance(token, str) and 0 < len(token) <= 100:
            now = time.time()
            with self.db.transaction() as db:
                found = db.execute("SELECT user_id FROM password_resets WHERE token=? AND expires>?",
                                   (hashlib.sha256(token.encode()).hexdigest(), now)).fetchone()
                if found:
                    user_id = found["user_id"]
                    db.execute("UPDATE users SET password=? WHERE id=?", (password_hash(new), user_id))
                    db.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
                    db.execute("DELETE FROM password_resets WHERE user_id=?", (user_id,))
                    db.execute("DELETE FROM login_attempts WHERE expires < ?", (now,))
                    session = _open_session(db, user_id, now)
                    row = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
                    return session, public_user(row, _read_preferences(db, user_id))
        raise ApiError(400, "Este link de redefinição é inválido ou já expirou. Peça um novo.")

    def delete_account(self, user_id, password, address):
        """Apaga a conta e tudo o que é da pessoa (LGPD, art. 18, VI).

        Encontros que ela organizava são apagados junto; nas amizades, notas e
        bloqueios, as linhas com ela somem, e as médias dos outros se recalculam."""
        with self.db.transaction() as db:
            if self._check_password(db, user_id, password, address, "exclusao") is None:
                ok = False
            else:
                ok = True
                own = [r["id"] for r in db.execute("SELECT id FROM events WHERE organizer=?", (user_id,))]
                for event_id in own:
                    db.execute("DELETE FROM avisos_clima WHERE event_id=?", (event_id,))
                    db.execute("DELETE FROM previsoes_encontros WHERE event_id=?", (event_id,))
                    db.execute("DELETE FROM event_requests WHERE event_id=?", (event_id,))
                    db.execute("DELETE FROM members WHERE event_id=?", (event_id,))
                    db.execute("DELETE FROM events WHERE id=?", (event_id,))
                db.execute("DELETE FROM avisos_clima WHERE user_id=?", (user_id,))
                db.execute("DELETE FROM members WHERE user_id=?", (user_id,))
                db.execute("DELETE FROM event_requests WHERE user_id=?", (user_id,))
                db.execute("DELETE FROM preferences WHERE user_id=?", (user_id,))
                db.execute("DELETE FROM friendships WHERE user_a=? OR user_b=? OR requester=?",
                           (user_id, user_id, user_id))
                db.execute("DELETE FROM notas WHERE rater=? OR rated=?", (user_id, user_id))
                db.execute("DELETE FROM blocks WHERE blocker=? OR blocked=?", (user_id, user_id))
                db.execute("DELETE FROM inscricoes_push WHERE user_id=?", (user_id,))
                db.execute("DELETE FROM password_resets WHERE user_id=?", (user_id,))
                db.execute("DELETE FROM sessions WHERE user_id=?", (user_id,))
                db.execute("DELETE FROM users WHERE id=? AND login<>?", (user_id, ADMIN_LOGIN))
        if not ok:
            raise ApiError(403, "A senha está incorreta.")

    def logout(self, token):
        with self.db.transaction() as db:
            db.execute("DELETE FROM sessions WHERE token=?", (hashlib.sha256(token.encode()).hexdigest(),))
