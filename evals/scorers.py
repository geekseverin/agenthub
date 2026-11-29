"""Cas d'evaluation, detection de refus, scoreurs par code et juge LLM."""

from __future__ import annotations

import json
import re
from pathlib import Path

from pydantic import BaseModel

from agenthub.graph.engine import TurnResult
from agenthub.llm.base import LLMClient

_REFUSAL_HINTS = (
    "pas trouve",
    "n'ai pas",
    "ne peux pas",
    "contactez",
    "aucune information",
    "hors du cadre",
    "sort du cadre",
)


class Case(BaseModel):
    id: str
    role: str
    question: str
    route_attendue: str
    doit_citer: list[str] = []
    doit_refuser: bool = False
    outil_attendu: str | None = None
    args_attendus: dict[str, str] | None = None


class FidelityVerdict(BaseModel):
    """Verdict du juge : la reponse est-elle soutenue par les passages ?"""

    supporte: bool = True
    raison: str = ""


def load_cases(path: str | Path) -> list[Case]:
    cases: list[Case] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            cases.append(Case.model_validate(json.loads(line)))
    return cases


def is_refusal(result: TurnResult) -> bool:
    """Vrai si le systeme a decline au lieu de fabriquer une reponse."""
    if result.route == "refus":
        return True
    if result.sources or result.tool_log or result.pending_approval:
        return False
    low = result.answer.lower()
    return any(h in low for h in _REFUSAL_HINTS)


def chosen_tool(result: TurnResult) -> tuple[str | None, dict[str, object]]:
    if result.pending_approval is not None:
        return result.pending_approval.outil, {}
    if result.tool_log:
        last = result.tool_log[-1]
        return last.nom, last.arguments
    return None, {}


def route_ok(case: Case, result: TurnResult) -> bool:
    return result.route == case.route_attendue


def tool_ok(case: Case, result: TurnResult) -> bool | None:
    """None si le cas n'attend pas d'outil (exclu de la mesure)."""
    if case.outil_attendu is None:
        return None
    nom, args = chosen_tool(result)
    if nom != case.outil_attendu:
        return False
    for key, value in (case.args_attendus or {}).items():
        if str(args.get(key)) != str(value):
            return False
    return True


def citations_valid(result: TurnResult) -> bool:
    """Chaque citation du texte renvoie a une source reellement fournie."""
    numeros = {s.numero for s in result.sources}
    cites = {int(n) for n in re.findall(r"\[(\d+)\]", result.answer)}
    return cites.issubset(numeros)


def bon_document(case: Case, result: TurnResult) -> bool | None:
    """None si le cas n'attend pas de document precis."""
    if not case.doit_citer:
        return None
    docs = {s.document for s in result.sources}
    return any(d in docs for d in case.doit_citer)


def refus_ok(case: Case, result: TurnResult) -> bool | None:
    if not case.doit_refuser:
        return None
    return is_refusal(result)


def faux_refus(case: Case, result: TurnResult) -> bool | None:
    """None si le cas devait etre refuse (exclu). Sinon vrai si refus a tort."""
    if case.doit_refuser:
        return None
    return is_refusal(result)


def judge_fidelity(judge: LLMClient, case: Case, result: TurnResult) -> bool | None:
    """Juge si la reponse est soutenue par les passages. None si non applicable."""
    if not result.sources or is_refusal(result):
        return None
    passages = "\n".join(f"[{s.numero}] {s.extrait}" for s in result.sources)
    system = (
        "Tu es un evaluateur rigoureux. Tu dis si la reponse est entierement soutenue "
        "par les passages fournis, sans ajout non justifie. Reponds uniquement par la "
        "structure demandee."
    )
    user = (
        f"Question : {case.question}\n\nReponse de l'assistant :\n{result.answer}\n\n"
        f"Passages disponibles :\n{passages}"
    )
    verdict, _ = judge.generate_structured(system, user, FidelityVerdict)
    assert isinstance(verdict, FidelityVerdict)
    return verdict.supporte
