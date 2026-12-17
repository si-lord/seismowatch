#!/usr/bin/env python3
"""Live-Verifikation SeismoWatch Runde 2 (Chromium, gegen CT 11119:8086).

Prueft die Anwendung im echten Browser. Der CSV-Test prueft bewusst die
DATENZEILE (Zeile 1), nicht den Header: Formel-Injektion landet in den
Datenfeldern und muss dort mit einem fuehrenden Apostroph entschaerft sein.
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

URL = os.environ.get("SEISMOWATCH_URL", "http://192.168.11.119:8086/")


def main() -> int:
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"])
        page = b.new_page()
        fehler = []
        page.on("pageerror", lambda e: fehler.append(str(e)))
        page.goto(URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(6000)

        out = {"js_fehler": fehler[:6]}
        out["stunden_buttons"] = page.eval_on_selector_all(
            "[data-hours]", "els => els.map(e => e.getAttribute('data-hours'))")
        out["aktiver_chip"] = page.eval_on_selector_all(
            ".chip.active", "els => els.map(e => e.getAttribute('data-hours'))")
        out["zeilen_24h"] = page.eval_on_selector_all("#quakeTableBody tr", "els => els.length")

        if "0" in out["stunden_buttons"]:
            page.click('[data-hours="0"]')
            page.wait_for_timeout(500)
            out["zeilen_alle"] = page.eval_on_selector_all("#quakeTableBody tr", "els => els.length")
            out["aktiver_chip_nach_alle"] = page.eval_on_selector_all(
                ".chip.active", "els => els.map(e => e.getAttribute('data-hours'))")

        if "24" in out["stunden_buttons"]:
            page.click('[data-hours="24"]')
            page.wait_for_timeout(500)
            out["zeilen_zurueck_24h"] = page.eval_on_selector_all("#quakeTableBody tr", "els => els.length")

        out["refnow_delta"] = page.evaluate(
            "() => Math.round((Date.now() - (window.state?.refNow || 0))/1000)")

        out["csv_datenzeile"] = page.evaluate("""() => {
            try {
                const csv = buildCsv([{id:'x1', time:Date.now(), mag:3.5, magKnown:true,
                    depth:10, depthKnown:true, lat:46.5, lon:11.0,
                    place:'=cmd|calc!A1', net:'OE', tsu:false, alert:'', url:'https://x.org'}]);
                const zeilen = csv.split('\\n');
                return {
                    header: zeilen[0],
                    datenzeile: zeilen[1] || '',
                    entschaerft: (zeilen[1] || '').includes("'=cmd"),
                    rohe_formel: (zeilen[1] || '').split(';').some(f => f.startsWith('=cmd'))
                };
            } catch(e) { return {fehler: String(e)}; }
        }""")
        b.close()

    csv_d = out["csv_datenzeile"]
    csv_ok = bool(csv_d.get("entschaerft")) and not bool(csv_d.get("rohe_formel"))

    pruefungen = [
        ("KEINE JS-Fehler", not out.get("js_fehler")),
        ("6-Std-Button vorhanden", "6" in out.get("stunden_buttons", [])),
        ("Alle-Button vorhanden", "0" in out.get("stunden_buttons", [])),
        ("24 Std ist aktiver Chip", out.get("aktiver_chip") == ["24"]),
        ("Tabelle zeigt Zeilen", out.get("zeilen_24h", 0) > 0),
        ("'Alle' liefert mehr Zeilen", out.get("zeilen_alle", 0) >= out.get("zeilen_24h", 0)),
        ("Aktiv-Chip wechselt auf 'Alle'", out.get("aktiver_chip_nach_alle") == ["0"]),
        ("Zurueck auf 24 h funktioniert", out.get("zeilen_zurueck_24h") == out.get("zeilen_24h")),
        ("refNow = echte Uhrzeit (Delta < 120 s)", 0 <= out.get("refnow_delta", 999) < 120),
        ("CSV-Datenzeile: Formel entschaerft ('=cmd)", csv_ok),
    ]

    print(json.dumps(out, ensure_ascii=False, indent=1))
    print("=" * 70)
    best = 0
    for name, ok in pruefungen:
        print(f"  {'BESTANDEN' if ok else 'FEHLER    '}  {name}")
        best += 1 if ok else 0
    print("=" * 70)
    print(f"{best}/{len(pruefungen)} Pruefungen bestanden")
    return 0 if best == len(pruefungen) else 1


if __name__ == "__main__":
    sys.exit(main())
