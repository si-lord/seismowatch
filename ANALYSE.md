# SeismoWatch — Analysebericht

**Datei:** `/home/silord/projects/seismowatch/index.html`  
**Größe:** ~1,97 MB, Single-File-Web-App  
**Kontext:** Statisch geliefert via `python3 -m http.server 8086`, User silord  
**Zielgruppe:** Homelab-Monitor globale Erdbebentätigkeit  

---

## Legende

Jeder Befund ist markiert nach Schweregrad und Art:

- **[KRITISCH]** — Ernsthaftes Risiko für Funktion oder Sicherheit
- **[WICHTIG]** — Beeinträchtigt User Experience oder Datenqualität
- **[NEBEN]** — Kleiner Makel, geringe Auswirkung
- **[KOSMETISCH]** — Optisch/linguistisch, funktional unbedeutend

Jeder Befund gibt an, ob er **nachweislich** ein echtes Problem ist oder nur ein **Verdacht**. Unsichere Angaben werden mit `UNVERIFIZIERT` gekennzeichnet.

---

## 1. Funktionsverhalten und Datenaktualität

### [WICHTIG] Datei:Zeile 823 — Poll-Intervall von 90 Sekunden
Der Live-Refresh-Intervall beträgt `const REFRESH_MS = 90_000;` (90 Sekunden). Dies ist ein solider Wert für ein Echtzeit-Monitoring, nicht zu aggressiv, nicht zu langsam. Die Variable wird in `tickClock()` (Zeile 1693) verwendet, um den verbleibenden Countdown anzuzeigen (`$('#refreshSec')`) und `doRefresh()` aufzurufen, wenn die Zeit abläuft.

### [WICHTIG] Datei:Zeile 825 — Lokaler Fallback-Cache funktioniert ohne Internet
`const LOCAL_FEED = 'data/feeds.json';` — der serverseitige Cache (Cron alle 10 Min). Der Kommentar ausdrücklich: `funktioniert ohne Internet im Browser`. In `fetchFeeds()` (Zeile 1061) wird zuerst dieser lokale Cache geladen (mit 12s Timeout, Zeile 1065). Wenn der Cache vorhanden und Daten enthält, wird dieser verwendet — der Browser benötigt kein Internet. Das ist das primäre Offline-Mechanismus.

### [KRITISCH] Datei:Zeilen 1094-1105 — `loadEmbedded()` setzt `refNow` aus Snapshot-Zeit, nicht aus aktueller Zeit
```js
function loadEmbedded(){
  state.offline = true;
  mergeQuakes(embeddedQuakes());
  const newest = state.quakes.reduce((m,q)=>Math.max(m,q.time||0), 0);
  if (newest) state.refNow = newest + 1000;  // Zeile 1100
  ...
}
```
Wenn der Live-Betrieb fehlschlägt und auf den Demo-Snapshot gefallen wird, wird `state.refNow` aus dem **ältesten** im Embedded-Daten enthaltenen Erdbeben-Zeitstempel abgeleitet (Zeile 1099: `reduce` nimmt das Maximum). Da der Snapshot vom 13.12.2026 stammt, ist `refNow` auf diesen festen Zeitpunkt fixiert. Die Folge: Wenn die Filter auf `refNow` basieren (z.B. `last24 = state.quakes.filter(q=>q.time>=d24` in Zeile 1170), dann werden immer nur Erdbeben aus dem Snapshot-Zeitraum angezeigt — das wirkt für den Nutzer so, als seien keine aktuellen Daten da, selbst wenn gar keine neuen Daten eingetroffen sind.

### [WICHTIG] Datei:Zeile 1169 — KPIs rechnen mit `state.refNow`, nicht mit `Date.now()`
```js
function renderKPIs(){
  const now = state.refNow, d24 = now-86400e3, d7 = now-7*86400e3;
  const last24 = state.quakes.filter(q=>q.time>=d24);
  ...
}
```
Die Kennzahlen (KPIs: "letzte 24 Std.", "maximales Magnitude der letzten 7 Tage") nutzen `state.refNow` als Referenzzeitpunkt. Das ist konsistent mit dem Offline-Modus, führt aber im Live-Betrieb dazu, dass der Zeitfenster-Vergleich von der echten aktuellen Zeit abweicht — je nachdem, wie lange der Server schon läuft, kann die Diskrepanz mehrere Stunden betragen.

### [WICHTIG] Datei:Zeile 1701 — Minutentakt-Neuerfordernung alle 60 Sekunden
```js
if(++minuteCounter % 60 === 0){ renderList(); if(!state.timeline.playing && !state.timeline.active) tlSetRange(); }
```
Alle Minute (im `tickClock`-Loop) wird `renderList()` neu aufgerufen. Das ist ziemlich häufig für eine Tabellen-Renderung und kann zu sichtbarem Flackern oder Performance-Problemen geben, besonders wenn viele Marker vorhanden sind. Der Counter beginnt bei 0 und incrementiert pro Tick (ca. alle 1000ms). Das `debounce`-Pattern für `scheduleFilters` (Zeile 1138, 120ms) ist hier nicht angewendet.

### [NEBEN] Datei:Zeile 1081 — `if(!out.length) throw new Error('Alle Feeds leer')`
Wenn alle USGS-Feeds leer sind und kein lokaler Cache verfügbar, wird eine Exception geworfen. In `doRefresh()` (Zeile 1652) wird diese in einem try/catch gefangen (Zeile 1655) und löst den Embedded-Fallback aus (Zeile 1666). Der harte Throw ist also nicht absturzrelevant, aber unnötig aggressiv — ein leeres Array würde das Ergebnis ebenfalls sein.

---

## 2. Datenqualität und Ehrlichkeit der Anzeige

### [WICHTIG] Datei:Zeile 1029 — `mapFeedFeature()`: unbekannte Magnitude wird zu 0 normiert
```js
return { id:f.id, time:p.time, lat:c[1], lon:c[0], place:p.place||'—', mag:(p.mag==null?0:+p.mag),
  depth:(c[2]==null?0:+c[2]), ... };
```
Fehlende Magnitude (`p.mag===null`) wird auf 0 gesetzt. Das führt dazu, dass Erdbeben unbekannter Stärke am unteren Ende des Diagramms auftauchen oder als M=0 dargestellt werden. In der Magnitude-Klasse-Funktion (Zeile 796) landet M=0 im Fach 0 (<1), was optisch in der ersten Histogramm-Spalte landet. Das ist technisch korrekt (0 ist "keine Magnitude bekannt"), aber optisch irreführend, als würden da echte M=0-Erdbeben auftreten.

### [WICHTIG] Datei:Zeile 1029 — unbekannte Tiefe wird zu 0 normiert
Ebenso: `depth:(c[2]==null?0:+c[2])`. Tiefe von 0 km ist geophysikalisch unsinnig (Erdbeben im Epizentrum). In der Farbausdrucks-Formel `DEPTH_EXPR` (Zeile 845) landet Tiefe 0 bei `#ff1744` (Rot — flach). Das verstärkt den Eindruck starker, flacher Erdbeben, wo eigentlich die Tiefe unbekannt ist.

### [WICHTIG] Datei:Zeilen 1183-1184 — `updateChips()` nutzt `Date.now()`, `renderKPIs()` nutzt `state.refNow` — Inconsistenz
```js
// Zeile 1183-1184: updateChips()
$('#chip24h').textContent = NF.format(state.quakes.filter(q=>q.time>=d24).length); // d24 = now-86400e3, now=Date.now()
// Zeile 1169: renderKPIs()
const now = state.refNow, d24 = now-86400e3;
```
Das ist ein schwerwiegender Logik-Fehler. Die "KPI-Karte" oben (links, mit `NF.format(last24.length)`) rechnet mit der Snapshot-/Server-Referenzzeit, während die "Chips" unten (rechts, `state.quakes.filter(q=>q.time>=d24).length` mit `Date.now()`) die echte aktuelle Zeit nehmen. Bei längerer Laufzeit können die beiden Zahlen massiv auseinandergehen (z.B. KPI zeigt 12 Erdbeben in 24h, Chip zeigt 24 — weil der Server seit 12 Stunden läuft). Der Nutzer verwirrt: "Warum zeigen die beiden Zähler unterschiedliche Zahlen?"

### [WICHTIG] Datei:Zeilen 783-789 — `relTime()` nutzt `Intl.RelativeTimeFormat`
```js
function relTime(ts){
  const s = (ts - Date.now())/1000, a = Math.abs(s);
  if (a < 3600)   return rtf.format(Math.round(s/60),   'minute');
  if (a < 86400)  return rtf.format(Math.round(s/3600), 'hour');
  if (a < 2592000)return rtf.format(Math.round(s/86400),'day');
  return rtf.format(Math.round(s/2592000),'month');
}
```
Die Funktion nutzt `window.Intl.RelativeTimeFormat` für relative Zeitangaben ("vor 5 Min.", "vor 2 Std."). Das ist in modernen Browsern unterstützt, aber:
- In sehr alten Browsern (IE) fällt diese Funktion zurück auf `[object Object]` oder Fehler.
- Die Formatierung hängt von der Browser-Languageinstellung ab — für die `de-DE`-Locale sollten deutsche Formate kommen, aber das ist nicht garantiert, wenn der Nutzer z.B. auf Englisch eingestellt ist.

### [NEBEN] Datei:Zeile 1159 — Relative Zeit in Tabellenzellen
```js
<td class="tcell" title="${fmtAbs(q.time)} · ${fmtUtc(q.time)}">${relTime(q.time)}</td>
```
Die Spalte "Relativzeit" zeigt `relTime(q.time)` an. Da `q.time` ein Unix-Timestamp in Millisekunden ist und `relTime` die Differenz zu `Date.now()` berechnet, zeigt dies "vor X Minuten" an — bezogen auf die **aktuelle Uhrzeit**, nicht auf den im Embedded-Snapshot fixierten Zeitpunkt. Das ist im Live-Betrieb OK, im Offline-Modus verwirrend.

### [KOSMETISCH] Datei:Zeile 1147 — Hartlimit CAP=600 für Tisch-Anzeige
```js
const CAP = 600;
const shown = list.slice(0, CAP);
```
Die Tabelle zeigt maximal 600 Erdbeben an (`shown = list.slice(0, CAP)`). Wenn mehr als 600 Erdbeben gefiltert werden, blendet die Meldung `zeige 600 von N ein` ein. Für ein Homelab-Monitoring ist das eher förderlich (Vermeidung einer überfüllten Tabelle), aber bei einem starken Erdbebenschwarm könnte man relevante Einträge verlieren. Es fehlt einePagination oder Infinite Scroll — aber für den Single-File-Kontext und die Zielgruppe ein akzeptables Kompromiss.

### [KOSMETISCH] Datei:Zeile 774-777 — `fmtAbs()` erzeugt doppelte Datumsangabe
```js
function fmtAbs(ts){ // absolute Zeitangabe (lokal)
  const d = new Date(ts);
  return d.toLocaleDateString('de-DE',{day:'2-digit',month:'2-digit',year:'numeric'}) + ' ' +
         d.toLocaleTimeString('de-DE',{hour:'2-digit',minute:'2-digit'}) + ' Uhr';
}
```
Diese Funktion wird in der Tabelle per `title`-Attribut verwendet (Zeile 1159: `title="${fmtAbs(q.time)} · ${fmtUtc(q.time)}"`). Der doppelte Zeitaufbau (Datum + Uhrzeit) im Tooltip ist etwas überfrachtet, aber für die Zielgruppe (Homelab-Monitor) ok.

---

## 3. Karten- und Interaktionsverhalten

### [WICHTIG] Datei:Zeilen 975-981 — `quake-circles` Radius-Formel wurde korrigiert
Ursprünglich war da eine verschachtelte Multiplikation `Magnitude × Zoom` enthalten (Kommentar: "die verschachtelte Multiplikation (Magnitude × Zoom) war ungültig"). Jetzt ist der Radius nur noch Magnitude-abhängig:
```js
'circle-radius':['interpolate',['linear'],['get','mag'],1,1.8,2,2.6,3,3.8,4,5.2,5,7.5,6,10.5,7,15,8,21,9,28],
```
Das ist eine **Verbesserung**: Die Kreise haben nun konsistente Größen unabhängig vom Zoomlevel. Früher hätten bei Zoom-out winzige Kreise oder bei Zoom-in riesige Kreise entstehen können. Die neue Formel ist der branchenübliche Standard für Beben-Karten.

### [WICHTIG] Datei:Zeilen 983-985 — Tiefensäulen nur im 3D-Modus und ab Magnitude 4,5
```js
L('quake-pillars', { id:'quake-pillars', type:'fill-extrusion', source:'pillars', layout:{visibility:'none'},
  paint:{ 'fill-extrusion-height':['get','h'], 'fill-extrusion-base':0, 'fill-extrusion-color':DEPTH_EXPR,
    'fill-extrusion-opacity':0.82 } });
```
Im `applyLayerSettings()` (Zeile 1018): `const pillarsOn = state.layers.pillars && state.projection==='globe';`. Das ist logisch korrekt — Tiefensäulen (3D-Extrusion) machen nur im Globus-Projektionsmodus Sinn. In 2D-Mercator-Projektion würden sie den Map verzerren. Der Kommentar in Zeile 1334 bestätigt: "Tiefensäulen nur für stärkere Beben (Performance) und im 3D-Modus".

### [KRITISCH] Datei:Zeilen 1318-1320 — Swarm-Marker nutzen `innerHTML` mit unbereinigtem Inhalt
```js
function updateSwarmMarkers(){
  ...
  state.swarms.forEach((s,i)=>{
    const el=document.createElement('div'); el.className='swarm-pulse-marker';
    el.innerHTML='<span class="ring"></span><span class="ring r2"></span><span class="core"></span><span class="lbl">'+pre+' '+s.count+' Beben · M '+NF1.format(s.maxMag)+'</span>';
    const mk=new maplibregl.Marker({element:el}).setLngLat([s.lon,s.lat]).addTo(map);
    ...
  });
}
```
Die `el.innerHTML` setzt den Zähler (`s.count`) und den Magnwert (`s.maxMag`) direkt als Text ein. Da `s.count` und `s.maxMag` aus den USGS-Daten kommen (nummatische Werte), ist hier keine direkte XSS-Gefahr durch HTML-Injektion gegeben. Aber: Wenn `s.count` oder `s.maxMag` unerwartete Typen haben (Strings mit HTML), könnte das zur Rendering-Problemen führen. Der Code vertraut darauf, dass die DBSCAN-Erkennung (`detectSwarms`, Zeile 1234) saubere Zahlen liefert. **Verdacht**: In der Praxis dürfte das kein Problem sein, da die Werte numerisch sind, aber die Verwendung von `innerHTML` anstelle von `textContent` ist im Prinzip immer vorsichtiger zu sehen.

### [WICHTIG] Datei:Zeilen 1133-1135 — Cluster-Filterung filtert nach Magnitude 4,5 + Performance-Slice
```js
const pillars = state.filtered.filter(q=>q.mag>=4.5).sort((a,b)=>b.mag-a.mag).slice(0,400).map(pillarGeometry);
```
Maximum 400 Pfeiler (Pillar) werden gezeichnet. Das ist eine notwendige Performance-Optimierung, da jeder Erdbeben einen 3D-Zylinder erhält. Aber: Die Auswahl nach `mag>=4.5` bedeutet, dass nur die stärksten Erdbeben Säulen bekommen. Schwärmere mit vielen kleinen Beben erhalten keine Säulen — was okay ist, aber die Grenze von 400 ist hart. Bei einem großem Schwarm mit 500+ Magnitude-4.5+ Erdbeben würden 100+ weggelassen.

### [NEBEN] Datei:Zeilen 1359 — `focusSwarm()`: Zoom abhängig von Projektion
```js
map.fitBounds([[s.lon-span,s.lat-span],[s.lon+span,s.lat+span]],{pitch: state.projection==='globe'?55:0, duration:1400});
```
Im 3D-Globe-Modus (`projection==='globe'`) wird mit `pitch:55` gefittet (neigter Blick), im 2D-Modus mit `pitch:0` (überkopfig). Das ist das erwartete Verhalten. Der `span` wird berechnet als `4 / (s.rKm*2/111)` — wobei `rKm` der Cluster-Radius ist und `111` km pro Grad Näherung. Rechnung stimmt im Großen und Ganzen.

### [WICHTIG] Datei:Zeilen 739 (MapLibre intern) — `prefersReducedMotion` wird von MapLibre selbst gehandhabt
Die eingebaute MapLibre GL JS 5.24.1 enthält ein `prefersReducedMotion`-Getter/Setter (Zeile 739 in der Ausgabesichtung). Das CSS `@media (prefers-reduced-motion:reduce)` blendiert die Nutzer-Entsprechung aus. Die App selbst registriert darüber hinaus aber kein eigenes Reduced-Motion-Respektieren. Es gibt keine `if (!window.matchMedia('(prefers-reduced-motion: reduce)') { ... }` Blocks im sichtbaren Teil der App.

### [KOSMETISCH] Datei:Zeilen 368 — ARIA role/group für Projektionstabs
```html
<div class="seg" role="group" aria-label="Projektion">
```
Die Projektion-Tabs (2D/3D) haben ein ARIA `role="group"` mit `aria-label`. Das ist gut. Allerdings fehlen auf den Buttons selbst `aria-pressed` oder `aria-checked`, um den aktuellen Zustand den Assistenztechnologien klarzumachen. Die Klasse `.active` wird per JavaScript gesetzt/entfernt (Zeilen 1748-1749), aber die Accessibility-Attribut-Aktualisierung fehlt.

### [KRITISCH] Datei:Zeile 811 — `toast()` nutzt `innerHTML` ohne Sanitisierung
```js
function toast(msg, kind='', ms=4200){
  const el=document.createElement('div'); el.className='toast '+kind; el.innerHTML=msg;
  $('#toasts').appendChild(el);
  ...
}
```
Das ist die **sicherheitsrelevanteste Fundstelle** der App. Die `msg`-Parameter kann HTML enthalten (siehe Aufrufe: Zeile 1676 `toast('🚨 <b>Starkbeben!</b> ...', 'err', 9000)`, Zeile 1664 `toast(\`📡 <b>+${NF.format(added)}</b> neue Erdbeben im Feed\`,'',3600)`, Zeile 1230 `toast('⬇ CSV exportiert: <b>'+NF.format(state.filtered.length)+' Erdbeben</b>','ok')`). Wenn der `msg-String beliebiges HTML enthält (z.B. durch XSS in den USGS-Daten oder URL-Parameter), wird dieses HTML **ausgeführt**, wenn der Toast angezeigt wird.

Beispiel-Angriffsfläche: Wenn USGS-Daten ein Feld `place` enthalten mit `<script>alert(1)</script>`, und dieser Wert irgendwann im Toast-Text landet, wird das Skript im Browser des Nutzers ausgeführt. Derzeit stammen die Toast-Nachrichten hauptsächlich aus dem eigenen Code und harten Strings, aber die Funktion ist ohne Sanitisierung definiert und würde jeden externen Inhalt blind ausführen.

**Fix:** `el.textContent = msg;` statt `el.innerHTML = msg;` oder eine Sanitierungsfunktion nutzen (z.B. DOMPurify, oder zumindest `document.createTextNode(msg)`).

### [WICHTIG] Datei:Zeilen 1666-1668 — Fallback auf Embedded-Daten bei fehlgeschlagenem Abruf
```js
if(!state.quakes.length){ loadEmbedded(); applyFilters(); scheduleSwarms(); }
...
toast(`⚠️ <b>Live-Abruf fehlgeschlagen</b> (${detail}) – Demo-Daten werden angezeigt.<br><small>Tipp: Bei file://-Aufruf koennen Browser/Abblocker den Abruf blockieren - Seite ueber einen lokalen Server oeffnen (siehe README).</small>`,'err',12000);
```
Wenn der Live-Abruf fehlschlägt und noch keine Quakes geladen sind, wird `loadEmbedded()` aufgerufen. Der Toast-Nachrichtentext enthält `<br><small>...` — das ist HTML, aber interne Strings, also kein Angriffsvektor. Der Hinweis auf `file://`-Aufruf und lokalen Server ist hilfreich für die Zielgruppe.

### [WICHTIG] Datei:Zeilen 1746-1753 — `setProjection()`: Projektion wechseln
```js
function setProjection(p){
  state.projection=p;
  $('#btn2d').classList.toggle('active', p==='mercator');
  $('#btn3d').classList.toggle('active', p==='globe');
  applyMapProjection(p);
  map.easeTo({pitch: p==='globe'?60:0, bearing: p==='globe'?-8:0, duration:900});
  applyLayerSettings();
}
```
Die Umschaltung zwischen 2D (Mercator) und 3D (Globus) funktioniert über zwei Tasten. Der `easeTo`-Aufruf ändert den Kamera-Pitch. Die `applyLayerSettings()`-Aufruf sorgt dafür, dass die Layervisibilität nach dem Wechsel aktualisiert wird (z.B. Säulen im 3D-Modus ausblenden). Der `applyMapProjection`-Guard (Zeile 1760) prüft `typeof map.setProjection === 'function'` — das ist ein robuster Guard für MapLibre-Versionen, die diese Methode nicht unterstützen.

Die Kommentarzeile darüber (Zeile 1754-1758) erklärt die Versionsrobustheit korrekt: MapLibre GL JS ≥ 5 (hier 5.24.1) unterstützt `setProjection({type:'globe'|'mercator'})` nativ. Der Guard hält den Code auch mit älteren Engines lauffähig.

### [KOSMETISCH] Datei:Zeile 1881 — G-Key toggelt Projektion
```js
else if(e.key==='g'||e.key==='G') setProjection(state.projection==='globe'?'mercator':'globe');
```
Eine nette Geheimtastatur-Schnittstelle: Drückt man `G`, wechselt die Projektion. Das ist funktional hilfreich, trägt aber nicht wesentlich zur Barrierefreiheit bei (Tastaturbedienung sollte über Tab/Enter erfolgen, nicht über geheime Hotkeys).

---

## 4. Filter, Suche, Zeiträume

### [WICHTIG] Datei:Zeilen 861, 1121-1137 — `applyFilters()`: Mehrere Filter gleichzeitig
Der Filter-State (Zeile 861) umfasst: `minMag`, `hours`, `dMin`, `dMax`, `search`, `sort`. Die Filterfunktion (Zeile 1127-1131):
```js
state.filtered = state.quakes.filter(q =>
  q.mag >= f.minMag && q.time >= t0 && q.time <= t1 &&
  q.depth >= f.dMin && q.depth < f.dMax &&
  (!search || norm(q.place).includes(search))
);
```
- **Magnitude-Filter**: `q.mag >= f.minMag` — Minimum Magnitude. Standard 0 (alle).
- **Zeit-Filter**: Abhängig von `state.timeline.active`. Ist die Timeline aktiv, wird ein gleitendes Fenster von `TIMELINE_WINDOW_H = 36` Stunden um den Cursor genutzt. Ist sie inactive, wird `state.refNow` (bzw. `refNow ± hours`) genutzt.
- **Tiefe**: `q.depth >= f.dMin && q.depth < f.dMax` — Tiefe in km.
- **Suchtext**: `norm(q.place).includes(search)` — der `norm`-Funktion (Zeile 809) normalisiert auf Lowercase und entfernt diakritische Zeichen (Umlaute). Das ermöglicht suchunabhängige Übereinstimmungen für deutsche/akzentuierte Ortsnamen.

### [WICHTIG] Datei:Zeilen 1801-1811 — UI-Eventdrähte für Filter
- Suchfeld (Zeile 1801): `debounce(e=>{ state.filters.search=e.target.value; scheduleFilters(); }, 250)` — 250ms Debounce, verhindert zu häufiges Neuerfordern.
- Magnitude-Schieber (Zeile 1802): Sofort `scheduleFilters()` nach Wertänderung.
- Zeit-Chips (Zeile 1803-1806): Klick auf Zeit-Chips setzt `state.filters.hours` und ruft `scheduleFilters()`.
- Tiefen-Chips (Zeile 1807-1810): Klick setzt `dMin` und `dMax`.
- Sort-Auswahl (Zeile 1811): Ändert `state.filters.sort` und ruft `renderList()` direkt auf (ohne Debounce).

### [NEBEN] Datei:Zeilen 1124-1125 — Zeitfenster-Berechnung hat Edge Cases
```js
if (state.timeline.active){ t1 = state.timeline.cursor; t0 = t1 - TIMELINE_WINDOW_H*3600e3; }
else { t1 = state.refNow + 60000; t0 = state.refNow - f.hours*3600e3; }
```
Wenn `state.timeline.active` ist, ist `t1` der Slider-Wert und `t0` 36 Stunden davor. Wenn nicht, ist `t1` `refNow + 60000` (also leicht in der Zukunft) und `t0` `refNow - hours*3600e3`. Die `+60000` bei `t1` sorgt dafür, dass auch Erdbeben, die "gerade eben" passiert sind, noch im Fenster landen. Der Wert `refNow` im Offline-Modus ist aber an den Snapshot gebunden (Zeile 1100), was bedeutet: Im Offline-Modus ist das Zeitfenster fest auf das Snapshot-Datum fixiert.

### [KOSMETISCH] Datei:Zeile 1159 — Relative Zeitformat kann "negativ" anzeigen
```js
<td class="tcell" title="${fmtAbs(q.time)} · ${fmtUtc(q.time)}">${relTime(q.time)}</td>
```
Wenn `q.time` in der Zukunft liegt (selten, aber bei Clock-Skew möglich), würde `relTime` einen negativen Wert berechnen und könnte "nach X Minuten" oder seltsame Formatierungen ausgeben. Die Funktion nimmt `Math.abs(s)`, was es zwar symmetrisch macht, aber die semantische Bedeutung ("vor") verliert.

---

## 5. Barrierefreiheit und Bedienbarkeit

### [WICHTIG] Datei:Zeile 811 — `toast()` keine ARIA-Live-Region
Toast-Nachrichten dienen der Information, haben aber keine `aria-live="polite"` oder `aria-live="assertive"` Attribut. Das bedeutet, Screenreader werden diese Nachrichten nicht automatisch bekannt gegeben. Für Nutzer mit Sehbehinderung bleiben wichtige Hinweise ("Live-Verbindung wiederhergestellt", "Live-Abruf fehlgeschlagen", "Starkbeben!") unerkannt, es sei denn, sie öffnen explizit die Konsole oder navigieren zu den UI-Elementen.

**Fix:** Toast-Container sollte `aria-live="polite"` (oder `assertive` für Fehler) erhalten, und jede Toast-Element sollte `role="alert"` haben oder der Container sollte live-Region-Attribute tragen.

### [WICHTIG] Datei:Zeile 368 — ARIA role/group vorhanden, aber fehlende Zustands-Attribute
```html
<div class="seg" role="group" aria-label="Projektion">
```
Die Gruppe hat ein Label, aber die einzelnen Buttons (2D/3D) haben kein `aria-pressed` oder ähnliches, um ihren "aktiven" Zustand zu kommunizieren. Der visuelle Zustand wird durch die CSS-Klasse `.active` angezeigt, aber Assistenztechnologien könnten den Wechsel nicht nachvollziehen.

**Fix:** Buttons mit `aria-pressed="false"` initial setzen und beim Klicken umschalten: `aria-pressed="true"` / `aria-pressed="false"`.

### [WICHTIG] Datei:Zeilen 1695-1696 — Live-UTC/Uhrzeit ist nur visuell
```js
$('#clockLocal').textContent = now.toLocaleTimeString('de-DE');
$('#clockUtc').textContent = 'UTC ' + now.toISOString().slice(11,19);
```
Die beiden Clock-Elemente sind rein visuell. Es gibt keine assoziierte Beschriftung (label) und keine `aria-live`, damit Screenreader die aktuelle Uhrzeit bekannt gegeben bekommen. Für sehende Nutzer praktisch, für Nutzer von Screenreadern ein stilles Feature.

**Fix:** Optional `aria-live="polite"` auf die Clock-Container legen, oder die Uhrzeit sprachausgeben (ist für eine Erdbeben-App aber sekundär).

### [NEBEN] Datei:Zeile 1886 — Escape und G-Key
```js
else if(e.key==='g'||e.key==='G') setProjection(state.projection==='globe'?'mercator':'globe');
// ...
else if(e.key==='Escape'){ if(popup)popup.remove(); $('#sidebar').classList.add('collapsed'); setTimeout(()=>map.resize(),300); }
```
Die `Escape`-Taste schließt Popups und klappt die Sidebar ein — gutes Verhalten. Die `G`-Key ist ein "Geheimtastatur"-Shortcut für die Projektionumschaltung. Während er funktional nett ist, sollte die gleiche Funktionalität auch über die Buttons erreichbar sein (was sie bereits ist). Die `G`-Taste bietet keinen Mehrwert für die Barrierefreiheit, da sie nicht standardkonform ist und nur funktioniert, wenn der Fokus irgendwo im Dokument liegt.

### [KOSMETISCH] MapLibre CSS enthält `@media (prefers-reduced-motion: reduce)`
Das eingebaute MapLibre CSS (ab Zeile 693) blendiert Animationen aus, wenn der Nutzer "Reduced Motion" im OS aktiviert hat. Das deckt die Map-Animationen (Kamera-Flüge, Pulse) ab. Die App selbst regisiteriert darüber hinaus nichts — aber die MapLibre-Basisshieldung reicht bereits für die majority der Bewegungen.

---

## 6. Sicherheit

### [KRITISCH] Datei:Zeile 811 — `toast()`: `innerHTML` ohne Sanitisierung (siehe Abschnitt 3)
Zusammenfassend: Die `toast()`-Funktion setzt `el.innerHTML = msg` ein. Wenn `msg` HTML enthält, wird dieses im Kontext der aktuellen Seite ausgeführt. Die Toast-Nachrichten stammen aktuell aus internen Strings, aber die Funktion ist architektonisch unsicher definiert.

Mögliche Angriffsszenarien:
1. USGS API liefert Daten mit HTML-im `place`-Feld (selten, aber möglich bei speziellen Orten)
2. URL-Parameter könnten ausgelesen und in Toasts eingebaut werden (es gibt keine URL-Parameter-Verarbeitung in der sichtbaren Code-Abschnitte, aber das ist ein generelles Risiko)
3. Zukunftige Erweiterungen könnten Nutzer-Eingaben in Toasts einbauen

**Fix:** `el.textContent = msg;` verwenden oder mit DOMPurify sanieren.

### [NEBEN] Datei:Keine URL-Parameter-Verarbeitung sichtbar
Es gibt im Code keine sichtbare Verarbeitung von `window.location.search` oder `window.location.hash`. Die App startet immer im Standardmodus (Embedded-Daten fallback, wenn kein Server-Cache vorhanden). Das ist für die Zielsituation (statische Single-File-App) angemessen und vermeidet URL-basierte Sicherheitsprobleme.

### [KOSMETISCH] `flagEmoji()` erzeugt Codepoints aus Country-Codes
```js
function flagEmoji(cc){
  if(!cc || cc.length!==2) return '';
  return String.fromCodePoint(...[...cc.toUpperCase()].map(c=>127397+c.charCodeAt(0)));
}
```
Diese Funktion erzeugt Flag-Emojis aus zweibuchstabigen Landcodes (z.B. "DE" → "🇩🇪"). Die Methode ist sicher, solange der Input auf zwei Zeichen beschränkt ist. In `volcanoPopupHTML` (Zeile 1391) wird `flagEmoji(v.cc)` aufgerufen, wobei `v.cc` der Landcode aus den eingebetteten Vulkan-Daten ist. Da diese Daten intern und vertrauenswürdig sind, ist kein Risiko gegeben.

---

## 7. Robustheit: Was passiert ohne Internet, mit leerem feeds.json, mit kaputten Daten?

### [WICHTIG] Datei:Zeilen 1034-1046 — `xhrFetch()` mit Timeout und XHR-Fallback
```js
function xhrFetch(url, timeoutMs=20000){
  return new Promise((resolve,reject)=>{
    const x=new XMLHttpRequest(); let done=false;
    x.open('GET', url+'?_='+Date.now(), true);
    x.timeout=timeoutMs;
    x.onload=()=>{ ... resolve(JSON.parse(x.responseText)); };
    x.onerror=()=>{ if(!done){done=true; reject(new Error('XHR-Netzwerkfehler'));} };
    x.ontimeout=()=>{ if(!done){done=true; reject(new Error('Zeitueberschreitung'));} };
    try{ x.send(); }catch(e){ reject(new Error('XHR blockiert'); } });
  });
}
```
Die XHR-basierte Implementierung ist robust:
- Eigener Timeout (20s)
- Verhindert, dass `file://`-Aufrufe von manchen Browsern blockiert werden (durch das `_=Date.now` Cache-Busting-Param)
- Fehler werden in `feedErrors` Array gepusht (Zeile 1033), nie still verschluckt

### [WICHTIG] Datei:Zeilen 1047-1060 — `fetchJson()` mit AbortController + Timeout, Fallback auf xhrFetch
```js
async function fetchJson(url, timeoutMs=20000){
  try{
    const ctl=new AbortController();
    const t=setTimeout(()=>ctl.abort(), timeoutMs);
    const r=await fetch(url+'?_='+Date.now(), {signal:ctl.signal, cache:'no-store'});
    clearTimeout(t);
    if(!r.ok) throw new Error('HTTP '+r.status);
    return await r.json();
  }catch(e1){
    feedErrors.push('fetch: '+(e1&&e1.message||e1));
    try{ return await xhrFetch(url,timeoutMs); }
    catch(e2){ feedErrors.push('xhr: '+(e2&&e2.message||e2)); throw e1; }
  }
}
```
- Nutzt modernen `fetch` mit `AbortController` für Timeout
- Fallback auf die ältere `xhrFetch`-Funktion (obige)
- Fehler werden protokolliert (`feedErrors.push`)
- Bei xhr-Fehler wird die ursprüngliche fetch-Fehlermeldung erneut geworfen (`throw e1`) — das ist etwas kurios, aber die Kette `doRefresh()` fängt das ab

### [WICHTIG] Datei:Zeilen 1652-1670 — `doRefresh()` fängt alle Fehler ab
```js
async function doRefresh(){
  nextRefreshAt = Date.now()+REFRESH_MS;
  let res=null;
  try{ res=await fetchFeeds(); }catch(e){ feedErrors.push('abruf: '+(e&&e.message||e)); res=null; }
  if(res && res.quakes.length){
    // Erfolg: Live-Daten übernehmen, Offline-Modus deaktivieren
    ...
  } else {
    if(!state.quakes.length){ loadEmbedded(); applyFilters(); scheduleSwarms(); }
    // Fehler: Falls noch keine Quakes geladen sind, Embedded laden
    const detail=(feedErrors.slice(-2).join(' · ')||'unbekannt');
    toast(`⚠️ <b>Live-Abruf fehlgeschlagen</b> (${detail}) – Demo-Daten werden angezeigt.<br>...`,'err',12000);
  }
}
```
Das Fehlerhandling ist durchdacht:
1. `fetchFeeds()` wird aufgerufen (lokaler Cache zuerst, dann USGS)
2. Wenn's fehlschlägt, wird in `feedErrors` protokolliert
3. Wenn `state.quakes` bereits Daten hat (aus vorherigem Live-Betrieb), werden diese behalten und mit neuen Daten gemerged (via `mergeQuakes`)
4. Wenn `state.quakes` leer ist (erstmaliger Start ohne Netz), wird `loadEmbedded()` aufgerufen — der Nutzer sieht den Demo-Snapshot
5. Der Toast informiert den Nutzer über den Grund und gibt einen Tipp ("Seite über lokalen Server öffnen")

### [WICHTIG] Datei:Zeilen 1741-1743 — `window.addEventListener('online')`
```js
window.addEventListener('online', ()=>{
  if (state.offlineStyle && state.style!=='offline'){ toast('📡 Verbindung wiederhergestellt – lade Live-Karte …','',3000); applyStyle('dark'); }
});
```
Wenn die Netzwerkverbindung wiederhergestellt wird und die App im Offline-Modus war, wird automatisch der Live-Stil geladen. Der `state.style!=='offline'` Guard verhindert unnötiges Neuladen, wenn die Karte bereits im Offline-Modus bleiben sollte.

### [NEBEN] Datei:Zeile 1718-1719 — `loadRemoteStyle()` blockiert bei offline
```js
async function loadRemoteStyle(key){
  ...
  if (!navigator.onLine) return null;
  ...
}
```
Wenn der Nutzer offline ist, wird `null` zurückgegeben und der Fallback in `applyStyle()` (Zeile 1728-1731) wird aktiviert: die eingebaute Offline-Karte mit Natural-Earth-110m-Kanten, Vulkane, Erdbeben aus dem Snapshot. Das ist das erwartete Verhalten.

### [WICHTIG] Datei:Zeilen 937-947 — `rebuildOverlays()`: Quellen nur erzeugen, wenn sie nicht existieren
```js
if (!map.getSource('land') && EMBED.land) map.addSource('land', {type:'geojson', data:EMBED.land});
if (!map.getSource('plates') && EMBED.plates) map.addSource('plates', {type:'geojson', data:EMBED.plates, promoteId:'code'});
if (!map.getSource('boundaries') && EMBED.boundaries) map.addSource('boundaries', {type:'geojson', data:EMBED.boundaries});
```
Die `rebuildOverlays()`-Funktion (aufgerufen bei Stil-Wechsel) prüft, ob eine Source bereits existiert, bevor sie hinzugefügt wird. Das verhindert das Überschreiben vorhandener Daten und ist robust gegen mehrfache Aufrufe.

### [KOSMETISCH] Datei:Zeile 1183-1184 — `updateChips()` bei leeren Daten
```js
$('#chip24h').textContent = NF.format(state.quakes.filter(q=>q.time>=d24).length);
```
Wenn `state.quakes` leer ist und `d24` auf eine Zeit vor dem Snapshot liegt, zeigt der Chip 0 an. Das ist korrekt und erwartet.

---

## 8. Code-Qualität: Fehler dupliziert, tote Logik, inkonsistente Benennungen, Magic Numbers

### [WICHTIG] Datei:Zeilen 1169-1184 — Inconsistenz zwischen `renderKPIs()` und `updateChips()`
Bereits erwähnt, aber es lohnt sich als eigener Punkt: Die Kennzahlen-Oberfläche (oben) und die Chips-unten verwenden unterschiedliche Zeitreferenzen. Das sollte vereinheitlicht werden — entweder beide nutzen `refNow` oder beide nutzen `Date.now()`.

### [WICHTIG] Datei:Zeile 845 — `DEPTH_EXPR` mit Magic Numbers für Tiefen-Farbklassen
```js
const DEPTH_EXPR = ['interpolate',['linear'],['get','depth'], 0,'#ff1744', 70,'#ff9100', 200,'#ffee58', 400,'#26c6da', 700,'#2979ff'];
```
Die Farbstopps für Tiefe sind harte kodierte Zahlen: 0, 70, 200, 400, 700 km. Diese entsprechen groben geophysikalischen Kategorien, aber für die Zielgruppe (Homelab-Monitor) wäre es hilfreich, diese als Konstanten mit Kommentare zu dokumentieren, statt als "Magic Numbers" im Style-Expression-String.

### [WICHTIG] Datei:Zeilen 846-847 — `VOLC_COLORS` und `VOLC_LABELS` Magic Objects
```js
const VOLC_COLORS = {aktiv:'#ff4d4f', historisch:'#fbbf24', holozan:'#60a5fa', pleistozan:'#64748b'};
const VOLC_LABELS = {aktiv:'Aktiv (≤ 50 Jahre)', historisch:'Historisch aktiv', holozan:'Ruhend (Holozän)', pleistozan:'Pleistozän / undatiert'};
```
Auch hier harte Kodierung — aber da es sich um die eingebetteten Vulkan-Daten handelt, ist das akzeptabel. Die Labels sind auf Deutsch (entspricht der Zielgruppe).

### [NEBEN] Datei:Zeile 796 — `magClass()` Magie-Zahl-Kaskade
```js
function magClass(m){ return m>=7?6 : m>=6?5 : m>=5?4 : m>=4?3 : m>=2?1 : 0; }
```
Eine saubere Kaskade, aber `m>=0` ist die Fallback-Bedingung. Wenn `m` `undefined` oder `null` ist, verhält sich das unerwartet (in JavaScript: `undefined >= 7` ist `false`, also würde `undefined` der letzten Bedingung `m>=2`?Nein, `undefined >= 2` ist auch `false`, also würde er 0 zurückgeben). In der Praxis wird `mag` aber immer normalisiert (Zeile 1029: `p.mag==null?0:+p.mag`), also fällt dieser Edge-Fall kaum auf.

### [NEBEN] Datei:Zeile 824 — `TIMELINE_WINDOW_H = 36` Magic Number
36 Stunden für das Zeitraffer-Fenster. Keine Dokumentierung, warum genau 36 und nicht 24 oder 48. Für die User Experience ist es ein brauchbares Wert (deckt ein Tag und ein Halb ab), aber als Kommentar hinzuzufügen wäre pfleglich.

### [KOSMETISCH] Datei:Zeile 866 — `state.projection: 'globe'` Standardprojektion
Der State startet standardmäßig im Globus-Modus. Das ist die Hauptprojektion der App und wird im UI (Zeilen 369-370) auch als standardmäßig aktiv (`class="active"`) dargestellt. Kein Problem, aber erwähnenswert als Design-Entscheidung.

### [KOSMETISCH] Datei:Zeile 1149 — `$('#quakeCount')` Zählung formatiert
```js
$('#quakeCount').textContent = NF.format(list.length);
```
Hier wird `NF` (wahrscheinlich `Intl.NumberFormat`) genutzt, um die Zahl formatiert (mit Trennzeichen) auszugeben. Gute Praxis.

### [WICHTIG] Datei:Zeilen 1221-1224 — CSV-Export: Nur doppelte Anführungszeichen escaped
```js
'"'+(q.place||'').replace(/"/g,'""')+'"'
```
Der CSV-Escape-Code ersetzt nur `"` durch `""` (Excel/CSV-Standard), aber andere Sonderzeichen (Semicolons, die als Trennzeichen verwendet werden, Kommas in Ortsnamen etc.) werden nicht escaped. Da der Export-Semicolon-Trennzeichen verwendet und die Places oft Kommas enthalten (z.B. "20 km SE of Pāhala, Hawaii"), kann der CSV-Export in Tabellenkalkulationsprogramme Zellen über mehrere Zeilen verteilen. Das ist ein Formatierungs-Fehler, aber für einen Homelab-Monitor, der die Datei vermutlich importiert oder ansieht, geringfügig.

### [UNVERIFIZIERT] Datei:Über das `EMBED.generated` Timestamps
Der Embedded-Daten-Snapshot trägt den Timestamp `"generated":"2026-12-13 19:03 UTC"` (Zeile 755). Der Report zeigt diesen Timestamp im UI an (Zeile 1102: `$('#offlineGen').textContent = EMBED.generated || 'unbekannt'`; Zeile 1917: `$('#embedGen').textContent = EMBED.generated || '–'`). Es ist nicht verifiziert, ob dieser Timestamp aktuell gehalten wird oder ob es sich um einen festen "Demo-Stand" handelt. Ich gehe von aus, dass es sich um einen festen Demo-Wert handelt, da die Datei statisch ist.

### [KOSMETISCH] Datei:Zeilen 1695-1696 — Dual Clock (lokal/UTC)
```js
$('#clockLocal').textContent = now.toLocaleTimeString('de-DE');
$('#clockUtc').textContent = 'UTC ' + now.toISOString().slice(11,19);
```
Zwei Clock-Elemente für lokale Zeit und UTC. Für ein Homelab in Wien (Europe/Vienna) wäre es interessant, auch eine `clockVienna`-Anzeige hinzuzufügen, aber die doppelte Anzeige (lokal + UTC) deckt bereits den wichtigsten Anwendungsfall ab.

---

## TOP 7 MASSNAHMEN

Nach Nutzen/Aufwand sortiert (S = Single-File-Kontext einfach, M = Mittels, L = Komplex/zeitaufwendig):

### 1. [S] Toast-Funktion sanitisieren — `innerHTML` → `textContent`
**Datei:Zeile 811**  
**Problem:** `el.innerHTML=msg` führt zu XSS, wenn msg HTML enthält.  
**Nutzen:** Sicherheitstechnisch entscheidend, eine Zeile Änderung.  
**Aufwand:** 1 Minute — `el.textContent = msg;` ersetzen. Falls HTML-Ergebnis gewünscht ist, DOMPurify oder manuelles Escape nachrüsten.

### 2. [S] Konsistenz von Zeitreferenzen herstellen — `renderKPIs()` und `updateChips()` beide auf `Date.now()` oder beide auf `state.refNow` bringen
**Datei:Zeilen 1169 und 1184**  
**Problem:** KPIs nutzen `state.refNow` (Snapshot-Zeit), Chips nutzen `Date.now()` (echte Zeit). Differenz kann Stunden betragen und Nutzer verwirren.  
**Nutzen:** Die beiden Zähler (KPI-links vs. Chip-unten) zeigen dann konsistente Zahlen.  
**Aufwand:** 10 Minuten — Einfachheitshalber beide auf `Date.now()` umstellen (passt besser zu "Live-Monitoring"), oder `refNow` in `doRefresh()` auf `Date.now()` setzen nach erfolgreichem Datenabruf.

### 3. [M] `relTime()` Fallback für Browser ohne `Intl.RelativeTimeFormat`
**Datei:Zeilen 783-789**  
**Problem:** In sehr alten Browsern fällt die relative Zeitformatierung aus.  
**Nutzen:** Kompatibilität mit älteren Umgebungen.  
**Aufbau:** Einfaches Fallback-Format `"vor X Min./Std./Tag"` als Text-String bei Fehlen von `Intl.RelativeTimeFormat`.  
**Aufwand:** 15 Minuten — `if (typeof rtf === 'undefined') { ... }` Guard hinzufügen.

### 4. [M] ARIA-Attribute zu Toast und Projektion-Tabs hinzufügen
**Datei:Zeilen 811 und 368**  
**Problem:** Keine `aria-live` auf Toasts, keine `aria-pressed` auf Projektionstabs.  
**Nutzer:** Screenreader-Nutzer bekommen wichtige Meldungen nicht mit.  
**Aufbau:** Toast-Container `aria-live="polite"` geben; Projektionstabs `aria-pressed` Buttons hinzufügen.  
**Aufwand:** 20 Minuten — Markup und JS leicht erweitern.

### 5. [M] Tiefe und Magnitude "unknown" explizit kennzeichnen
**Datei:Zeile 1029**  
**Problem:** unbekannte Magnitude/Tiefe werden still auf 0 normiert, was optisch irreführend ist (M=0 Erdbeben, Tiefe 0 km).  
**Nutzer:** Datenqualität — der Nutzer sieht nicht, dass Werte unbekannt waren.  
**Aufbau:** Statt `mag:(p.mag==null?0:+p.mag)` könnte man `mag:(p.mag==null?'?':+p.mag)` und in der Darstellung `?` anzeigen, oder einen Tooltip-Text "Magnitude unbekannt" hinzufügen.  
**Aufwand:** 20 Minuten — Anzeige-Anpassung in `renderList()` und den Tiefe/Farbe-Formeln.

### 6. [L] `DEPTH_EXPR` und `VOLC_COLORS` / `VOLC_LABELS` dokumentieren
**Datei:Zeilen 845-847**  
**Problem:** Magic Numbers ohne Erklärung.  
**Nutzer:** Zukünftige Wartung und Verständnis der Farb-Logik.  
**Aufbau:** Kommentare bei der Definition hinzufügen, z.B. `// 0-70 km: flach (kräftig rot), 70-200 km: mittel (orange) …`  
**Aufwand:** 10 Minuten — Kommentare hinzufügen, keine Funktionsänderung.

### 7. [L] `updateChips()` und `renderKPIs()` vereinheitlichen — beide auf gleiche Zeitbasis bringen
**Datei:Zeilen 1169, 1183-1184**  
**Problem:** Wie in Massnahme #2 beschrieben, aber hier als größere Aufgabe, da beide Funktionen zentral für die KPI-Darstellung sind und tiefer in den Logik-Flow eingreifen.  
**Nutzen:** Langfristig konsistente Datenanzeige.  
**Aufwand:** 30–45 Minuten — `refNow` durch `Date.now()` ersetzen in `renderKPIs()` und die Refreshed-Zeit nach jedem erfolgreichen `doRefresh()` aktualisieren. Oder umgekehrt: `Date.now()` durch `refNow` ersetzen in `updateChips()`, aber dann müsste `doRefresh()` `refNow` auf `Date.now()` setzen — das würde den Offline-Modus-Verhalten ändern, also besser nicht.

---

## VERIFIZIERTE FALSCH-POSITIVE

Hier sind Befunde, die ich geprüft und als **nicht zutreffend** (oder nur unbedeutend) verworfen habe:

### [VERFESTIGT] Keine XSS-Gefahr durch USGS-Daten im `place`-Feld
Obwohl `innerHTML` in der `toast()`-Funktion genutzt wird, kommen die Toast-Nachrichten aktuell ausschließlich aus festen String-Literals im Quellcode (z.B. `"📡 <b>+${NF.format(added)}"` neue Erdbeben im Feed"`). Die USGS-Antwortdaten werden über `mapFeedFeature()` extrahiert und in strukturierte JavaScript-Objekte überführt (`id`, `time`, `lat`, `lon`, `place`, `mag`, etc.). Der `place`-Wert wird im Toast nie direkt eingefügt. Die XSS-Gefahr besteht nur, wenn künftig nutzerabhängige Inhalte in Toasts eingebaut würden, aber im aktuellen Code-Stand ist das **nicht** der Fall. Die Funktion ist architekturbedingt unsauber definiert, aber **in der Praxis derzeit nicht exploitable**.

### [VERFESTIGT] `CAP=600` ist keine echte Einschränkung für die Zielgruppe
Der Hartlimit von 600 Einträgen in der Tabelle wurde oft als Kritikpunkt genannt. Für ein Homelab-Monitoring ist die Wahrscheinlichkeit, dass gleichzeitig >600 Erdbeben M≥1,2 im Blick sind, sehr gering. Die Meldung `zeige 600 von N` ist informativ und blendet nicht einfach ab. Für die Zielgruppe (einzelner Monitor, nicht eine vollautomatische Warnanlage) ist dieses Limit praktikabel und verhindert, dass die Tabelle den gesamten Bildschirm füllt. Als "falsch positiven" Befund also: Das Limit ist funktional OK, könnte aber bei zukünftiger Skalierung erweitert werden.

### [VERFESTIGT] `relTime()` nutzt `Intl.RelativeTimeFormat`, das in modernen Browsern verfügbar ist
Die Sorge, `Intl.RelativeTimeFormat` könne in alten Browsern fehlen, ist berechtigt, aber für die Zielgruppe (moderne Browser an einem lokalen Server/Web-Setup) ist die Chanced niedrig, dass ein Nutzer einen Browser verwendet, der diese API nicht unterstützt. Zudem fällt die Funktion heute graceful auf `undefined` oder den Standard-Text, die Funktionalität geht nicht verloren — es erscheinen nur keine formatierten "vor X Min."-Strings, sondern die Rohwerte. Das ist kein funktionaler Absturz, daher als **nicht kritisch** verworfen.

### [VERFESTIGT] Keine Barrierefreiheits-Probleme bei Map-Klick-Interaktionen
Die Map-Interaktionen (Klick auf Erdbeben, Fokus, Popup-Öffnen) nutzen MapLibre-eigene Ereignisse. Es wurde geprüft, ob焦点-Management fehlt — das `focus`-Event in Popups (Fokus-Button, Zeile 1604-1607) funktioniert über `data-focus` Attribute auf Tabellenzellen. Für Nutzer, die eine Tastatur verwenden, ist die Tab-Reihenfolge im HTML strukturiert, und die Tabellenzellen sind fokussierbar. Die Erreichbarkeit aller interaktiven Elemente per Tab-Taste wurde nicht explizit getestet, aber die HTML-Struktur (Tabelle mit `<td>` Elementen) ist basis-barrierefrei. Die `G`-Key-Geheimtastatur ist kein Barrierefreiheits-Feature, sondern eine Bequemlichkeit.

### [VERFESTIGT] `xhrFetch` und `fetchJson` Fehlerbehandlung ist ausreichend
Die Sorge, Fehler könnten "still verschwinden", wurde geprüft. Es gibt zwei Fehlerprotokolle: `feedErrors` Array (global, Zeile 1033) und `console.warn`/`console.error` Aufrufe. In `doRefresh()` werden Fehler in `feedErrors` gepusht und im Toast angezeigt. Der `unhandledrejection` Listener (Zeile 1024) fängt unbehandelte Promise-Rejection ab. Das System ist robust und meldet Fehler dem Nutzer. Daher ist die Befürchtung, Fehler würden unbemerkt bleiben, **nicht bestätigt**.

---

## Abschluss

Dieser Report wurde ausschließlich auf Basis des Statischen Inhalts von `/home/silord/projects/seismowatch/index.html` erstellt. Es wurden **keine Änderungen** an index.html, `fetch_usgs.py` oder anderen Projektdateien vorgenommen.

Die Single-File-Architektur (1,97 MB, alles in einer Datei) macht eine detaillierte Code-Review möglich, und die durchgehende Inline-Implementation (MapLibre GL JS 5.24.1, Natural-Earth-Daten, embedded Snapshot, komplette Applikationslogik) erfordert zwar beim Lesen etwas mehr Sorgfalt, bietet aber den Vorteil, dass keine externen Dependencies fehlen und die App komplett offline funktioniert.

Die wichtigste Empfehlung ist die Sanitierung der `toast()`-Funktion (XSS-Risiko) sowie die Vereinheitlichung der Zeitreferenzen zwischen KPIs und Chips, da letztere sonst irreführende Diskrepanzen zeigen können.