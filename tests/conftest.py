"""Conftest fuer die SeismoWatch-Playwright-Tests.

WICHTIG: Die Fixture laedt die echten Funktionen aus index.html.
Frueher wurden die Funktionen als KOPIE im Test eingecheckt - dadurch prueften
die Tests eine zweite Implementierung und nicht den Produktivcode. Ein
Mutationstest auf index.html blieb dann gruen, obwohl der Fix fehlte.

Die Fixture holt die benoetigten Funktionen per Klammerzaehlung aus dem
Anwendungscode-Block und injiziert sie einzeln als Datei-Skript.

Hinweis: Die volle index.html (1,97 MB, eingebettetes MapLibre) wird NICHT
geladen - set_content() damit laeuft in einen Timeout. Der App-Code wird
stattdessen in ein minimales HTML-Geruest eingebettet, das die noetigen
Container fuer die Render-Funktionen enthaelt.
"""
import os
import re

import pytest
from playwright.sync_api import sync_playwright

INDEX = "/home/silord/projects/seismowatch/index.html"
SCRIPTS_DIR = "/tmp/pytest_inject_scripts"

# Funktionen, die die Tests brauchen (Abhaengigkeiten zuerst).
FUNKTIONEN = [
    "escapeHtml",
    "sanitizeHtml",
    "safeUrl",
    "magClass",
    "energyTNT",
    "relTime",
    "mapFeedFeature",
]

# Minimales Geruest: die Elemente, die der App-Code zur Laufzeit braucht.
GERUEST = """<!DOCTYPE html>
<html lang="de"><head><meta charset="UTF-8"></head>
<body>
<div id="toasts" role="status" aria-live="polite"></div>
<div id="kpiMax"></div><div id="chipMax"></div>
<table><tbody id="qbody"></tbody></table>
<div id="swarmList"></div><div id="volcList"></div>
<div id="quakeList"></div><div id="tip"></div>
<input id="fmag" type="text"><input id="fwin" type="text">
</body></html>
"""


def _lade_app_code() -> str:
    """Holt den Anwendungscode aus index.html (ohne MapLibre und Snapshot)."""
    with open(INDEX, "r", encoding="utf-8") as f:
        html = f.read()

    bloecke = re.findall(r"<script>(.*?)</script>", html, re.S)
    kandidaten = [b for b in bloecke if "escapeHtml" in b or "mapFeedFeature" in b]
    if not kandidaten:
        raise RuntimeError("Kein Anwendungscode-Block in index.html gefunden")
    return max(kandidaten, key=len)


def _hole_funktion(code: str, name: str) -> str:
    """Schneidet eine Funktionsdefinition per Klammerzaehlung heraus.

    Beruecksichtigt Strings, Kommentare, Regex-Literale UND HTML-Entities
    wie '&#39;' - deren Klammern sind kein Code und duerfen die Zaehlung
    nicht verfaelschen.
    """
    m = re.search(rf"function {re.escape(name)}\s*\(", code)
    if not m:
        raise RuntimeError(f"Funktion {name}() nicht im Anwendungscode gefunden")
    start = m.start()
    klammer = code.index("{", m.end() - 1)
    tiefe = 0
    i = klammer
    n = len(code)
    while i < n:
        c = code[i]
        # HTML-Entity: &#39; &#x27; &amp; -> ueberspringen
        if c == "&" and i + 2 < n and code[i + 1] == "#":
            j = code.find(";", i)
            if 0 <= j - i <= 10:
                i = j + 1
                continue
        if c == "/" and i + 1 < n and code[i + 1] == "/":
            ende = code.find("\n", i)
            i = n if ende < 0 else ende + 1
            continue
        if c == "/" and i + 1 < n and code[i + 1] == "*":
            ende = code.find("*/", i)
            i = n if ende < 0 else ende + 2
            continue
        if c in "'\"":
            q = c
            i += 1
            while i < n:
                if code[i] == "\\":
                    i += 2
                    continue
                if code[i] == q:
                    break
                i += 1
            i += 1
            continue
        if c == "/" and i + 1 < n and code[i + 1] not in "/*":
            # Regex-Literal - Inhalt ueberspringen bis zum schliessenden /
            j = i + 1
            in_klasse = False
            while j < n:
                if code[j] == "\\":
                    j += 2
                    continue
                if code[j] == "[":
                    in_klasse = True
                elif code[j] == "]":
                    in_klasse = False
                elif code[j] == "/" and not in_klasse:
                    break
                elif code[j] == "\n":
                    break
                j += 1
            i = j + 1
            # Flags ueberspringen
            while i < n and code[i].isalpha():
                i += 1
            continue
        if c == "{":
            tiefe += 1
        elif c == "}":
            tiefe -= 1
            if tiefe == 0:
                return code[start:i + 1]
        i += 1
    raise RuntimeError(f"Funktion {name}() nicht sauber geschlossen")


@pytest.fixture(scope="function")
def page():
    """Browser-Seite mit den ECHTEN Funktionen aus index.html."""
    app_code = _lade_app_code()
    os.makedirs(SCRIPTS_DIR, exist_ok=True)

    teile = []
    for name in FUNKTIONEN:
        try:
            teile.append(_hole_funktion(app_code, name))
        except RuntimeError:
            teile.append(None)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"]
        )
        page = browser.new_page()
        page.set_content(GERUEST)
        page.wait_for_load_state("load")

        page.evaluate(
            """() => {
                window.state = window.state || {};
                window.state.swarms = window.state.swarms || [];
                window.state.filtered = window.state.filtered || [];
                window.state.selectedQuakeId = window.state.selectedQuakeId || null;
                window.state.refNow = window.state.refNow || Date.now();
            }"""
        )

        for name, quelltext in zip(FUNKTIONEN, teile):
            if quelltext is None:
                continue
            pfad = os.path.join(SCRIPTS_DIR, f"{name}.js")
            with open(pfad, "w", encoding="utf-8") as f:
                f.write(quelltext + "\n")
            try:
                page.add_script_tag(path=pfad)
            except Exception as exc:  # pragma: no cover
                raise RuntimeError(
                    f"{name}() konnte nicht injiziert werden: {exc}"
                ) from exc

        vorhanden = page.evaluate("typeof window.escapeHtml")
        if vorhanden == "undefined":
            raise RuntimeError(
                "escapeHtml nicht als Global verfuegbar - App-Code nicht injiziert"
            )

        yield page
        browser.close()
