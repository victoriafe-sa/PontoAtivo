"""Backup diário do banco de contas e encontros, dentro do container.

O entrypoint inicia este script em segundo plano quando PONTOATIVO_BACKUP_DIR
está definido (na Azure: /home/data/backups, que sobrevive a reinícios e a
novas publicações). Usa a cópia nativa do SQLite, consistente mesmo com o
servidor gravando, e mantém só as cópias mais recentes.

    python docker/backup_diario.py --uma-vez   # uma cópia agora e sai
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

INTERVALO_S = 24 * 3600
ESPERA_INICIAL_S = 10 * 60  # deixa o servidor subir antes da primeira cópia


def copiar(banco: Path, pasta: Path, manter: int) -> Path | None:
    if not banco.exists():
        return None
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"encontros-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.sqlite3"
    origem = sqlite3.connect(f"file:{banco}?mode=ro", uri=True, timeout=30)
    try:
        copia = sqlite3.connect(destino)
        try:
            origem.backup(copia)
        finally:
            copia.close()
    finally:
        origem.close()
    antigas = sorted(pasta.glob("encontros-*.sqlite3"))[:-manter]
    for arquivo in antigas:
        arquivo.unlink(missing_ok=True)
    return destino


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uma-vez", action="store_true")
    args = parser.parse_args(argv)
    banco = Path(os.environ.get("PONTOATIVO_ENCONTROS_DB", "/app/estado/encontros.sqlite3"))
    pasta = Path(os.environ.get("PONTOATIVO_BACKUP_DIR", "/app/estado/backups"))
    manter = max(1, int(os.environ.get("PONTOATIVO_BACKUP_MANTER", "7")))
    if not args.uma_vez:
        time.sleep(ESPERA_INICIAL_S)
    while True:
        try:
            destino = copiar(banco, pasta, manter)
            print(f"Backup do banco: {destino or 'banco ainda não existe'}", flush=True)
        except (OSError, sqlite3.Error) as erro:
            print(f"Backup do banco falhou: {type(erro).__name__}: {erro}", file=sys.stderr, flush=True)
            if args.uma_vez:
                return 1
        if args.uma_vez:
            return 0
        time.sleep(INTERVALO_S)


if __name__ == "__main__":
    raise SystemExit(main())
