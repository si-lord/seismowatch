"""Live-Verifikation SeismoWatch (CT 11119:8086) - Browser-Check von CT 11133.

Prueft Verhalten, nicht Quelltext. Laeuft mit dem Playwright-venv auf .133
gegen die LIVE-Adresse .119.
"""
import json
import sys

from playwright.sync_api import sync_playwright

URL = "http://192.168.11.119:8086/"
ERGEBNISSE = []


def pruefe(name, bedingung, detail=""):
    ERGEBNISSE.append((name, bool(bedingung), detail))


with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    js_fehler = []
    seitenfehler = []
    page.on("pageerror", lambda e: js_fehler.append(str(e)))
    page.on("console", lambda m: seitenfehler.append(m.text) if m.type == "error" else None)

    resp = page.goto(URL, wait_until="load", timeout=60000)
    page.wait_for_timeout(4000)

    pruefe("HTTP 200", resp.status == 200, f"status={resp.status}")

    # 1 - App-Code geladen (Funktionen vorhanden)
    fns = page.evaluate(
        "() => ({escapeHtml: typeof escapeHtml, safeUrl: typeof safeUrl,"
        " tlSetRange: typeof tlSetRange, applyFilters: typeof applyFilters,"
        " quakePopupHTML: typeof quakePopupHTML})"
    )
    pruefe(
        "App-Funktionen geladen",
        all(v == "function" for v in fns.values()),
        json.dumps(fns),
    )

    # 2 - keine JS-Fehler beim Laden
    pruefe("0 JS-Fehler beim Laden", not js_fehler, "; ".join(js_fehler)[:300])

    # 3 - safeUrl haertet Attribut-Injektion
    safe = page.evaluate(
        "() => { const s = safeUrl('https://x.com/\"><img src=x onerror=alert(1)>');"
        " return {s: s, quote: s.includes('\"')}; }"
    )
    pruefe("safeUrl ohne rohe Quotes", safe["quote"] is False, str(safe)[:200])

    # 4 - Popup href: keine Attribut-Injektion im DOM
    inj = page.evaluate(
        """() => {
          const q = {id:'xsslive', time:Date.now(), lat:10, lon:20, place:'Ort',
            mag:4.2, magKnown:true, depth:10, depthKnown:true, tsu:0, net:'us',
            url:'https://x.com/"><img src=x onerror=alert(1)>', alert:'', swarm:-1};
          const div = document.createElement('div');
          div.innerHTML = quakePopupHTML(q);
          const a = div.querySelector('a.btn.primary');
          return {imgs: div.querySelectorAll('img').length,
                  onerror: div.querySelectorAll('[onerror]').length,
                  href: a ? a.getAttribute('href') : null};
        }"""
    )
    pruefe(
        "Popup: keine Injektion",
        inj["imgs"] == 0 and inj["onerror"] == 0 and inj["href"] and '"' not in inj["href"],
        str(inj)[:250],
    )

    # 5 - unbekannte Tiefe/Energie ehrlich
    unbek = page.evaluate(
        """() => {
          const q = {id:'unbek', time:Date.now(), lat:10, lon:20, place:'Ort',
            mag:0, magKnown:false, depth:0, depthKnown:false, tsu:0, net:'us',
            url:'https://e', alert:'', swarm:-1};
          const div = document.createElement('div');
          div.innerHTML = quakePopupHTML(q);
          const spans = [...div.querySelectorAll('.pop-grid .v')].map(s => s.textContent);
          const tiefe = spans.find(t => t === 'unbekannt' || /km/.test(t));
          const energie = spans.find(t => /TNT/.test(t) || t === 'unbekannt');
          return {tiefe: tiefe, energie: energie, spans: spans};
        }"""
    )
    pruefe(
        "Popup: unbekannte Tiefe ohne 'km'",
        unbek["tiefe"] == "unbekannt",
        str(unbek)[:250],
    )
    pruefe(
        "Popup: unbekannte Energie ohne '0,0 t'",
        unbek["energie"] == "unbekannt",
        str(unbek)[:250],
    )

    # 6 - tlSetRange nutzt im Offline-Modus die Snapshot-Basis
    tl = page.evaluate(
        """() => {
          const snap = Date.now() - 5*86400e3;
          state.offline = true;
          state.snapshotRef = snap;
          tlSetRange();
          const sl = document.querySelector('#tlSlider');
          return {snap: snap, max: Number(sl.max), min: Number(sl.min),
                  value: Number(sl.value), cursor: state.timeline.cursor};
        }"""
    )
    pruefe(
        "Timeline: Offline-Basis = Snapshot",
        tl["max"] == tl["snap"] and tl["cursor"] == tl["snap"],
        str(tl)[:250],
    )
    # Zustand zuruecksetzen
    page.evaluate(
        "() => { state.offline = false; state.snapshotRef = null; tlSetRange(); }"
    )

    # 7 - Tabellen-Klick mit alphanumerischer ID oeffnet Popup
    klick = page.evaluate(
        """() => {
          const q = {id:'aka2026yylykr', time:Date.now(), lat:10, lon:20, place:'Test',
            mag:4.2, magKnown:true, depth:10, depthKnown:true, tsu:0, net:'us',
            url:'https://e', alert:'', swarm:-1};
          state.quakeIndex = new Map([[q.id, q]]);
          state.selectedQuakeId = null;
          window.__popupCalls = [];
          window.openQuakePopup = (qu, fly) => { window.__popupCalls.push({id:qu.id, fly:fly}); state.selectedQuakeId = qu.id; };
          const tb = document.querySelector('#quakeTableBody');
          tb.innerHTML = '<tr data-id="aka2026yylykr"><td>Test</td></tr>';
          tb.querySelector('tr').click();
          return {selected: state.selectedQuakeId, calls: window.__popupCalls.length};
        }"""
    )
    pruefe(
        "Tabellen-Klick mit alphanumerischer ID",
        klick["selected"] == "aka2026yylykr" and klick["calls"] == 1,
        str(klick)[:200],
    )

    # 8 - Keydown: Space auf fokussiertem Button wird nicht abgefangen
    key = page.evaluate(
        """() => {
          state.timeline.active = true;
          state.timeline.playing = false;
          window.__playCalls = [];
          window.startPlay = () => window.__playCalls.push('startPlay');
          window.stopPlay = () => window.__playCalls.push('stopPlay');
          const btn = document.createElement('button');
          btn.textContent = 'Test';
          document.body.appendChild(btn);
          btn.focus();
          const ev = new KeyboardEvent('keydown', {key:' ', bubbles:true, cancelable:true});
          const notPrevented = btn.dispatchEvent(ev);
          return {calls: window.__playCalls, notPrevented: notPrevented,
                  focused: document.activeElement === btn};
        }"""
    )
    pruefe(
        "Space auf Button: kein Play/Pause",
        key["calls"] == [] and key["notPrevented"] is True,
        str(key)[:200],
    )
    page.evaluate("() => { state.timeline.active = false; }")

    # 9 - echte Datenansicht: Tabelle hat Zeilen
    rows = page.evaluate("() => document.querySelectorAll('#quakeTableBody tr').length")
    pruefe("Tabelle hat Zeilen", rows > 0, f"rows={rows}")

    # 10 - keine Konsolen-Fehler
    pruefe("0 Konsolen-Fehler", not seitenfehler, "; ".join(seitenfehler)[:300])

    browser.close()

print()
bestanden = sum(1 for _, ok, _ in ERGEBNISSE if ok)
for name, ok, detail in ERGEBNISSE:
    print(f"{'OK  ' if ok else 'FEHL'} {name}" + (f"  [{detail}]" if not ok and detail else ""))
print()
print(f"Live-Verifikation: {bestanden}/{len(ERGEBNISSE)} bestanden")
sys.exit(0 if bestanden == len(ERGEBNISSE) else 1)
