"""Conftest fuer die SeismoWatch-Playwright-Tests.

WICHTIG: Die Fixture laedt die echten Funktionen und Konstanten aus index.html.
Frueher wurden Funktionen als Kopie im Test eingecheckt - dadurch prueften die
Tests eine zweite Implementierung und nicht den Produktivcode. Ein
Mutationstest auf index.html blieb dann gruen, obwohl der Fix fehlte.

Die Fixture holt die benoetigten Funktionen per Klammerzaehlung aus dem
Anwendungscode-Block und injiziert sie einzeln als Datei-Skript.

Hinweis: Die volle index.html (1,97 MB, eingebettetes MapLibre) wird NICHT
geladen - set_content() damit laeuft in einen Timeout. Der App-Code wird
stattdessen in ein minimales HTML-Geruest eingebettet. Die relevanten
Auszeichnungen fuer ARIA/Buttons werden dabei direkt aus index.html gelesen,
damit auch Aenderungen an der echten Seite getestet werden.
"""
import os
import re

import pytest
from playwright.sync_api import sync_playwright

INDEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")
# Eigener Ordner je Prozess, damit parallele Testlaeufe sich nicht ueberschreiben.
SCRIPTS_DIR = f"/tmp/pytest_inject_scripts_{os.getpid()}"

# Funktionen, die die Tests brauchen (Abhaengigkeiten zuerst).
FUNKTIONEN = [
    "escapeHtml",
    "sanitizeHtml",
    "safeUrl",
    "magClass",
    "energyTNT",
    "relTime",
    "fmtAbs",
    "fmtUtc",
    "fmtEnergy",
    "colorForDepth",
    "flagEmoji",
    "haversine",
    "pointInRing",
    "segDistKm",
    "plateAt",
    "nearestBoundary",
    "nearestVolcano",
    "quakePopupHTML",
    "renderList",
    "renderKPIs",
    "renderVolcanoList",
    "volcanoPopupHTML",
    "renderPlateList",
    "renderSwarms",
    "toast",
    "quakeTooltipHtml",
    "updateChips",
    "mapFeedFeature",
    "embeddedQuakes",
    "mergeQuakes",
    "loadEmbedded",
    "quakeFC",
    "filterQuakes",
    "drawHist",
    "applyFilters",
    "setTimeFilter",
    "xhrFetch",
    "fetchJson",
    "fetchFeeds",
    "quakeSourceOptions",
    "quakeClusterLayerSpecs",
    "onClusterClick",
    "pillarHeight",
    "pillarGeometry",
    "buildPillarFeatures",
    "pillarInfoText",
    "updatePillars",
    "rebuildOverlays",
    "applyMapProjection",
    "applySky",
    "applyLayerSettings",
    "setProjection",
    "csvField",
    "buildCsv",
    "exportCsv",
    "setRefreshError",
    "doRefresh",
    "circlePolygon",
    "updateSwarmMarkers",
    "prefersReducedMotion",
    "motionDuration",
    "bboxOfGeometry",
    "tlLabels",
    "tlSetRange",
    "setTimeline",
]

# Event-Listener, die direkt aus index.html injiziert werden (keine Nachbauten).
LISTENER = [
    "$('#quakeTableBody').addEventListener('click', e=>{",
    "document.addEventListener('click', e=>{",
    "document.addEventListener('keydown',e=>{",
    "window.addEventListener('online', ()=>{",
]

# Top-Level-Konstanten, die die Funktionen zur Laufzeit brauchen.
KONSTANTEN = [
    "$",
    "$$",
    "NF",
    "NF1",
    "rtf",
    "norm",
    "MAG_COLORS",
    "DEPTH_EXPR",
    "VOLC_COLORS",
    "VOLC_LABELS",
    "REFRESH_MS",
    "FAIL_RETRY_MS",
    "feedErrors",
    "LOCAL_FEED",
    "FEED_URLS",
    "CACHE_MAX_AGE_MS",
    "OFFLINE_STYLE",
    "MAX_SAEULEN",
    "CLUSTER_RADIUS",
    "CLUSTER_MAX_ZOOM",
    "TIMELINE_WINDOW_H",
]

# Top-Level-Variablen (let), die Funktionen zur Laufzeit brauchen.
VARIABLEN = [
    "refreshFailCount",
    "lastFailToastAt",
    "nextRefreshAt",
]


def _lade_html() -> str:
    with open(INDEX, "r", encoding="utf-8") as f:
        return f.read()


def _lade_app_code(html: str | None = None) -> str:
    """Holt den Anwendungscode aus index.html (ohne MapLibre und Snapshot)."""
    if html is None:
        html = _lade_html()

    bloecke = re.findall(r"<script>(.*?)</script>", html, re.DOTALL)
    kandidaten = [b for b in bloecke if "escapeHtml" in b or "mapFeedFeature" in b]
    if not kandidaten:
        raise RuntimeError("Kein Anwendungscode-Block in index.html gefunden")
    return max(kandidaten, key=len)


def _hole_konstante(code: str, name: str) -> str:
    """Schneidet eine Top-Level-Deklaration 'const name = ...;' heraus."""
    treffer = list(re.finditer(rf"^const\s+{re.escape(name)}\s*=", code, re.MULTILINE))
    if len(treffer) != 1:
        raise RuntimeError(
            f"Konstante {name} nicht eindeutig im Anwendungscode gefunden "
            f"({len(treffer)} Treffer)"
        )
    start = treffer[0].start()
    ende = code.find(";", treffer[0].end())
    if ende < 0:
        raise RuntimeError(f"Konstante {name} nicht sauber abgeschlossen")
    return code[start:ende + 1]


def _hole_variablendeklaration(code: str, name: str) -> str:
    """Schneidet eine Top-Level-'let'-Deklaration mit der Variablen name heraus."""
    treffer = list(
        re.finditer(
            rf"^let\s+[^\n;]*\b{re.escape(name)}\b[^\n;]*;", code, re.MULTILINE
        )
    )
    if len(treffer) != 1:
        raise RuntimeError(
            f"Variable {name} nicht eindeutig im Anwendungscode gefunden "
            f"({len(treffer)} Treffer)"
        )
    return treffer[0].group(0)


def _hole_default_filters(code: str) -> str:
    """Schneidet das echte filters-Objekt aus der state-Deklaration in index.html."""
    state_quelle = _hole_konstante(code, "state")
    treffer = re.findall(r"\bfilters\s*:\s*(\{[^{}]*\})", state_quelle)
    if len(treffer) != 1:
        raise RuntimeError(
            "Filter-Defaults nicht eindeutig in state gefunden "
            f"({len(treffer)} Treffer)"
        )
    return treffer[0]


def _schneide_klammerblock(code: str, start: int, klammer: int) -> str:
    """Schneidet ab start bis zur passenden schliessenden Klammer."""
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
        if c == "`":
            # Template-Literal: ${...} kann Code mit Klammern enthalten.
            i += 1
            while i < n:
                if code[i] == "\\":
                    i += 2
                    continue
                if code[i] == "`":
                    i += 1
                    break
                if code[i] == "$" and i + 1 < n and code[i + 1] == "{":
                    i += 2
                    tiefe_expr = 1
                    while i < n and tiefe_expr > 0:
                        if code[i] in "'\"":
                            q2 = code[i]
                            i += 1
                            while i < n:
                                if code[i] == "\\":
                                    i += 2
                                    continue
                                if code[i] == q2:
                                    break
                                i += 1
                        elif code[i] == "{":
                            tiefe_expr += 1
                        elif code[i] == "}":
                            tiefe_expr -= 1
                        i += 1
                    continue
                i += 1
            continue
        if c == "/" and i + 1 < n and code[i + 1] not in "/*":
            # Division erkennen: nach Bezeichner/Zahl/')'/']'/'}' ist '/' kein Regex.
            davor = code[:i].rstrip()
            vorzeichen = davor[-1] if davor else ""
            if vorzeichen and (vorzeichen.isalnum() or vorzeichen in "_$)]}"):
                i += 1
                continue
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
                elif (code[j] == "/" and not in_klasse) or code[j] == "\n":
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
    raise RuntimeError("Klammerblock nicht sauber geschlossen")


def _hole_funktion(code: str, name: str) -> str:
    """Schneidet eine Funktionsdefinition per Klammerzaehlung heraus.

    Beruecksichtigt Strings, Kommentare, Regex-Literale UND HTML-Entities
    wie '&#39;' - deren Klammern sind kein Code und duerfen die Zaehlung
    nicht verfaelschen.
    """
    m = re.search(rf"(?:async\s+)?function {re.escape(name)}\s*\(", code)
    if not m:
        raise RuntimeError(f"Funktion {name}() nicht im Anwendungscode gefunden")
    start = m.start()
    klammer = code.index("{", m.end() - 1)
    try:
        return _schneide_klammerblock(code, start, klammer)
    except RuntimeError as exc:
        raise RuntimeError(f"Funktion {name}() nicht sauber geschlossen") from exc


def _hole_listener(code: str, marker: str) -> str:
    """Schneidet eine addEventListener-Anweisung per Klammerzaehlung heraus."""
    treffer = list(re.finditer(re.escape(marker), code))
    if len(treffer) != 1:
        raise RuntimeError(
            f"Listener {marker!r} nicht eindeutig im Anwendungscode gefunden "
            f"({len(treffer)} Treffer)"
        )
    start = treffer[0].start()
    klammer = code.index("{", treffer[0].start())
    block = _schneide_klammerblock(code, start, klammer)
    rest = code[start + len(block):]
    ende = re.match(r"\s*\)\s*;", rest)
    if not ende:
        raise RuntimeError(f"Listener {marker!r} nicht sauber abgeschlossen")
    return block + rest[:ende.end()]


def _baue_geruest(html: str) -> str:
    """Minimales HTML-Geruest; ARIA/Buttons kommen direkt aus index.html."""
    toasts = re.search(r'<div\b[^>]*\bid="toasts"[^>]*></div>', html, re.DOTALL)
    btn2d = re.search(r'<button\b[^>]*\bid="btn2d"[^>]*>.*?</button>', html, re.DOTALL)
    btn3d = re.search(r'<button\b[^>]*\bid="btn3d"[^>]*>.*?</button>', html, re.DOTALL)
    time_chips = re.search(
        r'<div\b[^>]*\bid="timeChips"[^>]*>.*?</div>', html, re.DOTALL
    )
    clockbox = re.search(r'<div class="clockbox"[^>]*>.*?</div>', html, re.DOTALL)
    offline_banner = re.search(
        r'<div\b[^>]*\bid="offlineBanner"[^>]*>.*?</div>', html, re.DOTALL
    )
    hist_canvas = re.search(
        r'<canvas\b[^>]*\bid="histCanvas"[^>]*></canvas>', html, re.DOTALL
    )
    hist_note = re.search(
        r'<div\b[^>]*\bid="histNote"[^>]*></div>', html, re.DOTALL
    )
    if (
        not toasts
        or not btn2d
        or not btn3d
        or not time_chips
        or not clockbox
        or not offline_banner
        or not hist_canvas
        or not hist_note
    ):
        raise RuntimeError(
            "Toasts/Buttons/Zeitfilter/Clockbox/Banner/Histogramm nicht in index.html gefunden"
        )
    return f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="UTF-8"></head>
<body>
{toasts.group(0)}
{btn2d.group(0)}
{btn3d.group(0)}
{time_chips.group(0)}
{clockbox.group(0)}
<div id="kpi24h"></div><div id="kpi24hSub"></div>
<div id="kpiMax"></div><div id="kpiMaxSub"></div>
<div id="kpiDeep"></div><div id="kpiDeepSub"></div><div id="kpiEnergy"></div>
<div id="chipMax"></div>
<div id="chip24h"></div><div id="chipSwarm"></div>
{offline_banner.group(0)}
<span id="embedGen"></span><span id="liveDot"></span><span id="liveBadge"></span>
<div id="refreshRing"><span id="refreshSec">90</span></div>
<div id="pillarInfo"></div>
{hist_canvas.group(0)}
{hist_note.group(0)}
<table><tbody id="quakeTableBody"></tbody></table>
<div id="quakeCount"></div><div id="loadState"></div><div id="listEmpty"></div>
<div id="swarmList"></div><div id="swarmBadge"></div>
<div id="swarmCount"></div><div id="swarmScope"></div>
<div id="volcList"></div><div id="quakeList"></div>
<div id="volcanoCount"></div><div id="volcanoList"></div>
<div id="plateCount"></div><div id="plateList"></div>
<div id="tip"></div><div id="plateTip"></div>
<input id="fmag" type="text"><input id="fwin" type="text">
</body></html>
"""


@pytest.fixture(scope="session")
def browser():
    """Ein Chromium-Browser fuer alle Tests (schneller als pro Test)."""
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"]
        )
        yield b
        b.close()


def _neue_seite(browser, ohne_rtf: bool = False, timezone_id: str | None = None):
    html = _lade_html()
    app_code = _lade_app_code(html)
    os.makedirs(SCRIPTS_DIR, exist_ok=True)

    page = browser.new_page(timezone_id=timezone_id) if timezone_id else browser.new_page()
    page.set_content(_baue_geruest(html))
    page.wait_for_load_state("load")
    if ohne_rtf:
        # Vor dem Laden der App-Skripte Intl.RelativeTimeFormat entfernen.
        page.evaluate(
            "() => { window.Intl = window.Intl || {}; "
            "try { window.Intl.RelativeTimeFormat = undefined; } catch(e) {} }"
        )

    page.evaluate(
        """() => {
            window.EMBED = window.EMBED || {plates:{features:[]}, boundaries:{features:[]}, quakes:[], volcanoes:[]};
            window.PLATE_NAMES = window.PLATE_NAMES || {};
            window.swarmMarkers = window.swarmMarkers || [];
            window.swarmRetry = window.swarmRetry || false;
            window.state = window.state || {};
            window.state.quakes = window.state.quakes || [];
            window.state.quakeIndex = window.state.quakeIndex || new Map();
            window.state.filtered = window.state.filtered || [];
            window.state.swarms = window.state.swarms || [];
            window.state.volcanoes = window.state.volcanoes || [];
            window.state.selectedQuakeId = window.state.selectedQuakeId || null;
            window.state.stale = window.state.stale || false;
            window.state.refNow = window.state.refNow || Date.now();
            window.state.lastRefresh = window.state.lastRefresh || 0;
            window.state.offline = window.state.offline || false;
            window.state.snapshotRef = window.state.snapshotRef || null;
            window.state.projection = window.state.projection || 'globe';
            window.state.filters = window.state.filters || {minMag:0,hours:24,dMin:0,dMax:9999,search:'',sort:'time-desc'};
            window.state.volcanoFilter = window.state.volcanoFilter || {search:'', status:'all'};
            window.state.timeline = window.state.timeline || {active:false, playing:false, cursor:Date.now(), speedH:12};
            window.state.layers = window.state.layers || {swarms:false};
            window.state.swarmsSkippedDiam = window.state.swarmsSkippedDiam || 0;
            window.updateSwarmMarkers = window.updateSwarmMarkers || function(){};
        }"""
    )

    default_filters = _hole_default_filters(app_code)
    page.evaluate(f"() => {{ window.state.filters = {default_filters}; }}")

    skripte = []
    for name in KONSTANTEN:
        skripte.append((f"konst_{name}", _hole_konstante(app_code, name)))
    gesehene_var = set()
    for name in VARIABLEN:
        dekl = _hole_variablendeklaration(app_code, name)
        if dekl in gesehene_var:
            continue
        gesehene_var.add(dekl)
        skripte.append((f"var_{name}", dekl))
    for name in FUNKTIONEN:
        skripte.append((name, _hole_funktion(app_code, name)))
    for idx_l, marker in enumerate(LISTENER):
        skripte.append((f"listener_{idx_l}", _hole_listener(app_code, marker)))

    for idx, (name, quelltext) in enumerate(skripte):
        pfad = os.path.join(SCRIPTS_DIR, f"{idx:02d}_{name}.js")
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
    return page


@pytest.fixture(scope="function")
def page(browser):
    """Browser-Seite mit den ECHTEN Funktionen aus index.html."""
    p = _neue_seite(browser, ohne_rtf=False)
    yield p
    p.close()


@pytest.fixture(scope="function")
def page_ohne_rtf(browser):
    """Browser-Seite ohne Intl.RelativeTimeFormat (Fallback-Test)."""
    p = _neue_seite(browser, ohne_rtf=True)
    yield p
    p.close()


@pytest.fixture(scope="function")
def page_utc(browser):
    """Browser-Seite mit fester Zeitzone UTC (fuer Europe/Vienna-Tests)."""
    p = _neue_seite(browser, ohne_rtf=False, timezone_id="UTC")
    yield p
    p.close()
