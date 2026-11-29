"""Pont entre le graphe synchrone et le flux SSE asynchrone."""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any

from agenthub.logging_setup import get_logger
from agenthub.observability.tracing import log_turn_metrics

log = get_logger("api.sse")

_SENTINEL = object()


async def bridge_events(
    gen_factory: Callable[[], Iterator[dict[str, Any]]],
    *,
    conversation_id: str,
) -> AsyncIterator[dict[str, str]]:
    """Execute le generateur synchrone dans un thread et relaie ses evenements.

    Ajoute la latence a l'evenement final, et fixe l'identifiant des demandes
    de validation au thread de la conversation.
    """
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[Any] = asyncio.Queue()
    start = time.monotonic()

    def worker() -> None:
        try:
            for event in gen_factory():
                loop.call_soon_threadsafe(queue.put_nowait, event)
        except Exception as exc:
            log.error("stream_failed", error=str(exc))
            loop.call_soon_threadsafe(
                queue.put_nowait,
                {"type": "error", "message": "Une erreur interne est survenue, reessayez."},
            )
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, _SENTINEL)

    loop.run_in_executor(None, worker)

    while True:
        event = await queue.get()
        if event is _SENTINEL:
            break
        if event.get("type") == "approval_required":
            event["value"]["id"] = conversation_id
        if event.get("type") == "done":
            latency = round((time.monotonic() - start) * 1000)
            event["latence_ms"] = latency
            log_turn_metrics(event, latency)
        yield {"event": event["type"], "data": json.dumps(event, ensure_ascii=False)}
