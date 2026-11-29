"""Chargement et validation de la configuration."""

from __future__ import annotations

import pytest
import yaml
from pydantic import ValidationError

from agenthub.config import load_app_config, load_assistants


def test_charge_config() -> None:
    cfg = load_app_config("config/config.yaml")
    assert cfg.app.entreprise
    assert cfg.llm.embedding_dim > 0
    assert len(cfg.demo_profiles) == 3
    assert {p.role for p in cfg.demo_profiles} == {"employe", "sav", "it_admin"}


def test_profile_par_cle() -> None:
    cfg = load_app_config("config/config.yaml")
    assert cfg.profile_by_key("demo-sav") is not None
    assert cfg.profile_by_key("inconnue") is None


def test_charge_assistants() -> None:
    assistants = load_assistants("config/assistants")
    assert set(assistants) == {"rh", "commandes", "it"}
    assert assistants["commandes"].roles_autorises == ["sav", "it_admin"]
    assert assistants["rh"].refus_si_sans_source is True


def test_outils_sans_doublon(tmp_path) -> None:  # type: ignore[no-untyped-def]
    bad = tmp_path / "x.yaml"
    bad.write_text(
        yaml.safe_dump(
            {
                "nom": "x",
                "libelle": "X",
                "description": "d",
                "prompt_systeme": "p",
                "outils": ["a", "a"],
                "roles_autorises": ["employe"],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        load_assistants(tmp_path)
