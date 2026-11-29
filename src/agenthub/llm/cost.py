"""Comptabilite des jetons et estimation du cout."""

from __future__ import annotations

from agenthub.domain import Usage


def estimate_cost_eur(
    prompt_tokens: int,
    output_tokens: int,
    price_input_eur_per_mtok: float,
    price_output_eur_per_mtok: float,
) -> float:
    """Cout estime d'une requete, en euros."""
    return (
        prompt_tokens * price_input_eur_per_mtok + output_tokens * price_output_eur_per_mtok
    ) / 1_000_000


def make_usage(
    prompt_tokens: int,
    output_tokens: int,
    price_input_eur_per_mtok: float,
    price_output_eur_per_mtok: float,
) -> Usage:
    return Usage(
        prompt_tokens=prompt_tokens,
        output_tokens=output_tokens,
        cost_eur=estimate_cost_eur(
            prompt_tokens, output_tokens, price_input_eur_per_mtok, price_output_eur_per_mtok
        ),
    )
