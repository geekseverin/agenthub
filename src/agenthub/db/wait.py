"""Attend que PostgreSQL soit pret. Lancable en module : python -m agenthub.db.wait"""

from __future__ import annotations

import sys
import time

import psycopg

from agenthub.config import get_settings


def wait_for_db(conn_str: str, timeout_s: float = 60.0) -> bool:
    """Tente de se connecter jusqu'au timeout. Retourne True si pret."""
    deadline = time.monotonic() + timeout_s
    last_error = ""
    while time.monotonic() < deadline:
        try:
            with psycopg.connect(conn_str, connect_timeout=3) as conn:
                conn.execute("SELECT 1")
            return True
        except Exception as exc:
            last_error = str(exc)
            time.sleep(1.5)
    print(f"base indisponible apres {timeout_s}s : {last_error}", file=sys.stderr)
    return False


def main() -> int:
    ok = wait_for_db(get_settings().database_url)
    if ok:
        print("PostgreSQL est pret.")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
