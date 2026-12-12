"""Persistência transacional do piloto de encontros."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Database:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY, login TEXT UNIQUE NOT NULL,
                    nickname TEXT NOT NULL, age TEXT NOT NULL, password TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS map_contributions (
                    id INTEGER PRIMARY KEY,
                    submitted_at TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    image TEXT
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
                    expires REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS login_attempts (
                    key TEXT PRIMARY KEY, count INTEGER NOT NULL, expires REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events (
                    id TEXT PRIMARY KEY, organizer TEXT NOT NULL REFERENCES users(id),
                    place_id TEXT NOT NULL, sport TEXT NOT NULL, start TEXT NOT NULL,
                    level TEXT NOT NULL, age TEXT NOT NULL, format TEXT NOT NULL,
                    capacity INTEGER NOT NULL CHECK(capacity BETWEEN 2 AND 20),
                    cancelled INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS members (
                    event_id TEXT NOT NULL REFERENCES events(id),
                    user_id TEXT NOT NULL REFERENCES users(id),
                    PRIMARY KEY(event_id, user_id)
                );
                CREATE TABLE IF NOT EXISTS inscricoes_push (
                    endpoint TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    inscricao TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS push_usuario ON inscricoes_push(user_id);
                CREATE TABLE IF NOT EXISTS previsoes_encontros (
                    event_id TEXT PRIMARY KEY REFERENCES events(id) ON DELETE CASCADE,
                    assinatura TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS avisos_clima (
                    event_id TEXT NOT NULL, user_id TEXT NOT NULL, atualizado_em TEXT NOT NULL,
                    PRIMARY KEY(event_id, user_id),
                    FOREIGN KEY(event_id, user_id) REFERENCES members(event_id, user_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS event_requests (
                    user_id TEXT NOT NULL REFERENCES users(id),
                    request_id TEXT NOT NULL,
                    event_id TEXT NOT NULL REFERENCES events(id),
                    payload TEXT NOT NULL,
                    PRIMARY KEY(user_id, request_id)
                );
                CREATE TABLE IF NOT EXISTS preferences (
                    user_id TEXT PRIMARY KEY REFERENCES users(id),
                    sports TEXT NOT NULL DEFAULT '[]', region TEXT NOT NULL DEFAULT ''
                );
                -- Amizade entre duas pessoas: user_a < user_b, uma linha por par.
                CREATE TABLE IF NOT EXISTS friendships (
                    user_a TEXT NOT NULL REFERENCES users(id),
                    user_b TEXT NOT NULL REFERENCES users(id),
                    requester TEXT NOT NULL REFERENCES users(id),
                    status TEXT NOT NULL CHECK(status IN ('pendente', 'aceito')),
                    created TEXT NOT NULL,
                    PRIMARY KEY(user_a, user_b), CHECK(user_a < user_b)
                );
                -- Nota anônima de 1 a 5 estrelas: só a média e o total chegam aos outros.
                CREATE TABLE IF NOT EXISTS notas (
                    rater TEXT NOT NULL REFERENCES users(id),
                    rated TEXT NOT NULL REFERENCES users(id),
                    value INTEGER NOT NULL CHECK(value BETWEEN 1 AND 5),
                    updated TEXT NOT NULL,
                    PRIMARY KEY(rater, rated)
                );
                CREATE TABLE IF NOT EXISTS blocks (
                    blocker TEXT NOT NULL REFERENCES users(id),
                    blocked TEXT NOT NULL REFERENCES users(id),
                    created TEXT NOT NULL,
                    PRIMARY KEY(blocker, blocked)
                );
                CREATE TABLE IF NOT EXISTS former_members (
                    event_id TEXT NOT NULL REFERENCES events(id) ON DELETE CASCADE,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    PRIMARY KEY(event_id, user_id)
                );
                CREATE INDEX IF NOT EXISTS former_members_user ON former_members(user_id);
                CREATE TABLE IF NOT EXISTS event_reports (
                    id TEXT PRIMARY KEY,
                    event_id TEXT NOT NULL REFERENCES events(id) ON DELETE CASCADE,
                    reporter_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    target_id TEXT REFERENCES users(id) ON DELETE SET NULL,
                    reason TEXT NOT NULL CHECK(reason IN ('conduta', 'local', 'spam', 'outro')),
                    details TEXT NOT NULL DEFAULT '',
                    created_at INTEGER NOT NULL,
                    UNIQUE(event_id, reporter_id)
                );
                CREATE INDEX IF NOT EXISTS event_reports_created ON event_reports(created_at);
                CREATE TABLE IF NOT EXISTS event_report_reviews (
                    event_id TEXT PRIMARY KEY REFERENCES events(id) ON DELETE CASCADE,
                    decision TEXT NOT NULL CHECK(decision IN ('arquivar', 'cancelar')),
                    reviewer_id TEXT NOT NULL REFERENCES users(id),
                    reason TEXT NOT NULL,
                    reviewed_at INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS notas_rated ON notas(rated);
                CREATE INDEX IF NOT EXISTS events_start ON events(start);
                CREATE INDEX IF NOT EXISTS members_user ON members(user_id);
            """)
            # Colunas criadas depois da primeira versão: bancos antigos ganham a
            # coluna com o valor padrão (contas sem gênero, encontros mistos).
            def ensure_column(table, column, ddl):
                names = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
                if column not in names:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")
            ensure_column("users", "gender", "gender TEXT NOT NULL DEFAULT ''")
            ensure_column("users", "gender_visible", "gender_visible INTEGER NOT NULL DEFAULT 0")
            ensure_column("events", "local_publico_confirmado",
                          "local_publico_confirmado INTEGER NOT NULL DEFAULT 0 CHECK(local_publico_confirmado IN (0, 1))")
            ensure_column("events", "audience", "audience TEXT NOT NULL DEFAULT 'misto'")
            # E-mail só para recuperar a senha (nunca aparece para os outros).
            ensure_column("users", "email", "email TEXT NOT NULL DEFAULT ''")
            db.execute("""CREATE TABLE IF NOT EXISTS password_resets (
                token TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), expires REAL NOT NULL
            )""")

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=20)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()
