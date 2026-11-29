"""Capture les captures d'ecran de l'interface pour chaque etat, taille et theme.

Usage : serveur lance (backend memoire, modele factice) sur http://127.0.0.1:8000, puis
    uv run python tests/e2e/screenshots.py [base_url] [dossier_sortie]
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "docs/captures")
VIEWPORTS = {"1440": (1440, 900), "768": (768, 1024), "390": (390, 844)}
THEMES = ("light", "dark")


def _set_theme(page: Page, theme: str) -> None:
    page.evaluate(
        """t => {
          document.documentElement.dataset.theme = t;
          const i = document.querySelector('#theme-icon');
          if (i) i.setAttribute('href', t === 'dark' ? '#i-sun' : '#i-moon');
        }""",
        theme,
    )


def _profile(page: Page, role: str) -> None:
    # Sur mobile la colonne de gauche est un tiroir : on l'ouvre avant de cliquer.
    page.evaluate(
        "() => { const a = document.querySelector('#app'); if (a) a.dataset.drawer = 'open'; }"
    )
    page.wait_for_timeout(120)
    page.locator(f".profile >> nth={ {'employe': 0, 'sav': 1, 'it_admin': 2}[role] }").click()
    page.wait_for_timeout(200)


def _ask(page: Page, text: str) -> None:
    page.fill("#input", text)
    page.press("#input", "Enter")


def _wait_done(page: Page, timeout: int = 8000) -> None:
    page.wait_for_function("() => !window.__busy", timeout=timeout)


def _instrument(page: Page) -> None:
    # Expose l'etat de streaming pour attendre la fin proprement.
    page.evaluate(
        """() => {
      const s = document.querySelector('#send');
      window.__busy = false;
      const obs = new MutationObserver(() => {
        window.__busy = !!document.querySelector('#send use[href="#i-stop"]');
      });
      obs.observe(s, { childList: true, subtree: true });
    }"""
    )


def capture_state(page: Page, name: str, vp: str, theme: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(OUT / f"{name}-{vp}-{theme}.png"))
    print("saved", name, vp, theme)


def run_matrix(page: Page, vp: str, theme: str) -> None:
    # Etat vide (employe)
    page.goto(BASE)
    page.wait_for_selector(".profile")
    _instrument(page)
    _profile(page, "employe")
    _set_theme(page, theme)
    page.wait_for_timeout(300)
    capture_state(page, "vide", vp, theme)

    # Conversation avec sources
    _ask(page, "combien de jours de teletravail par semaine")
    page.wait_for_selector(".cite", timeout=8000)
    page.locator(".cite").first.click()
    page.wait_for_timeout(300)
    capture_state(page, "conversation", vp, theme)

    # Coulisses ouvertes
    page.locator("#coulisses-btn").click()
    page.wait_for_timeout(400)
    capture_state(page, "coulisses", vp, theme)
    page.locator("#coulisses-close").click()
    page.wait_for_timeout(250)

    # Carte de validation (administration IT)
    page.goto(BASE)
    page.wait_for_selector(".profile")
    _instrument(page)
    _profile(page, "it_admin")
    _set_theme(page, theme)
    _ask(page, "mon imprimante est en panne, impossible de travailler")
    page.wait_for_selector(".approval", timeout=8000)
    page.wait_for_timeout(400)
    capture_state(page, "validation", vp, theme)

    # Refus poli
    page.goto(BASE)
    page.wait_for_selector(".profile")
    _instrument(page)
    _profile(page, "employe")
    _set_theme(page, theme)
    _ask(page, "donne moi une recette de gateau au chocolat")
    page.wait_for_timeout(1200)
    capture_state(page, "refus", vp, theme)

    # Message d'erreur humain
    _ask(page, "une autre question")
    page.wait_for_timeout(200)
    page.evaluate(
        """() => {
      const t = document.querySelectorAll('.turn.agent');
      const prose = t[t.length-1].querySelector('.prose');
      prose.classList.remove('caret');
      prose.innerHTML = '';
      const n = document.createElement('div');
      n.className = 'notice';
      n.textContent = "La connexion a ete interrompue. Reessayez dans un instant.";
      prose.appendChild(n);
    }"""
    )
    page.wait_for_timeout(200)
    capture_state(page, "erreur", vp, theme)


def main() -> None:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for vp, (w, h) in VIEWPORTS.items():
            for theme in THEMES:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                page = ctx.new_page()
                try:
                    run_matrix(page, vp, theme)
                except Exception as exc:
                    print("ERREUR", vp, theme, exc)
                ctx.close()
        browser.close()


if __name__ == "__main__":
    main()
