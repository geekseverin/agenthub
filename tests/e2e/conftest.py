"""Fixtures e2e : serveur local avec backend memoire et modele factice."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator

import httpx
import pytest

pytestmark = pytest.mark.e2e


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="session")
def base_url() -> Iterator[str]:
    port = _free_port()
    env = {
        **os.environ,
        "AGENTHUB_BACKEND": "memory",
        "AGENTHUB_LLM_MODE": "fake",
        "GEMINI_API_KEY": "",
        "AGENTHUB_LOG_LEVEL": "warning",
        "MLFLOW_DISABLE_AGENT_HINT": "1",
    }
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "agenthub.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        env=env,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            try:
                if httpx.get(url + "/health", timeout=2).status_code == 200:
                    break
            except Exception:
                pass
            time.sleep(0.5)
        else:
            raise RuntimeError("le serveur e2e n'a pas demarre")
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=10)
