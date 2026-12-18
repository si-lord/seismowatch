#!/usr/bin/env python3
"""Mutationstest Runde 5 (SeismoWatch).

Nimmt die 4 Fixes aus Runde 5 zurueck und prueft, ob die passenden Tests
ROT werden. Restore per Datei-Kopie im finally-Block, md5-Pruefung vor/nach
jeder Mutation. Mutations mit JS-Syntaxfehler sind Skips (kein Beweis).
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

MUTATIONEN = [
    (
        "R5M1-tlSetRange-offline",
        "tlSetRange() nutzt im Offline-Modus nicht den Snapshot-Stand",
        "TestRunde5",
        [
            (
                "  const max = (state.offline && state.snapshotRef) ? state.snapshotRef : Date.now();\n"
                "  const min = max-7*86400e3;",
                "  const max = Date.now(), min = max-7*86400e3;",
            ),
        ],
    ),
    (
        "R5M2-liste-tiefe-km",
        "Liste haengt bei unbekannter Tiefe wieder 'km' an",
        "TestRunde5",
        [
            (
                "<td class=\"dcell\">${q.depthKnown ? NF1.format(q.depth)+' km' : 'unbekannt'}</td>",
                "<td class=\"dcell\">${q.depthKnown ? NF1.format(q.depth) : 'unbekannt'} km</td>",
            ),
        ],
    ),
    (
        "R5M3-popup-tiefe-farbe",
        "Popup nutzt bei unbekannter Tiefe wieder colorForDepth(q.depth)",
        "TestRunde5",
        [
            (
                "style=\"color:${q.depthKnown ? colorForDepth(q.depth) : 'var(--muted)'}\">${q.depthKnown ? NF1.format(q.depth)+' km' : 'unbekannt'}</span>",
                "style=\"color:${colorForDepth(q.depth)}\">${q.depthKnown ? NF1.format(q.depth) : 'unbekannt'} km</span>",
            ),
        ],
    ),
    (
        "R5M4-popup-energie",
        "Popup zeigt bei unbekannter Magnitude wieder '0,0 t TNT'",
        "TestRunde5",
        [
            (
                "<span class=\"v\">${q.magKnown ? fmtEnergy(energyTNT(q.mag, q.magKnown))+' TNT' : 'unbekannt'}</span>",
                "<span class=\"v\">${fmtEnergy(energyTNT(q.mag, q.magKnown))} TNT</span>",
            ),
        ],
    ),
    (
        "R5M5-keydown-button",
        "keydown-Handler faengt Space wieder auf Buttons ab",
        "TestRunde5",
        [
            (
                "if(e.target.matches('input,select,textarea,button,a,[role=\"button\"]')) return;",
                "if(e.target.matches('input,select,textarea')) return;",
            ),
        ],
    ),
    (
        "R5M6-online-recovery",
        "Online-Handler stellt nach Offline-Fallback nicht wieder her",
        "TestRunde5",
        [
            (
                "  if (state.offlineStyle){\n"
                "    const target = (state.style === 'offline') ? 'dark' : state.style;\n"
                "    toast('\U0001f4e1 Verbindung wiederhergestellt – lade Live-Karte …','',3000);\n"
                "    applyStyle(target);\n"
                "  }",
                "  if (state.offlineStyle && state.style!=='offline'){ toast('\U0001f4e1 Verbindung wiederhergestellt – lade Live-Karte …','',3000); applyStyle('dark'); }",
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

    backup = os.path.join(tempfile.mkdtemp(prefix="mutation_r5_"), "index.html")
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
                    [sys.executable, "-m", "pytest", "-q", "-x", "tests/test_round5.py", "-k", klasse],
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
