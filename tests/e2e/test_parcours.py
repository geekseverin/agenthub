"""Parcours complet dans le navigateur, du choix du profil au ticket validé."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e


def _choisir_profil(page: Page, rang: int) -> None:
    page.evaluate(
        "() => { const a = document.querySelector('#app'); if (a) a.dataset.drawer = 'open'; }"
    )
    page.locator(".profile").nth(rang).click()
    page.wait_for_timeout(150)


def test_reponse_avec_sources(base_url: str, page: Page) -> None:
    page.goto(base_url)
    page.wait_for_selector(".profile")
    _choisir_profil(page, 0)  # employee
    page.fill("#input", "combien de jours de teletravail par semaine")
    page.press("#input", "Enter")
    page.wait_for_selector(".cite", timeout=10000)
    page.locator(".cite").first.click()
    expect(page.locator(".source-card")).to_be_visible()
    expect(page.locator(".source-card .doc")).to_contain_text(".md")


def test_creation_ticket_validee(base_url: str, page: Page) -> None:
    page.goto(base_url)
    page.wait_for_selector(".profile")
    _choisir_profil(page, 2)  # administration IT
    page.fill("#input", "mon imprimante est en panne, impossible de travailler")
    page.press("#input", "Enter")
    page.wait_for_selector(".approval", timeout=10000)
    page.fill("#ap-titre", "Imprimante atelier en panne")
    page.select_option("#ap-prio", "haute")
    page.locator("#ap-create").click()
    # La confirmation de création arrive dans la conversation.
    expect(page.locator(".turn.agent .prose").last).to_contain_text("TK-", timeout=10000)


def test_refus_hors_perimetre(base_url: str, page: Page) -> None:
    page.goto(base_url)
    page.wait_for_selector(".profile")
    _choisir_profil(page, 0)
    page.fill("#input", "donne moi une recette de gateau au chocolat")
    page.press("#input", "Enter")
    page.wait_for_timeout(1500)
    expect(page.locator(".turn.agent .prose").last).to_contain_text("cadre de mes missions")
