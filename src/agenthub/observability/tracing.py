"""Configuration du suivi MLflow et journal structure des metriques par requete.

Le suivi MLflow sert surtout a l'evaluation (section 9). Pour chaque requete, les
indicateurs cles (routage, latence, jetons, cout, erreurs) sont journalises en JSON,
format proche des conventions OpenTelemetry pour l'IA generative.
"""

from __future__ import annotations

from typing import Any

from agenthub.logging_setup import get_logger

log = get_logger("observability")
_metrics = get_logger("metrics")


def init_tracing(tracking_uri: str) -> None:
    """Configure MLflow au mieux. Ne bloque jamais le demarrage en cas d'echec."""
    try:
        import mlflow

        mlflow.set_tracking_uri(tracking_uri)
        log.info("mlflow_pret", uri=tracking_uri)
    except Exception as exc:
        log.warning("mlflow_indisponible", error=str(exc))


def log_turn_metrics(event: dict[str, Any], latency_ms: int) -> None:
    """Journalise les indicateurs d'un tour termine."""
    usage = event.get("usage", {})
    flags = event.get("flags", [])
    _metrics.info(
        "turn",
        route=event.get("route"),
        assistant=event.get("assistant"),
        latence_ms=latency_ms,
        jetons=usage.get("prompt_tokens", 0) + usage.get("output_tokens", 0),
        cout_eur=usage.get("cost_eur", 0.0),
        refus=event.get("route") == "refus",
        drapeaux=flags,
    )
