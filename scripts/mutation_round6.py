#!/usr/bin/env python3
"""Mutationstest Runde 6 (SeismoWatch).

Nimmt die 7 Fixes aus Runde 6 zurueck und prueft, ob die passenden Tests
ROT werden. Restore per Datei-Kopie im finally-Block, md5-Pruefung vor/nach
jeder Mutation. Mutations mit JS-Syntaxfehler sind Skips (kein Beweis).

Wichtig: Ein Test, der mit einem anderen Fehler als AssertionError abbreicht
(z.B. KeyError), zaehlt NICHT als Beweis - er ist dann kaputt.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(REPO, "index.html")
PYTEST = "/home/silord/.venvs/playwright/bin/python"

MUTATIONEN = [
    # --- B1: Toast-Drosselung + Backoff -------------------------------------
    (
        "R6M1-toast-drosselung",
        "Fehler-Toast wird nicht mehr gedrosselt (jeder Fehler erzeugt einen Toast)",
        "TestB1DrosselungUndBanner",
        [
            (
                "    if(Date.now()-lastFailToastAt > 60000){\n"
                "      toast(`\u26a0\ufe0f <b>Live-Abruf fehlgeschlagen</b>",
                "    if(true){\n"
                "      toast(`\u26a0\ufe0f <b>Live-Abruf fehlgeschlagen</b>",
            ),
        ],
    ),
    (
        "R6M2-backoff",
        "Retry-Backoff waechst nicht mehr (immer FAIL_RETRY_MS)",
        "TestB1DrosselungUndBanner",
        [
            (
                "    const backoff = Math.min(120000, FAIL_RETRY_MS * Math.pow(2, Math.max(0, refreshFailCount-1)));",
                "    const backoff = FAIL_RETRY_MS;",
            ),
        ],
    ),
    # --- B2: applyFilters im stale-Zweig ------------------------------------
    (
        "R6M3-stale-applyfilters",
        "stale-Zweig berechnet die UI nicht mehr neu (kein applyFilters)",
        "TestB2StaleUiNeuBerechnen",
        [
            (
                "      if(!state.timeline.active) $('#liveBadge').textContent='ALT';\n"
                "      applyFilters();\n"
                "    }\n"
                "    const detail=(feedErrors.slice(-2).join(' \u00b7 ')||'unbekannt');",
                "      if(!state.timeline.active) $('#liveBadge').textContent='ALT';\n"
                "    }\n"
                "    const detail=(feedErrors.slice(-2).join(' \u00b7 ')||'unbekannt');",
            ),
        ],
    ),
    # --- B3: relTime-Referenz ------------------------------------------------
    (
        "R6M4-reltime-ref",
        "relTime() rechnet wieder nur gegen Date.now()",
        "TestB3RelTimeReferenz",
        [
            (
                "  const ref = (refNow == null) ? Date.now() : Number(refNow);",
                "  const ref = Date.now();",
            ),
        ],
    ),
    # --- B4: Offline-Glyphen -------------------------------------------------
    (
        "R6M5-offline-glyphs",
        "OFFLINE_STYLE laedt wieder Glyphen von externer URL",
        "TestB4OfflineGlyphen",
        [
            (
                "const OFFLINE_STYLE = { version:8, name:'SeismoWatch Offline', sources:{},\n"
                "  layers:[{ id:'bg', type:'background', paint:{ 'background-color':'#071019' } }] };",
                "const OFFLINE_STYLE = { version:8, name:'SeismoWatch Offline', sources:{},\n"
                "  glyphs:'https://fonts.openmaptiles.org/{fontstack}/{range}.pbf',\n"
                "  layers:[{ id:'bg', type:'background', paint:{ 'background-color':'#071019' } }] };",
            ),
        ],
    ),
    # --- B5: Heatmap-Quelle --------------------------------------------------
    (
        "R6M6-heat-quelle",
        "Heatmap nutzt wieder die geclusterte Quelle 'quakes'",
        "TestB5HeatmapEntkoppelt",
        [
            (
                "  L('quake-heat', { id:'quake-heat', type:'heatmap', source:'quakes-heat', layout:{visibility:'none'},",
                "  L('quake-heat', { id:'quake-heat', type:'heatmap', source:'quakes', layout:{visibility:'none'},",
            ),
        ],
    ),
    (
        "R6M7-heat-setdata",
        "applyFilters() fuellt die Heatmap-Quelle nicht mehr",
        "TestB5HeatmapEntkoppelt",
        [
            (
                "  const heatSrc = (typeof map !== 'undefined' && map && typeof map.getSource === 'function') ? map.getSource('quakes-heat') : null;\n"
                "  if (heatSrc && typeof heatSrc.setData === 'function') heatSrc.setData(quakeFC(state.filtered));",
                "  // Heatmap-Quelle wird nicht mehr befuellt",
            ),
        ],
    ),
    # --- B6: unbekannte Werte -------------------------------------------------
    (
        "R6M8-filter-mag-known",
        "filterQuakes() behandelt unbekannte Magnitude wieder als 0",
        "TestB6UnbekannteWerte",
        [
            (
                "    const magOk = q.magKnown ? (q.mag >= f.minMag) : (f.minMag <= 0);\n"
                "    const depthOk = q.depthKnown ? (q.depth >= f.dMin && q.depth < f.dMax) : depthAll;",
                "    const magOk = q.mag >= f.minMag;\n"
                "    const depthOk = q.depth >= f.dMin && q.depth < f.dMax;",
            ),
        ],
    ),
    (
        "R6M9-hist-unbekannt",
        "Histogramm zaehlt unbekannte Magnitude wieder im M<1-Bin",
        "TestB6UnbekannteWerte",
        [
            (
                "    if(!q.magKnown){ unbekannt++; continue; }\n"
                "    const b=Math.min(8, Math.max(0, Math.floor(q.mag))); bins[b]++;",
                "    const b=Math.min(8, Math.max(0, Math.floor(q.mag))); bins[b]++;",
            ),
        ],
    ),
    (
        "R6M10-kreis-farbe",
        "Kreis-Farbe nutzt wieder DEPTH_EXPR ohne depthKnown-Fallback",
        "TestB6UnbekannteWerte",
        [
            (
                "      'circle-color':['case',['==',['to-boolean',['get','depthKnown']],true],DEPTH_EXPR,'#64748b'], 'circle-opacity':0.88,",
                "      'circle-color':DEPTH_EXPR, 'circle-opacity':0.88,",
            ),
        ],
    ),
    # --- B7: Cache-Alter ------------------------------------------------------
    (
        "R6M11-cache-alter",
        "fetchFeeds() nutzt den lokalen Cache wieder ohne Alterspruefung",
        "TestB7ServerCacheAlter",
        [
            (
                "      const genMs = Number(local.generated_epoch_ms) || Date.parse(local.generated || '') || 0;\n"
                "      const ageMs = genMs ? (Date.now()-genMs) : Infinity;\n"
                "      const fresh = (ageMs <= CACHE_MAX_AGE_MS);\n"
                "      const feats = local.features.map(mapFeedFeature);\n"
                "      if (fresh){\n"
                "        out.push(...feats); ok=3;\n"
                "        if (local.generated) window.__feedGenerated = local.generated;\n"
                "      } else {\n"
                "        cacheMeta = { feats:feats, generated:genMs, stale:true };\n"
                "      }",
                "      const feats = local.features.map(mapFeedFeature);\n"
                "      out.push(...feats); ok=3;\n"
                "      if (local.generated) window.__feedGenerated = local.generated;",
            ),
        ],
    ),
]

KAPUTT = (
    "NameError",
    "SyntaxError",
    "AttributeError",
    "TypeError",
    "IndentationError",
    "ReferenceError",
    "KeyError",
)


def md5(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def js_syntax_ok(index_path: str) -> bool:
    """Prueft den Anwendungscode-Block (der mit escapeHtml), nicht den MapLibre-Block."""
    with open(index_path, "r", encoding="utf-8") as f:
        html = f.read()
    bloecke = re.findall(r"<script>(.*?)</script>", html, re.S)
    kandidaten = [b for b in bloecke if "escapeHtml" in b]
    if not kandidaten:
        return False
    app = max(kandidaten, key=len)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
        tf.write(app)
        js_path = tf.name
    try:
        proc = subprocess.run(["node", "--check", js_path], capture_output=True, text=True, timeout=60)
        return proc.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return True
    finally:
        os.unlink(js_path)


def main() -> int:
    with open(INDEX, "r", encoding="utf-8") as f:
        original = f.read()
    orig_md5 = md5(INDEX)

    backup = os.path.join(tempfile.mkdtemp(prefix="mutation_r6_"), "index.html")
    shutil.copy2(INDEX, backup)

    rot = gruen = skip = kaputt = 0
    zeilen = []

    try:
        for mid, beschreibung, klasse, ersetzungen in MUTATIONEN:
            mutiert = original
            problem = None
            for neu, alt in ersetzungen:
                n_neu = mutiert.count(neu)
                if n_neu != 1:
                    problem = f"Muster kommt {n_neu}x vor (nicht eindeutig): {neu[:70]!r}"
                    break
                mutiert = mutiert.replace(neu, alt)
            if problem:
                zeilen.append(f"SKIP  {mid}: {problem}")
                skip += 1
                continue

            with open(INDEX, "w", encoding="utf-8") as f:
                f.write(mutiert)
            if md5(INDEX) == orig_md5:
                zeilen.append(f"SKIP  {mid}: Datei unveraendert nach Mutation")
                skip += 1
                continue
            if not js_syntax_ok(INDEX):
                zeilen.append(f"SKIP  {mid}: Mutation erzeugt JS-Syntaxfehler - kein Beweis")
                skip += 1
                continue

            try:
                proc = subprocess.run(
                    [PYTEST, "-m", "pytest", "-q", "tests/test_round6.py", "-k", klasse],
                    cwd=REPO,
                    capture_output=True,
                    text=True,
                    timeout=600,
                )
                ausgabe = proc.stdout + proc.stderr
            except subprocess.TimeoutExpired:
                zeilen.append(f"FEHL  {mid}: Testlauf-Timeout")
                kaputt += 1
                continue
            finally:
                if md5(INDEX) != orig_md5:
                    shutil.copy2(backup, INDEX)

            if proc.returncode == 0:
                zeilen.append(f"GRUEN {mid}: Tests bleiben gruen -> KEIN Beweis ({beschreibung})")
                gruen += 1
                continue
            if "AssertionError" not in ausgabe:
                gefunden = [m for m in KAPUTT if m in ausgabe]
                zeilen.append(
                    f"KAPUTT {mid}: kein AssertionError"
                    + (f" ({','.join(gefunden)})" if gefunden else "")
                    + " - Assertion nie erreicht"
                )
                kaputt += 1
                continue
            zeilen.append(f"ROT   {mid}: {beschreibung}")
            rot += 1
    finally:
        shutil.copy2(backup, INDEX)

    print("\n".join(zeilen))
    print()
    print(f"MUTATIONEN ROT: {rot} | GRUEN (ohne Beweis): {gruen} | KAPUTT: {kaputt} | SKIP: {skip}")
    print(f"index.html md5 nach Restore: {md5(INDEX)} (erwartet {orig_md5})")
    return 0 if (gruen == 0 and kaputt == 0 and skip == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
