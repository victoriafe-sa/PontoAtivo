from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import time

import pytest

from pontoativo_rag import denuncias
from pontoativo_rag.contas import Accounts
from pontoativo_rag.encontros import Meetings
from pontoativo_rag.persistencia import ApiError, Database


@pytest.fixture
def mundo(tmp_path):
    db = Database(tmp_path / "teste.sqlite3")
    accounts = Accounts(db)
    users = [accounts.register({"login": f"teste-{i}", "apelido": f"Pessoa {i}",
                               "idade": "25-34", "senha": "testes-123", "genero": "nao_informar"})["id"]
             for i in range(5)]
    meetings = Meetings(db, [{"id": "campo", "nome": "Campo", "ownership": "public"}])
    event = meetings.criar_encontro(users[0], {
        "local_id": "campo", "confirma_local_publico": True, "esporte": "Futebol",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
        "nivel": "todos", "idade": "todos", "formato": "grupo", "capacidade": 8,
    })
    return db, accounts, meetings, users, event["id"]


def test_relato_de_ex_participante_com_alvo_e_prioridade_sem_cancelar(mundo):
    db, _, meetings, (organizer, former, joined, extra, outsider), event_id = mundo
    for person in (former, joined, extra):
        meetings.entrar(event_id, person)
    meetings.sair(event_id, former)
    assert meetings.listar_encontros({"meus": True}, former)[0]["posso_denunciar"]
    assert outsider not in {row["id"] for row in denuncias.pessoas(db, event_id, former)["pessoas"]}
    with pytest.raises(ApiError, match="vinculada"):
        denuncias.receber(db, event_id, former, {"motivo": "conduta", "pessoa_id": outsider})
    with pytest.raises(ApiError) as error:
        denuncias.receber(db, event_id, outsider, {"motivo": "local"})
    assert error.value.status == 404

    for person, target in ((former, joined), (joined, former), (extra, organizer)):
        denuncias.receber(db, event_id, person, {"motivo": "conduta", "pessoa_id": target})
    case = denuncias.fila(db, 1)["encontros"][0]
    assert (case["total"], case["prioridade"], case["cancelled"]) == (3, 1, 0)
    assert meetings.listar_encontros({}, organizer)[0]["estado"] == "aberto"


def test_duplicata_concorrente_e_prazo(mundo):
    db, _, meetings, (organizer, former, *_), event_id = mundo
    meetings.entrar(event_id, former)

    def report():
        try:
            denuncias.receber(db, event_id, organizer, {"motivo": "local"})
        except ApiError as error:
            return error.status
        return 201

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: report(), range(2))) == [201, 409]
    expired_start = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat()
    with db.transaction() as conn:
        conn.execute("UPDATE events SET start=? WHERE id=?", (expired_start, event_id))
    with pytest.raises(ApiError, match="prazo"):
        denuncias.receber(db, event_id, former, {"motivo": "outro"})


def test_expurgo_e_exclusao_de_conta(mundo):
    db, accounts, meetings, (organizer, target, joined, extra, _), event_id = mundo
    for person in (target, joined, extra):
        meetings.entrar(event_id, person)
        denuncias.receber(db, event_id, person, {"motivo": "conduta", "pessoa_id": organizer})
    now = int(time.time())
    with db.transaction() as conn:
        conn.execute("UPDATE event_reports SET created_at=? WHERE reporter_id=?", (now - denuncias.RETENCAO, target))
    assert denuncias.expurgar(db, now) == 1
    accounts.delete_account(joined, "testes-123", "127.0.0.1")
    reports = denuncias.detalhe(db, event_id)["relatos"]
    assert [report["reporter_id"] for report in reports] == [extra]
    accounts.delete_account(organizer, "testes-123", "127.0.0.1")
    assert not denuncias.fila(db, 1)["encontros"]


@pytest.mark.parametrize("valor", [None, False, 1, "true"])
def test_publicacao_exige_confirmacao_booleana(mundo, valor):
    _, _, meetings, (organizer, *_), _ = mundo
    with pytest.raises(ApiError, match="Confirme"):
        meetings.criar_encontro(organizer, {
            "local_id": "campo", "confirma_local_publico": valor, "esporte": "Futebol",
            "inicio": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            "nivel": "todos", "idade": "todos", "formato": "dupla",
        })


@pytest.mark.parametrize("ownership", ["private", "social", "unknown"])
def test_catalogo_atual_restringe_so_novos_encontros(mundo, ownership):
    db, _, _, (organizer, *_), event_id = mundo
    with db.transaction() as conn:
        conn.execute("UPDATE events SET local_publico_confirmado=0 WHERE id=?", (event_id,))
    meetings = Meetings(Database(db.path), [{"id": "campo", "nome": "Campo", "ownership": ownership}])
    with pytest.raises(ApiError, match="classificados como públicos"):
        meetings.criar_encontro(organizer, {
            "local_id": "campo", "confirma_local_publico": True, "esporte": "Futebol",
            "inicio": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            "nivel": "todos", "idade": "todos", "formato": "dupla",
        })
    legacy = meetings.listar_encontros({}, organizer)[0]
    assert legacy["id"] == event_id and not legacy["local_publico_confirmado"]


def test_expurgo_limites_e_revisoes_sem_relato(mundo):
    db, accounts, meetings, users, event_id = mundo
    admin = accounts.ensure_admin("senha-admin-123")
    with db.transaction() as conn:
        admin_id = conn.execute("SELECT id FROM users WHERE login='admin'").fetchone()["id"]
    agora = int(time.time())
    meetings.entrar(event_id, users[1])
    denuncias.receber(db, event_id, users[1], {"motivo": "outro", "detalhes": "Texto de teste"})
    denuncias.resolver(db, event_id, admin_id, {"decisao": "cancelar", "motivo": "Decisão administrativa"})
    with db.transaction() as conn:
        cols = [row["name"] for row in conn.execute("PRAGMA table_info(event_report_reviews)")]
        assert cols == ["event_id", "decision", "reviewer_id", "reason", "reviewed_at"]
        conn.execute("UPDATE event_reports SET created_at=? WHERE event_id=?", (agora - 89 * 86400, event_id))
    assert denuncias.expurgar(db, agora) == 0
    with db.transaction() as conn:
        assert conn.execute("SELECT count(*) FROM event_reports WHERE event_id=?", (event_id,)).fetchone()[0] == 1
        conn.execute("UPDATE event_reports SET created_at=? WHERE event_id=?", (agora - 90 * 86400, event_id))
    assert denuncias.expurgar(db, agora) == 1
    with db.transaction() as conn:
        record = dict(conn.execute("SELECT * FROM event_report_reviews WHERE event_id=?", (event_id,)).fetchone())
        assert record["reviewer_id"] == admin_id
        assert record["reason"] == "Decisão administrativa"
        assert record["decision"] == "cancelar"
        assert users[1] not in record.values()
        assert "Texto de teste" not in record.values()

    archived = meetings.criar_encontro(users[0], {
        "local_id": "campo", "confirma_local_publico": True, "esporte": "Vôlei",
        "inicio": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        "nivel": "todos", "idade": "todos", "formato": "dupla",
    })["id"]
    denuncias.receber(db, archived, users[0], {"motivo": "outro"})
    denuncias.resolver(db, archived, admin_id, {"decisao": "arquivar", "motivo": "Encerrado"})
    with db.transaction() as conn:
        conn.execute("UPDATE event_reports SET created_at=? WHERE event_id=?", (agora - 90 * 86400, archived))
    assert denuncias.expurgar(db, agora) == 1
    with db.transaction() as conn:
        assert conn.execute("SELECT 1 FROM event_report_reviews WHERE event_id=?", (archived,)).fetchone() is None
        assert conn.execute("SELECT 1 FROM event_report_reviews WHERE event_id=?", (event_id,)).fetchone()


def test_inicializacao_repetida_preserva_banco_com_esquema_anterior(tmp_path):
    import sqlite3
    import subprocess

    original = subprocess.run(["git", "show", "HEAD:src/pontoativo_rag/persistencia.py"],
                              check=True, capture_output=True, text=True).stdout
    namespace = {}
    exec(compile(original, "persistencia_anterior.py", "exec"), namespace)
    path = tmp_path / "anterior.sqlite3"
    namespace["Database"](path)
    with sqlite3.connect(path) as conn:
        conn.execute("INSERT INTO users VALUES (?, ?, ?, ?, ?, ?, ?)",
                     ("antigo", "antigo", "Antigo", "25-34", "hash", "", 0))
    Database(path)
    Database(path)
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT nickname FROM users WHERE id='antigo'").fetchone() == ("Antigo",)
        assert conn.execute("SELECT count(*) FROM event_reports").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM event_report_reviews").fetchone() == (0,)


def test_fila_prioridade_paginacao_e_arquivamento(mundo):
    db, accounts, meetings, users, _ = mundo
    accounts.ensure_admin("senha-admin-123")
    with db.transaction() as conn:
        admin = conn.execute("SELECT id FROM users WHERE login='admin'").fetchone()["id"]
    events = []
    for i in range(22):
        event = meetings.criar_encontro(users[0], {
            "local_id": "campo", "confirma_local_publico": True, "esporte": "Esporte",
            "inicio": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
            "nivel": "todos", "idade": "todos", "formato": "grupo", "capacidade": 6,
        })["id"]
        denuncias.receber(db, event, users[0], {"motivo": "outro"})
        events.append(event)
    for person in users[1:3]:
        meetings.entrar(events[-1], person)
        denuncias.receber(db, events[-1], person, {"motivo": "outro"})
    with db.transaction() as conn:
        conn.execute("UPDATE event_reports SET created_at=?",
                     (int(time.time()) - 100,))
    page1 = denuncias.fila(db, 1)
    page2 = denuncias.fila(db, 2)
    ids = [x["id"] for x in page1["encontros"] + page2["encontros"]]
    assert page1["tem_mais"] and not page2["tem_mais"]
    assert ids[0] == events[-1] and ids[1:] == sorted(events[:-1])
    assert len(ids) == len(set(ids)) == 22
    assert denuncias.resolver(db, events[0], admin, {"decisao": "arquivar", "motivo": "Analisado"}) == {"resolvida": True}
    with db.transaction() as conn:
        assert conn.execute("SELECT cancelled FROM events WHERE id=?", (events[0],)).fetchone()[0] == 0
    assert events[0] not in [row["id"] for row in denuncias.fila(db, 1)["encontros"]]


def test_script_expurgo_dry_run_banco_existente_e_esquema(mundo, tmp_path):
    import sqlite3
    import subprocess
    import sys
    from pathlib import Path

    db, accounts, meetings, users, event_id = mundo
    accounts.ensure_admin("senha-admin-123")
    with db.transaction() as conn:
        admin = conn.execute("SELECT id FROM users WHERE login='admin'").fetchone()["id"]
    meetings.entrar(event_id, users[1])
    meetings.entrar(event_id, users[2])
    denuncias.receber(db, event_id, users[1], {"motivo": "local"})
    denuncias.receber(db, event_id, users[2], {"motivo": "outro"})
    denuncias.resolver(db, event_id, admin, {"decisao": "cancelar", "motivo": "Analisado"})
    with db.transaction() as conn:
        conn.execute("UPDATE event_reports SET created_at=? WHERE reporter_id=?",
                     (int(time.time()) - 91 * 86400, users[1]))
        conn.execute("UPDATE event_reports SET created_at=? WHERE reporter_id=?",
                     (int(time.time()) - 89 * 86400, users[2]))
    script = Path(__file__).resolve().parents[2] / "scripts" / "expurgar_denuncias.py"

    def snapshot():
        with sqlite3.connect(db.path) as conn:
            return (conn.execute("SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name").fetchall(),
                    conn.execute("SELECT * FROM event_reports ORDER BY id").fetchall(),
                    conn.execute("SELECT * FROM event_report_reviews").fetchall())

    before = snapshot()
    missing = tmp_path / "inexistente.sqlite3"
    result = subprocess.run([sys.executable, str(script), "--db", str(missing)], capture_output=True, text=True)
    assert result.returncode != 0 and not missing.exists()
    blank = tmp_path / "vazio.sqlite3"
    sqlite3.connect(blank).close()
    result = subprocess.run([sys.executable, str(script), "--db", str(blank)], capture_output=True, text=True)
    assert result.returncode != 0 and "tabelas de denúncias ausentes" in result.stderr
    with sqlite3.connect(blank) as conn:
        assert conn.execute("SELECT * FROM sqlite_master").fetchall() == []
    dry = subprocess.run([sys.executable, str(script), "--db", str(db.path), "--dry-run"],
                         capture_output=True, text=True)
    assert dry.returncode == 0 and dry.stdout.strip() == "Relatos que seriam expurgados: 1"
    assert snapshot() == before
    result = subprocess.run([sys.executable, str(script), "--db", str(db.path)], capture_output=True, text=True)
    assert result.returncode == 0 and result.stdout.strip() == "Relatos expurgados: 1"
    schema, reports, reviews = snapshot()
    assert schema == before[0]
    assert len(reports) == 1 and reports[0][2] == users[2]
    assert reviews == before[2]
