"""Wendet die vier Fixes aus Runde 5 idempotent auf index.html an.

Jede alte Stelle muss EXAKT EINMAL vorkommen; sonst bricht das Skript
ohne zu schreiben ab.
"""

import sys
from pathlib import Path

INDEX = Path(__file__).resolve().parent.parent / "index.html"

ERSETZUNGEN = [
    (
        "FIX 1 - tlSetRange Snapshot-Basis",
        """function tlSetRange(){
  const max=Date.now(), min=max-7*86400e3;
  const sl=$('#tlSlider'); sl.min=min; sl.max=max; sl.step=3600e3;""",
        """function tlSetRange(){
  const max = (state.offline && state.snapshotRef) ? state.snapshotRef : Date.now();
  const min = max-7*86400e3;
  const sl=$('#tlSlider'); sl.min=min; sl.max=max; sl.step=3600e3;""",
    ),
    (
        "FIX 1 - setTimeline Slider-Wert aus Basis",
        """  if(active){ tlSetRange(); state.timeline.cursor=Number($('#tlSlider').value); }""",
        """  if(active){
    tlSetRange();
    $('#tlSlider').value = Number($('#tlSlider').max);
    state.timeline.cursor=Number($('#tlSlider').value);
  }""",
    ),
    (
        "FIX 2 - renderList unbekannte Tiefe",
        """      <td class="dcell">${q.depthKnown ? NF1.format(q.depth) : 'unbekannt'} km</td></tr>`;""",
        """      <td class="dcell">${q.depthKnown ? NF1.format(q.depth)+' km' : 'unbekannt'}</td></tr>`;""",
    ),
    (
        "FIX 2 - Popup Tiefe",
        """      <span class="k">Tiefe (Hypozentrum)</span><span class="v" style="color:${colorForDepth(q.depth)}">${q.depthKnown ? NF1.format(q.depth) : 'unbekannt'} km</span>""",
        """      <span class="k">Tiefe (Hypozentrum)</span><span class="v" style="color:${q.depthKnown ? colorForDepth(q.depth) : 'var(--muted)'}">${q.depthKnown ? NF1.format(q.depth)+' km' : 'unbekannt'}</span>""",
    ),
    (
        "FIX 2 - Popup Energie",
        """      <span class="k">Energie (GR)</span><span class="v">${fmtEnergy(energyTNT(q.mag, q.magKnown))} TNT</span>""",
        """      <span class="k">Energie (GR)</span><span class="v">${q.magKnown ? fmtEnergy(energyTNT(q.mag, q.magKnown))+' TNT' : 'unbekannt'}</span>""",
    ),
    (
        "FIX 3 - keydown Button/Link-Ausnahme",
        """    if(e.target.matches('input,select,textarea')) return;""",
        """    if(e.target.matches('input,select,textarea,button,a,[role="button"]')) return;""",
    ),
    (
        "FIX 4 - online Handler Offline-Recovery",
        """window.addEventListener('online', ()=>{
  if (state.offlineStyle && state.style!=='offline'){ toast('📡 Verbindung wiederhergestellt – lade Live-Karte …','',3000); applyStyle('dark'); }
});""",
        """window.addEventListener('online', ()=>{
  if (state.offlineStyle){
    const target = (state.style === 'offline') ? 'dark' : state.style;
    toast('📡 Verbindung wiederhergestellt – lade Live-Karte …','',3000);
    applyStyle(target);
  }
});""",
    ),
]


def main() -> int:
    html = INDEX.read_text(encoding="utf-8")
    fehler = []
    for name, alt, _ in ERSETZUNGEN:
        anzahl = html.count(alt)
        if anzahl != 1:
            fehler.append(f"{name}: alte Stelle {anzahl}x gefunden (erwartet 1)")
    if fehler:
        for f in fehler:
            print("ABBRUCH:", f, file=sys.stderr)
        return 1

    neu = html
    for name, alt, ersatz in ERSETZUNGEN:
        neu = neu.replace(alt, ersatz, 1)
        print("OK:", name)

    INDEX.write_text(neu, encoding="utf-8")
    print(f"index.html geschrieben ({len(neu)} Zeichen)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
