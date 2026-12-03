"""Configuration : variables d'environnement et fichiers YAML.

Les secrets passent par l'environnement, le reste par des fichiers versionnes.
Aucune valeur metier n'est codee en dur dans le reste de l'application.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Role = Literal["employe", "sav", "it_admin"]
Route = Literal["rh", "commandes", "it", "accueil", "refus"]
Provider = Literal["gemini", "openai"]


class Settings(BaseSettings):
    """Parametres sensibles ou lies a l'environnement d'execution."""

    model_config = SettingsConfigDict(
        env_prefix="",
        env_file=".env",
        extra="ignore",
        populate_by_name=True,
        # GitHub Codespaces injecte parfois une variable vide pour un secret non
        # configure : sans ceci, cette valeur vide masquerait celle de .env.
        env_ignore_empty=True,
    )

    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    database_url: str = Field(
        default="postgresql://agenthub:agenthub@localhost:5432/agenthub",
        alias="DATABASE_URL",
    )
    agenthub_config: str = Field(default="config/config.yaml", alias="AGENTHUB_CONFIG")
    llm_mode: Literal["auto", "fake", "real"] = Field(default="auto", alias="AGENTHUB_LLM_MODE")
    backend: Literal["postgres", "memory"] = Field(default="postgres", alias="AGENTHUB_BACKEND")
    log_level: str = Field(default="info", alias="AGENTHUB_LOG_LEVEL")
    mlflow_tracking_uri: str = Field(default="sqlite:///mlflow.db", alias="MLFLOW_TRACKING_URI")
    # En production (ex. Render), amorce la base au demarrage si elle est vide :
    # charge les donnees fictives et indexe les documents. A activer une fois.
    bootstrap: bool = Field(default=False, alias="AGENTHUB_BOOTSTRAP")

    def api_key_for(self, provider: Provider) -> str:
        """Cle d'API du fournisseur configure."""
        return {"gemini": self.gemini_api_key, "openai": self.openai_api_key}[provider]

    def is_fake(self, provider: Provider) -> bool:
        """Vrai si l'application doit utiliser le modele factice pour ce fournisseur."""
        if self.llm_mode == "fake":
            return True
        if self.llm_mode == "real":
            return False
        return not self.api_key_for(provider)


class RetryConfig(BaseModel):
    max_attempts: int = 6
    initial_wait_s: float = 2.0
    max_wait_s: float = 60.0


class LLMConfig(BaseModel):
    provider: Provider = "gemini"
    generation_model: str
    embedding_model: str
    embedding_dim: int = Field(gt=0)
    temperature: float = 0.2
    max_output_tokens: int = 1024
    request_timeout_s: int = 60
    judge_model: str
    price_input_eur_per_mtok: float = 0.0
    price_output_eur_per_mtok: float = 0.0
    retry: RetryConfig = RetryConfig()


class RagConfig(BaseModel):
    chunk_max_chars: int = Field(gt=0)
    chunk_overlap_chars: int = Field(ge=0)
    top_k: int = Field(gt=0)
    relevance_threshold: float = Field(ge=0.0, le=1.0)
    fake_relevance_threshold: float = Field(default=0.30, ge=0.0, le=1.0)


class GuardsConfig(BaseModel):
    max_message_chars: int = Field(gt=0)


class SecurityConfig(BaseModel):
    rate_limit_per_minute: int = Field(gt=0)


class DemoProfile(BaseModel):
    key: str
    user_id: str
    nom: str
    role: Role


class AppMeta(BaseModel):
    product_name: str
    entreprise: str


class AppConfig(BaseModel):
    """Configuration applicative chargee depuis config.yaml."""

    app: AppMeta
    llm: LLMConfig
    rag: RagConfig
    guards: GuardsConfig
    security: SecurityConfig
    demo_profiles: list[DemoProfile]

    def profile_by_key(self, key: str) -> DemoProfile | None:
        return next((p for p in self.demo_profiles if p.key == key), None)


class AssistantConfig(BaseModel):
    """Definition d'un assistant, chargee depuis config/assistants/*.yaml."""

    nom: str
    libelle: str
    description: str
    prompt_systeme: str
    outils: list[str] = Field(default_factory=list)
    base_documents: str | None = None
    roles_autorises: list[Role]
    refus_si_sans_source: bool = False

    @field_validator("outils")
    @classmethod
    def _outils_uniques(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("liste d'outils avec doublons")
        return v

    def prompt_text(self, root: Path) -> str:
        """Lit le prompt systeme depuis son fichier."""
        return (root / self.prompt_systeme).read_text(encoding="utf-8").strip()


def load_app_config(path: str | Path) -> AppConfig:
    """Charge et valide config.yaml."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return AppConfig.model_validate(raw)


def load_assistants(directory: str | Path) -> dict[str, AssistantConfig]:
    """Charge tous les assistants d'un dossier, indexes par nom."""
    result: dict[str, AssistantConfig] = {}
    for file in sorted(Path(directory).glob("*.yaml")):
        cfg = AssistantConfig.model_validate(yaml.safe_load(file.read_text(encoding="utf-8")))
        result[cfg.nom] = cfg
    if not result:
        raise FileNotFoundError(f"aucun assistant trouve dans {directory}")
    return result


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def get_config() -> AppConfig:
    return load_app_config(get_settings().agenthub_config)
