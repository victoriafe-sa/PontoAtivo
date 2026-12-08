"""Remove relatos vencidos de um banco PontoAtivo existente."""
import argparse
from contextlib import contextmanager
from pathlib import Path
import sqlite3

from pontoativo_rag.denuncias import expurgar


class BancoExistente:
    def __init__(self, path, dry_run):
        self.path = path
        self.dry_run = dry_run

    @contextmanager
    def transaction(self):
        uri = self.path.resolve().as_uri() + "?mode=rw"
        with sqlite3.connect(uri, uri=True, isolation_level=None) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            try:
                tables = {row[0] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' "
                    "AND name IN ('event_reports', 'event_report_reviews')"
                )}
                if tables != {"event_reports", "event_report_reviews"}:
                    raise sqlite3.DatabaseError("tabelas de denúncias ausentes")
                yield db
                if self.dry_run:
                    db.rollback()
                else:
                    db.commit()
            except BaseException:
                db.rollback()
                raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True, help="Banco SQLite já existente")
    parser.add_argument("--dry-run", action="store_true", help="Conta sem apagar")
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("O arquivo SQLite precisa existir.")
    try:
        total = expurgar(BancoExistente(args.db, args.dry_run))
    except sqlite3.Error as error:
        parser.exit(1, f"Erro ao consultar o banco de denúncias: {error}\n")
    print(f"Relatos {'que seriam expurgados' if args.dry_run else 'expurgados'}: {total}")


if __name__ == "__main__":
    main()
