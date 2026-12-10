"""Recebimento de contribuições do site e do mapa."""

import base64
import json
from datetime import datetime, timezone

import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from threading import Lock
from time import monotonic

from .agentes.imagem import ImagemInvalida, preparar_imagem
from .persistencia import ApiError

DESTINO = "pontoativo.org@gmail.com"
PERFIS = {
    "Praticante", "Pessoa com deficiência", "Pessoa idosa / usuária de PEC",
    "Gestor(a) de espaço ou administração regional", "Morador(a) / visitante",
    "Outro / prefiro não informar",
}
_lock = Lock()
_tentativas: dict[str, list[float]] = {}


def enviar_contribuicao(dados: dict, ip: str, db=None) -> None:
    campos = {}
    for nome, limite in (("perfil", 100), ("email", 254), ("local", 200), ("message", 3000)):
        valor = dados.get(nome)
        if not isinstance(valor, str) or not 0 < len(valor.strip()) <= limite or "\x00" in valor:
            raise ApiError(400, "Preencha perfil, e-mail, local e mensagem dentro dos limites indicados.")
        campos[nome] = valor.strip()
    if campos["perfil"] not in PERFIS:
        raise ApiError(400, "Selecione um perfil válido.")
    if not re.fullmatch(r"[^\s@<>\r\n]+@[^\s@<>\r\n]+\.[^\s@<>\r\n]+", campos["email"]):
        raise ApiError(400, "Informe um e-mail válido.")
    senha = os.environ.get("PONTOATIVO_GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
    if not senha:
        if db is None:
            raise ApiError(503, "O recebimento de contribuições ainda está sendo configurado. Seu texto foi mantido.")
        limitar_envios(ip)
        with db.transaction() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS site_contributions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    perfil TEXT NOT NULL,
                    email TEXT NOT NULL,
                    local TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )"""
            )
            conn.execute(
                "INSERT INTO site_contributions (perfil, email, local, message, created_at) VALUES (?, ?, ?, ?, ?)",
                (campos["perfil"], campos["email"], campos["local"], campos["message"],
                 datetime.now(timezone.utc).isoformat()),
            )
        return
    limitar_envios(ip)
    mensagem = EmailMessage()
    mensagem["From"] = DESTINO
    mensagem["To"] = DESTINO
    mensagem["Reply-To"] = campos["email"]
    mensagem["Subject"] = "PontoAtivo — contribuição sobre um espaço esportivo"
    mensagem.set_content(
        f"Perfil: {campos['perfil']}\nE-mail: {campos['email']}\n"
        f"Local: {campos['local']}\n\nMensagem:\n{campos['message']}\n"
    )
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10,
                              context=ssl.create_default_context()) as smtp:
            smtp.login(DESTINO, senha)
            recusados = smtp.send_message(mensagem, from_addr=DESTINO, to_addrs=[DESTINO])
            if recusados:
                raise smtplib.SMTPRecipientsRefused(recusados)
    except (OSError, smtplib.SMTPException):
        raise ApiError(503, "Não foi possível confirmar o envio agora. Seu texto foi mantido; tente novamente em instantes.") from None


def limitar_envios(ip):
    agora = monotonic()
    with _lock:
        for chave in list(_tentativas):
            _tentativas[chave] = [t for t in _tentativas[chave] if agora - t < 600]
            if not _tentativas[chave]:
                del _tentativas[chave]
        if len(_tentativas.get(ip, [])) >= 3 or sum(map(len, _tentativas.values())) >= 100:
            raise ApiError(429, "Aguarde alguns minutos antes de enviar outra contribuição. Seu texto foi mantido.")
        _tentativas.setdefault(ip, []).append(agora)

RESPOSTAS_MAPA = (
    "step_free_route", "entry_barrier_free", "circulation",
    "accessible_toilet", "accessible_parking", "tactile_paving",
)


def salvar_contribuicao_mapa(db, data, ip):
    place_id = data.get("place_id")
    place_name = data.get("place_name")
    kind = data.get("kind")
    notes = data.get("notes", "")
    answers = data.get("answers")
    if (not isinstance(place_id, str) or not 0 < len(place_id.strip()) <= 200
            or not isinstance(place_name, str) or not 0 < len(place_name.strip()) <= 300
            or kind not in ("accessibility", "change") or data.get("consent") is not True
            or not isinstance(notes, str) or len(notes) > 3000
            or not isinstance(answers, dict) or set(answers) != set(RESPOSTAS_MAPA)
            or any(value not in ("ok", "no", "unknown") for value in answers.values())):
        raise ApiError(400, "Confira os dados do local, as respostas e o consentimento.")
    limitar_envios("mapa:" + ip)
    image = data.get("image")
    if image is not None:
        try:
            image = preparar_imagem(base64.b64decode(image, validate=True))
        except ImagemInvalida as error:
            raise ApiError(400, str(error)) from None
        except (ValueError, TypeError):
            raise ApiError(400, "Envie uma foto válida em JPEG, PNG ou WebP.") from None
    payload = {"place_id": place_id.strip(), "place_name": place_name.strip(),
               "kind": kind, "notes": notes.strip(), "answers": answers, "consent": True}
    with db.transaction() as connection:
        connection.execute(
            "INSERT INTO map_contributions (submitted_at, payload, image) VALUES (?, ?, ?)",
            (datetime.now(timezone.utc).isoformat(), json.dumps(payload, ensure_ascii=False), image),
        )


def listar_contribuicoes_mapa(db, params):
    try:
        image_id = int(params.get("foto", ["0"])[0])
        before = int(params.get("antes", [str(2**63 - 1)])[0])
        if not 0 <= image_id < 2**63 or not 0 < before < 2**63:
            raise ValueError
    except ValueError:
        raise ApiError(400, "Consulta inválida.") from None
    with db.transaction() as connection:
        if image_id:
            row = connection.execute("SELECT image FROM map_contributions WHERE id=?", (image_id,)).fetchone()
            if row is None or row["image"] is None:
                raise ApiError(404, "Foto indisponível.")
            return {"image": row["image"]}
        rows = connection.execute(
            "SELECT id, submitted_at, payload, image IS NOT NULL AS has_image "
            "FROM map_contributions WHERE id < ? ORDER BY id DESC LIMIT 21", (before,),
        ).fetchall()
    items = [dict(json.loads(row["payload"]), id=row["id"], submitted_at=row["submitted_at"],
                  has_image=bool(row["has_image"])) for row in rows[:20]]
    return {"contribuicoes": items, "proxima": items[-1]["id"] if len(rows) > 20 else None}
