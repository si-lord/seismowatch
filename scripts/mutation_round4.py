#!/usr/bin/env python3
"""Mutationstest Runde 4 (SeismoWatch, Single-File-App).

Nimmt jeden Fix aus dem Arbeitsbaum zurueck und prueft, ob der passende
Test ROT wird. Restore immer per Datei-Kopie im finally-Block, mit
md5-Pruefung vor/nach der Mutation (fremder Schreiber -> Abbruch).

Eine Mutation kann mehrere Ersetzungen enthalten (Liste von (neu, alt)).
Das ist noetig, wenn zwei Schutzschichten jeweils allein nicht beobachtbar
sind, aber ihre Kombination sichtbar wird (Defense in Depth).

Aufruf (als silord, im Repo):
    python3 scripts/mutation_round4.py
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(REPO, "index.html")

ERST = (
    "  return (EMBED.quakes||[]).map(a=>{\n"
    "    const magKnown = a[5]!=null && a[5]!=='' && Number.isFinite(+a[5]);\n"
    "    const depthKnown = a[6]!=null && a[6]!=='' && Number.isFinite(+a[6]);\n"
    "    return { id:a[0], time:a[1], lat:a[2], lon:a[3], place:a[4],\n"
    "      mag:(magKnown?+a[5]:0), magKnown, depth:(depthKnown?+a[6]:0), depthKnown,\n"
    "      tsu:a[7], net:a[8], url:a[9], alert:a[10], swarm:-1 };\n"
    "  });"
)
ALT_ERST = (
    "  return (EMBED.quakes||[]).map(a=>({ id:a[0], time:a[1], lat:a[2], lon:a[3], place:a[4], mag:a[5],\n"
    "    depth:a[6], tsu:a[7], net:a[8], url:a[9], alert:a[10], swarm:-1 }));"
)

MUTATIONEN = [
    (
        "M1-safeUrl-href",
        "safeUrl() gibt rohe URL statt parsed.href zurueck",
        "TestS1SafeUrl",
        [
            (
                "    if(parsed.protocol==='https:'||parsed.protocol==='http:') return parsed.href;",
                "    if(parsed.protocol==='https:'||parsed.protocol==='http:') return url;",
            ),
        ],
    ),
    (
        "M2-safeUrl+popup-escape (Defense in Depth)",
        "beide Schutzschichten (safeUrl-Normalisierung UND href-Escape) zurueckgenommen",
        "TestS1SafeUrl",
        [
            (
                "    if(parsed.protocol==='https:'||parsed.protocol==='http:') return parsed.href;",
                "    if(parsed.protocol==='https:'||parsed.protocol==='http:') return url;",
            ),
            (
                '<a class="btn primary" href="${escapeHtml(safeUrl(q.url))}" target="_blank" rel="noopener">',
                '<a class="btn primary" href="${safeUrl(q.url)}" target="_blank" rel="noopener">',
            ),
        ],
    ),
    (
        "M3-embedded-flags",
        "embeddedQuakes() befuellt magKnown/depthKnown nicht mehr",
        "TestD1OfflineSnapshotFlags",
        [(ERST, ALT_ERST)],
    ),
    (
        "M4-fokus-number",
        "Popup-Fokus erzwingt die ID wieder per Number()",
        "TestK1AlphanumerischeIds",
        [
            (
                "  if(b){\n"
                "    const id=b.dataset.focus;\n"
                "    const q=state.quakeIndex.get(id) || state.quakeIndex.get(Number(id));\n"
                "    if(q) map.flyTo({center:[q.lon,q.lat], zoom:6.5, pitch: state.projection==='globe'?60:35, duration:motionDuration(1400)});\n"
                "  }",
                "  if(b){ const q=state.quakeIndex.get(Number(b.dataset.focus)); if(q) map.flyTo({center:[q.lon,q.lat], zoom:6.5, pitch: state.projection==='globe'?60:35, duration:motionDuration(1400)}); }",
            ),
        ],
    ),
    (
        "M5-tabelle-number",
        "Tabellen-Klick erzwingt die ID wieder per Number()",
        "TestK1AlphanumerischeIds",
        [
            (
                "    const id=tr.dataset.id;\n"
                "    const q=state.quakeIndex.get(id) || state.quakeIndex.get(Number(id));\n"
                "    if(q) openQuakePopup(q,true);",
                "    const q=state.quakeIndex.get(Number(tr.dataset.id)); if(q) openQuakePopup(q,true);",
            ),
        ],
    ),
    (
        "M6-kpi-timeline",
        "renderKPIs() nutzt den Timeline-Cursor nicht mehr",
        "TestZ1TimelineKpis",
        [
            (
                "  const now = state.timeline.active\n"
                "    ? state.timeline.cursor\n"
                "    : ((state.offline && state.snapshotRef) ? state.snapshotRef : state.refNow);\n"
                "  const d24 = now-86400e3, d7 = now-7*86400e3;\n"
                "  const last24 = state.quakes.filter(q=>q.time>=d24 && q.time<=now);\n"
                "  const last7  = state.quakes.filter(q=>q.time>=d7  && q.time<=now);",
                "  const now = (state.offline && state.snapshotRef) ? state.snapshotRef : state.refNow;\n"
                "  const d24 = now-86400e3, d7 = now-7*86400e3;\n"
                "  const last24 = state.quakes.filter(q=>q.time>=d24);\n"
                "  const last7  = state.quakes.filter(q=>q.time>=d7);",
            ),
        ],
    ),
    (
        "M7-chips-timeline",
        "updateChips() nutzt den Timeline-Cursor nicht mehr",
        "TestZ1TimelineKpis",
        [
            (
                "  const now = state.timeline.active\n"
                "    ? state.timeline.cursor\n"
                "    : ((state.offline && state.snapshotRef) ? state.snapshotRef : state.refNow);\n"
                "  const d24 = now-86400e3;",
                "  const now = (state.offline && state.snapshotRef) ? state.snapshotRef : state.refNow;\n"
                "  const d24 = now-86400e3;",
            ),
        ],
    ),
    (
        "M8-vulkan-liste-escape",
        "Vulkanliste escaped Namen/Land/Typ nicht mehr",
        "TestS2VulkanPlattenEscaping",
        [
            (
                "        <div class=\"lc-t\">${escapeHtml(flagEmoji(v.cc))} ${escapeHtml(v.name)}</div>\n"
                "        <div class=\"lc-s\">${escapeHtml(v.country)} \u00b7 ${escapeHtml(v.type||'Vulkan')} \u00b7 letzter Ausbruch: ${escapeHtml(last)}</div>",
                "        <div class=\"lc-t\">${flagEmoji(v.cc)} ${v.name}</div>\n"
                "        <div class=\"lc-s\">${v.country} \u00b7 ${v.type||'Vulkan'} \u00b7 letzter Ausbruch: ${last}</div>",
            ),
        ],
    ),
    (
        "M9-vulkan-popup-escape",
        "Vulkan-Popup escaped Namen/Land nicht mehr",
        "TestS2VulkanPlattenEscaping",
        [
            (
                "        <div class=\"pop-place\">${escapeHtml(flagEmoji(v.cc))} ${escapeHtml(v.name)}</div>\n"
                "        <div class=\"pop-time\">${escapeHtml(v.country)} \u00b7 ${escapeHtml(v.cont||'')}</div>",
                "        <div class=\"pop-place\">${flagEmoji(v.cc)} ${v.name}</div>\n"
                "        <div class=\"pop-time\">${v.country} \u00b7 ${v.cont||''}</div>",
            ),
        ],
    ),
    (
        "M10-platten-escape",
        "Plattenliste escaped Code/Name nicht mehr",
        "TestS2VulkanPlattenEscaping",
        [
            (
                "    return `<div class=\"listcard\" data-plate=\"${escapeHtml(f.properties.code)}\" data-bb='${JSON.stringify(bb)}'>",
                "    return `<div class=\"listcard\" data-plate=\"${f.properties.code}\" data-bb='${JSON.stringify(bb)}'>",
            ),
        ],
    ),
]

# Fehlschlagarten, die KEIN Beweis sind: der Test hat die Assertion nie erreicht.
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
    """Prueft, ob der Anwendungscode-Block syntaktisch gueltiges JS ist.

    Eine Mutation mit Syntaxfehler erzeugt einen ReferenceError/SyntaxError im
    Test - der Test ist dann kaputt, nicht der Fix. Solche Mutationen sind
    Skips, keine Treffer.
    """
    import re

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
        proc = subprocess.run(
            ["node", "--check", js_path],
            capture_output=True,
            text=True,
            timeout=60,
        )
        return proc.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return True  # node fehlt -> keine Vorpruefung, nicht skippen
    finally:
        os.unlink(js_path)


def main() -> int:
    with open(INDEX, "r", encoding="utf-8") as f:
        original = f.read()
    orig_md5 = md5(INDEX)

    backup = os.path.join(tempfile.mkdtemp(prefix="mutation_r4_"), "index.html")
    shutil.copy2(INDEX, backup)

    rot = 0
    gruen = 0
    skip = 0
    kaputt = 0
    zeilen = []

    try:
        for mid, beschreibung, klasse, ersetzungen in MUTATIONEN:
            mutiert = original
            problem = None
            for neu, alt in ersetzungen:
                n_neu = mutiert.count(neu)
                if n_neu != 1:
                    problem = f"Muster kommt {n_neu}x vor (nicht eindeutig): {neu[:60]!r}"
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
                    [
                        sys.executable,
                        "-m",
                        "pytest",
                        "-q",
                        "-x",
                        "tests/test_round4.py",
                        "-k",
                        klasse,
                    ],
                    cwd=REPO,
                    capture_output=True,
                    text=True,
                    timeout=420,
                )
                ausgabe = proc.stdout + proc.stderr
            except subprocess.TimeoutExpired:
                zeilen.append(f"FEHL  {mid}: Testlauf-Timeout")
                kaputt += 1
                continue
            finally:
                # Restore per Datei-Kopie - NIE git checkout (fremde Arbeit!).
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
