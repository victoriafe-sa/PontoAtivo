"""Fila privada de relatos, com decisões e avisos de cancelamento."""
from datetime import datetime, timedelta, timezone
import time
from uuid import uuid4

from .persistencia import ApiError

MOTIVOS = {"conduta", "local", "spam", "outro"}
PRAZO_RELATO = timedelta(days=30)
RETENCAO = 90 * 86400


def expurgar(database, agora=None):
    corte = (int(time.time()) if agora is None else agora) - RETENCAO
    with database.transaction() as db:
        removidos = db.execute("DELETE FROM event_reports WHERE created_at <= ?", (corte,)).rowcount
        db.execute("""DELETE FROM event_report_reviews WHERE decision='arquivar'
                      AND NOT EXISTS (SELECT 1 FROM event_reports WHERE event_id=event_report_reviews.event_id)""")
    return removidos


def _no_prazo(event):
    return datetime.now(timezone.utc) <= datetime.fromisoformat(event["start"]) + PRAZO_RELATO


def _vinculado(db, event_id, user_id):
    return db.execute("""SELECT 1 FROM members WHERE event_id=? AND user_id=?
                        UNION ALL SELECT 1 FROM former_members WHERE event_id=? AND user_id=?""",
                      (event_id, user_id, event_id, user_id)).fetchone() is not None


def estado_relato(db, event, user_id):
    if not user_id or not _vinculado(db, event["id"], user_id):
        return False, False
    rel = db.execute("SELECT 1 FROM event_reports WHERE event_id=? AND reporter_id=? AND created_at>?",
                     (event["id"], user_id, int(time.time()) - RETENCAO)).fetchone()
    review = db.execute("SELECT 1 FROM event_report_reviews WHERE event_id=?", (event["id"],)).fetchone()
    return _no_prazo(event) and not rel and not review, bool(rel)


def _verificar_acesso(db, event_id, reporter):
    event = db.execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
    if not event or not _vinculado(db, event_id, reporter):
        raise ApiError(404, "Encontro indisponível para relato.")
    if not _no_prazo(event):
        raise ApiError(409, "O prazo para denunciar este encontro terminou.")
    return event


def pessoas(database, event_id, reporter):
    with database.transaction() as db:
        _verificar_acesso(db, event_id, reporter)
        rows = db.execute("""SELECT users.id, users.nickname AS apelido FROM users
            JOIN (SELECT user_id FROM members WHERE event_id=?
                  UNION SELECT user_id FROM former_members WHERE event_id=?) AS participantes
            ON users.id=participantes.user_id WHERE users.id<>? ORDER BY users.nickname, users.id""",
                          (event_id, event_id, reporter))
        return {"pessoas": [dict(row) for row in rows]}


def receber(database, event_id, reporter, data):
    if set(data) - {"motivo", "detalhes", "pessoa_id"}:
        raise ApiError(400, "Há campos desconhecidos no relato.")
    motivo, detalhes, alvo = data.get("motivo"), data.get("detalhes", ""), data.get("pessoa_id")
    if not isinstance(motivo, str) or motivo not in MOTIVOS:
        raise ApiError(400, "Escolha um motivo para o relato.")
    if not isinstance(detalhes, str) or "\x00" in detalhes or len(detalhes.strip()) > 500:
        raise ApiError(400, "Os detalhes devem ter até 500 caracteres.")
    if alvo is not None and (not isinstance(alvo, str) or len(alvo) != 32 or alvo == reporter):
        raise ApiError(400, "Escolha uma pessoa vinculada ao encontro.")
    expurgar(database)
    with database.transaction() as db:
        _verificar_acesso(db, event_id, reporter)
        if db.execute("SELECT 1 FROM event_reports WHERE event_id=? AND reporter_id=?",
                      (event_id, reporter)).fetchone():
            raise ApiError(409, "Você já enviou um relato para este encontro.")
        if db.execute("SELECT 1 FROM event_report_reviews WHERE event_id=?", (event_id,)).fetchone():
            raise ApiError(409, "Este caso já foi analisado.")
        if alvo and not _vinculado(db, event_id, alvo):
            raise ApiError(400, "Escolha uma pessoa vinculada ao encontro.")
        db.execute("INSERT INTO event_reports VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (uuid4().hex, event_id, reporter, alvo, motivo, detalhes.strip(), int(time.time())))
    return {"recebida": True}


def fila(database, pagina, decididos=False):
    expurgar(database)
    with database.transaction() as db:
        if decididos:
            rows = db.execute("""SELECT e.id, e.sport, e.start, e.place_id, e.cancelled,
                u.nickname AS organizador, v.decision AS decisao, count(r.id) AS total
                FROM event_report_reviews v JOIN events e ON e.id=v.event_id
                JOIN users u ON u.id=e.organizer LEFT JOIN event_reports r ON r.event_id=e.id
                GROUP BY e.id ORDER BY v.reviewed_at DESC, e.id LIMIT 21 OFFSET ?""",
                              ((pagina - 1) * 20,)).fetchall()
            return {"encontros": [dict(row) for row in rows[:20]], "tem_mais": len(rows) > 20}
        rows = db.execute("""SELECT e.id, e.sport, e.start, e.place_id, e.cancelled,
            u.nickname AS organizador, count(r.id) AS total, count(r.id)>=3 AS prioridade
            FROM event_reports r JOIN events e ON e.id=r.event_id JOIN users u ON u.id=e.organizer
            LEFT JOIN event_report_reviews v ON v.event_id=e.id WHERE v.event_id IS NULL
            GROUP BY e.id ORDER BY prioridade DESC, min(r.created_at), e.id LIMIT 21 OFFSET ?""",
                          ((pagina - 1) * 20,)).fetchall()
        return {"encontros": [dict(row) for row in rows[:20]], "tem_mais": len(rows) > 20}


def detalhe(database, event_id):
    expurgar(database)
    with database.transaction() as db:
        rows = db.execute("""SELECT r.id, r.reporter_id, r.target_id, u.nickname AS pessoa,
            r.reason, r.details, r.created_at FROM event_reports r LEFT JOIN users u ON u.id=r.target_id
            WHERE event_id=? ORDER BY created_at, r.id""", (event_id,)).fetchall()
        review = db.execute("""SELECT r.*, u.nickname AS revisor FROM event_report_reviews r
                            JOIN users u ON u.id=r.reviewer_id WHERE r.event_id=?""", (event_id,)).fetchone()
        if not rows and not review:
            raise ApiError(404, "Relato indisponível.")
        event = db.execute("SELECT id, sport, start, place_id, cancelled FROM events WHERE id=?",
                           (event_id,)).fetchone()
        return {"encontro": dict(event), "relatos": [dict(row) for row in rows],
                "resolucao": dict(review) if review else None}


def marcar_cancelado(db, event_id):
    db.execute("UPDATE events SET cancelled=1 WHERE id=?", (event_id,))


def resolver(database, event_id, reviewer, data):
    decisao, motivo = data.get("decisao"), data.get("motivo")
    if (set(data) != {"decisao", "motivo"} or decisao not in ("arquivar", "cancelar")
            or not isinstance(motivo, str) or "\x00" in motivo or not 0 < len(motivo.strip()) <= 500):
        raise ApiError(400, "Informe a decisão e um motivo de até 500 caracteres.")
    motivo = motivo.strip()
    expurgar(database)
    with database.transaction() as db:
        review = db.execute("SELECT * FROM event_report_reviews WHERE event_id=?", (event_id,)).fetchone()
        if review:
            if (review["decision"], review["reason"]) == (decisao, motivo):
                return {"resolvida": True}
            raise ApiError(409, "Este caso já tem uma decisão registrada.")
        if not db.execute("SELECT 1 FROM event_reports WHERE event_id=?", (event_id,)).fetchone():
            raise ApiError(404, "Relato indisponível.")
        if decisao == "cancelar":
            event = db.execute("SELECT start, cancelled FROM events WHERE id=?", (event_id,)).fetchone()
            if event["cancelled"] or datetime.fromisoformat(event["start"]) <= datetime.now(timezone.utc):
                raise ApiError(409, "Somente encontros futuros ainda ativos podem ser cancelados.")
            marcar_cancelado(db, event_id)
        db.execute("INSERT INTO event_report_reviews VALUES (?, ?, ?, ?, ?)",
                   (event_id, decisao, reviewer, motivo, int(time.time())))
    return {"resolvida": True}


def avisos(database, user_id):
    limite = int(time.time()) - 30 * 86400
    with database.transaction() as db:
        rows = db.execute("""SELECT e.id, e.sport, e.start FROM event_report_reviews r
            JOIN events e ON e.id=r.event_id JOIN members m ON m.event_id=e.id
            WHERE r.decision='cancelar' AND m.user_id=? AND r.reviewed_at>=?
            ORDER BY r.reviewed_at DESC, e.id""", (user_id, limite))
        return {"cancelamentos": [dict(row) for row in rows]}
