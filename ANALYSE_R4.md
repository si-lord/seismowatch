# ANALYSE R4 – SeismoWatch

## 1. Kopf

| Punkt | Wert |
|---|---|
| Datei | `index.html` (Single-File-App) |
| Größe | 1.988.117 Bytes (~1,90 MiB / 1,99 MB) |
| Nutzcode-Block | 77.028 Zeichen, 1.445 Zeilen (Skriptblock ab `index.html:800`) |
| Commit | `b19000a` – Branch `main` |
| Datum der Analyse | 18.12.2026 |
| Arbeitsbaum | vor Analyse sauber; einzige neue Datei ist dieser Report |
| Live-Ziel | CT 11119, Port 8086, statisch via `python3 -m http.server` |
| Methode | Code-Lesen des extrahierten Nutzcode-Blocks + gezielte Playwright-Verifikation der kritischen Pfade (kein Schreibzugriff auf App/Test/Fetcher) |

**Zeilenangaben:** Wo `(Nutzcode)` steht, bezieht sich die Zahl auf den extrahierten
Anwendungsskript-Block (Zeile 1 = leer, Zeile 2 = `'use strict';`). Für den
Nutzcode gilt: **Dateizeile in `index.html` = Nutzcode-Zeile + 799**
(z. B. Nutzcode `:140` = Dateizeile `939`). Markup-/CSS-Funde nennen die echte
`index.html`-Dateizeile direkt.

## 2. Legende

- `[KRITISCH]` – Datenverlust/-fälschung, kompletter Funktionsausfall oder ausnutzbare Sicherheitslücke.
- `[WICHTIG]` – sichtbare Fehlfunktion oder falsche Darstellung im Hauptpfad.
- `[NEBEN]` – reale, aber begrenzte Fehlfunktion oder Randfall.
- `[KOSMETISCH]` – kleiner Nutzen, klarer Fix; keine reine Geschmacksfrage.
- `[UNVERIFIZIERT]` – Codepfad/Logik belegt, Auslöser in freier Wildbahn nicht reproduziert.
- „Bestätigt" heißt: am aktuellen Code gelesen **und** – wo sinnvoll – im Browser/Node ausgeführt.

---

## 3. Befunde nach Bereich

### 3.1 Funktionsverhalten / Datenaktualität

#### F1 [WICHTIG] Alter des lokalen `data/feeds.json` wird ignoriert – veralteter Server-Cache erscheint dauerhaft als LIVE
**Stelle:** `index.html:333-355` (Nutzcode; Datei 1132-1154), `1128-1132` (Nutzcode)

```js
// 336-341
const local = await fetchJson(LOCAL_FEED, 12000);
if (local && local.features && local.features.length){
  out.push(...local.features.map(mapFeedFeature)); ok=3;
  if (local.generated) window.__feedGenerated = local.generated;
}
...
// 1128-1132
if(res && res.quakes.length){
  ...
  state.refNow = Date.now();
  state.snapshotRef = null;
  state.lastRefresh = Date.now();
```

**Beweis:** `fetch_usgs.py` schreibt `generated` und `generated_epoch_ms` in
`data/feeds.json`. Der Browser liest weder `generated_epoch_ms` noch eine
Altersgrenze; `window.__feedGenerated` wird gesetzt, aber nirgends gelesen
(grep über den Nutzcode: nur Zeile 340). `state.lastRefresh` wird auf die
**Abrufzeit des Browsers** gesetzt, nicht auf den Datenstand. Ein Erfolg des
lokalen HTTP-Abrufs (Status 200) springt in den `res.quakes.length`-Zweig und
setzt `state.offline=false`, `state.stale=false`, Badge `LIVE`.
**Fehlersituation:** Cron auf CT 11119 stirbt oder hängt; `data/feeds.json` bleibt
mit Stand von vor Tagen liegen. Jeder Browser-Refresh lädt diese Datei
erfolgreich, zeigt sie als `LIVE` und „USGS-Live-Feed" (`renderKPIs` Zeile 598-599),
obwohl die Daten alt sind. Direkte USGS-Abfrage wird gar nicht versucht, solange
die lokale Datei nicht leer ist (`if(!out.length)` Zeile 344).

#### F2 [WICHTIG] `mergeQuakes()` löscht nie Einträge – Demo-Snapshot und alte Live-Daten mischen sich dauerhaft mit Live-Daten
**Stelle:** `index.html:356-365`, `366-383`, `1128-1143` (Nutzcode)

```js
function mergeQuakes(newList){
  const before = state.quakeIndex.size;
  const newOnes = [];
  for (const q of newList){
    if (!state.quakeIndex.has(q.id)){ newOnes.push(q); }
    state.quakeIndex.set(q.id, q);
  }
  state.quakes = Array.from(state.quakeIndex.values());
  return { added:newOnes.length, total:state.quakes.length, newOnes };
}
```

**Beweis (Playwright):** `loadEmbedded()` mit `demo1` geladen, danach
`mergeQuakes([live1])` und `state.offline=false` → `state.quakes` enthält
`["demo1","live1"]`. `doRefresh()` ruft bei Erfolg nur `mergeQuakes(res.quakes)`
auf (Zeile 1129); es gibt keine Entfernung von Demo-IDs und keine Bereinigung
von Einträgen, die aus dem 30-Tage-Fenster gefallen sind.
**Fehlersituation:** Nach Offline-Phase und Wiederanbindung bleiben
eingebettete Demo-Beben in `state.quakeIndex`. Sie zählen in
`renderKPIs()`/`updateChips()` für „7 Tage" mit (wenn der Snapshot jung genug
ist), in `detectSwarms()` als Kandidaten mit und unter „Alle" (`hours=0`)
dauerhaft in Tabelle/Karte/CSV. Die KPI-Unterzeile behauptet dabei
„USGS-Live-Feed". Ebenso wächst `state.quakeIndex` in lang laufenden Sitzungen
unbegrenzt mit historischen Einträgen, die kein Feed mehr enthält.

#### F3 [NEBEN] Fehlgeschlagener Abruf bei vorhandenen Live-Daten aktualisiert weder Filter noch KPIs
**Stelle:** `index.html:1145-1165` (Nutzcode)

```js
} else {
  state.refNow = Date.now();
  setRefreshError(true);
  ...
  else {
    state.stale = true;
    $('#offlineBanner').style.display='block';
    ...
  }
```

**Beweis:** Im Stale-Zweig wird `state.refNow` auf jetzt gesetzt, aber weder
`applyFilters()` noch `renderKPIs()`/`updateChips()` aufgerufen.
`state.filtered` bleibt der Stand des letzten erfolgreichen Refreshs.
`tickClock()` ruft nur alle 60 s `renderList()` auf (Zeile 1205) und
rendert die eingefrorene `state.filtered`-Liste; KPIs werden gar nicht neu
berechnet.
**Fehlersituation:** Bei dauerhaftem Netz-/Cache-Ausfall bleiben Ereignisse
länger als 24 h im 24-h-Filter stehen. Sobald der Nutzer irgendeinen Filter
ändert, verschwinden sie schlagartig, weil dann `state.refNow` (jetzt) benutzt
wird. Vorher und nachher zeigen unterschiedliche Zeitbasen.

#### F4 [NEBEN] Erster Feed-Load und Reconnect zählen komplette Feed-Historie als „neue Erdbeben" und können Alarm auslösen
**Stelle:** `index.html:1129-1144`, `1170-1176` (Nutzcode)

```js
const {added, newOnes}=mergeQuakes(res.quakes);
...
if(added>0) toast(`📡 <b>+${NF.format(added)}</b> neue Erdbeben im Feed`,'',3600);
...
applyFilters(); scheduleSwarms(); alarmCheck(newOnes);
```

**Beweis:** `mergeQuakes` definiert „neu" als „ID war noch nicht in
`state.quakeIndex`". Beim ersten erfolgreichen Laden (oder nach Demo-Phase)
ist der Index leer bzw. enthält nur Demo-IDs, also sind alle 817 Feed-Einträge
„neu". Alarm ist per Default aus (`state.layers.alarm:false`), aber bei
aktiviertem Alarm (z. B. vor einem Reconnect) filtert `alarmCheck(newOnes)`
alle M≥6 aus dem 30-Tage-Feed und löst `beep()` + Toast aus, als wären sie
gerade eben passiert.
**Fehlersituation:** Toast „+817 neue Erdbeben" beim ersten Laden; nach
Offline-Phase mit aktiviertem Alarm ggf. Starkbeben-Meldung für historische
Monats-Beben.

#### F5 [NEBEN] Offline-Start lässt Stil-Auswahl auf „Dunkel" stehen, obwohl die Offline-Karte aktiv ist
**Stelle:** `index.html:1238-1244` (Nutzcode), Initialwerte `134`/Markup `index.html:390`

```js
async function initStyle(){
  if (navigator.onLine){ await applyStyle('dark',{boot:true}); }
  else {
    state.offlineStyle=true; applyLayerSettings();
    toast('📴 <b>Offline-Modus:</b> ...');
  }
}
```

**Beweis:** `state.style` startet als `'dark'` (Zeile 134), `#styleSelect` steht
im Markup auf `dark` (`index.html:390`). Der Offline-Zweig setzt nur
`state.offlineStyle=true`, nicht `state.style='offline'` und nicht
`$('#styleSelect').value='offline'`. Die Karte wurde im Konstruktor mit
`OFFLINE_STYLE` initialisiert (Zeile 165).
**Fehlersituation:** Browser offline gestartet → Karte zeigt Offline-Umrisse,
Select behauptet „Dunkel". Wählt der Nutzer danach „Dunkel" (change-Event),
läuft der Fallback-Pfad in `applyStyle()` und stellt den Select erst dann auf
„Offline-Karte".

#### F6 [NEBEN] Zeitdarstellung nutzt teils Browser-Zeitzone statt Europe/Vienna
**Stelle:** `index.html:17-21` gegenüber `790`, `1078-1080`, `1162` (Nutzcode)

```js
// 17-20 (korrekt explizit)
return d.toLocaleDateString('de-DE',{..., timeZone:'Europe/Vienna'}) + ' ' +
       d.toLocaleTimeString('de-DE',{..., timeZone:'Europe/Vienna'}) + ' Uhr';
// 790 (ohne timeZone)
${new Date(s.t0).toLocaleDateString('de-DE',{day:'2-digit',month:'short'})} – ...
// 1078-1079 (ohne timeZone)
new Date(Number(sl.min)).toLocaleDateString('de-DE',{day:'2-digit',month:'short'});
// 1162 (ohne timeZone)
new Date(state.lastRefresh || Date.now()).toLocaleString('de-DE');
```

**Beweis:** Projektkonvention ist Anzeige Europe/Vienna, gespeicherte Werte UTC
(README). `fmtAbs()`/`fmtUtc()` halten das ein, die drei anderen Stellen nicht.
**Fehlersituation:** Browser in UTC oder einer anderen Zone zeigt für
Schwarmdaten, Timeline-Grenzen und Stale-Banner lokale Zeit, während
Tabellen-Tooltips und Popups Wiener Zeit zeigen.

---

### 3.2 Datenqualität / Ehrlichkeit der Anzeige

#### D1 [KRITISCH] `embeddedQuakes()` setzt `magKnown`/`depthKnown` nicht – Offline-Demo zeigt alle Magnituden und Tiefen als „unbekannt"
**Stelle:** `index.html:140-143` (Nutzcode; Datei 939-942)

```js
function embeddedQuakes(){
  return (EMBED.quakes||[]).map(a=>({ id:a[0], time:a[1], lat:a[2], lon:a[3], place:a[4], mag:a[5],
    depth:a[6], tsu:a[7], net:a[8], url:a[9], alert:a[10], swarm:-1 }));
}
```

**Beweis:** Alle 817 eingebetteten Beben haben numerische `mag`- und
`depth`-Werte (Python-Check über `EMBED.quakes`: 0 `null`/leer). `magKnown`
und `depthKnown` fehlen im zurückgegebenen Objekt (`undefined`). Die gesamte
App prüft aber strikt auf diese Flags:

- `renderList()` 571/574 → `unbekannt` statt Wert und `unbekannt km`.
- `renderKPIs()` 589-596 → kein `maxQ`/`deepQ`, `kpiEnergy` = 0,0 t.
- `quakePopupHTML()` 964/972 und `quakeTooltipHtml()` 995-996 → `unbekannt`.
- `buildPillarFeatures()` 445 verlangt `q.magKnown === true` → 0 Säulen.
- `buildCsv()` 656-657 → `unbekannt` statt Zahlen.
- `quakeFC()` 389 liefert `magKnown: undefined`; auf der Karte werden
  Kreise aber weiterhin anhand `q.mag`/`q.depth` gezeichnet – Liste sagt
  „unbekannt", Karte zeichnet echte Größe/Farbe.

**Playwright-Nachweis mit einem Demo-Beben M5,4 / 34,1 km:**
Tabelle `unbekannt vor 1 Stunde Hawaii unbekannt km`, `kpiMax="unbekannt"`,
`kpiDeep="unbekannt"`, `kpiEnergy="0,0 t"`, `pillars=0`, CSV
`...;unbekannt;unbekannt;...`.
Dies ist **nicht** der bereits behobene Anzeige-Fix in Liste/Popup, sondern
die fehlende Befüllung der Flags im Offline-Datensatz; ohne sie ist der
komplette Offline-Fallback (Demo-Modus) fachlich falsch dargestellt.

#### D2 [WICHTIG] Unbekannte Magnitude/Tiefe wird als 0 in Filter, Karte, Histogramm und Säulen weitergereicht
**Stelle:** `index.html:298-303` (Nutzcode), Konsumenten `514-524`, `621`, `445-446`, `431`, `246-248`, `972`

```js
// 300-302
const magKnown = p.mag!=null && p.mag!=='' && Number.isFinite(+p.mag);
const depthKnown = c[2]!=null && c[2]!=='' && Number.isFinite(+c[2]);
return { ..., mag:(magKnown?+p.mag:0), magKnown, depth:(depthKnown?+c[2]:0), depthKnown, ... };
```

Die Flags werden gesetzt, aber mehrere Rechenschritte ignorieren sie:

- **Filter** 520-521: `q.depth >= f.dMin && q.depth < f.dMax`
  → unbekannte Tiefe (`0`) fällt in „Flach 0–70 km". Playwright:
  `filterQuakes([unknown], {dMin:0,dMax:70})` → `1`, `{dMin:300,dMax:9999}` → `0`.
- **Karte** 246-247: `circle-color: DEPTH_EXPR` (Stopps ab 0 = rot),
  `circle-radius` über `mag` → unbekannt erscheint als kleiner roter Flachbeben-Punkt.
- **Popup** 972: `colorForDepth(q.depth)` färbt auch die Zeile „unbekannt km" rot.
- **Histogramm** 621: `Math.floor(q.mag)` → unbekannt landet im Bin `<1`.
- **Tiefensäulen** 445-446: prüft nur `q.magKnown`, nicht `q.depthKnown`;
  `pillarHeight` 431 macht aus unbekannter Tiefe `Math.max(2000, 0)` = 2000-m-Säule.
- **Sortierung** 553: unbekannte Tiefe = 0 sortiert als flachstes Beben.

**Fehlersituation:** USGS-Feed mit `mag:null` oder fehlender dritter Koordinate
(z. B. revidierter/qualitätsarme Eintrag) wird in Liste/Popup korrekt als
„unbekannt" beschriftet, gleichzeitig aber als flaches Beben M<1 gefiltert,
gezeichnet und in der Histogramm-Verteilung mitgezählt.

#### D3 [NEBEN] `flagEmoji()` erwartet 2-stellige Ländercodes, Datensatz liefert 3-stellige – es werden nie Flaggen angezeigt
**Stelle:** `index.html:61-64` (Nutzcode), Aufrufe `826`, `839`

```js
function flagEmoji(cc){
  if(!cc || cc.length!==2) return '';
  ...
}
```

**Beweis (Datencheck `EMBED.volcanoes`):** `Counter(len(cc))` =
`{3: 1131, 0: 78}`; kein Eintrag hat Länge 2. `flagEmoji('DZA')` gibt `''`
zurück, alle 1209 Vulkan-Karten und Popups zeigen keinen Flaggen-Emoji.
**Fehlersituation:** Die Spalte `cc` ist im Datensatz ISO-3166-1 alpha-3
(`DZA`, `JPN`, ...), der Renderer erwartet alpha-2. Entweder Mapping
alpha3→alpha2 oder bewusst den Code anzeigen; aktuell ist der Aufruf in
beiden Renderern wirkungslos.

#### D4 [NEBEN] Info-Panel behauptet „Alle 1209 holozänen Vulkane", Datensatz enthält 370 als pleistozän eingestufte
**Stelle:** Markup `index.html:532`, Klassifikation Nutzcode `144-149`, Daten `EMBED.volcanoes`

**Beweis:** `volcanoStatus` erzeugt aus dem Datensatz
`{pleistozan: 370, aktiv: 300, historisch: 279, holozan: 260}`. Die eigene
Legende im selben Panel (`index.html:539-540`) nennt „Pleistozän / undatiert";
die Überschrift „Alle 1209 holozänen Vulkane (ausgebrochen in den letzten
~12.000 Jahren)" widerspricht der enthaltenen Klassifikation.

#### D5 [NEBEN] Legende zeigt Tiefenfarbe bei „300", tatsächliche Farbschwelle liegt bei 200/400
**Stelle:** Markup `index.html:702`, Farbskala Nutzcode `55-59`/`110`, CSS-Gradient `index.html:231`

```html
<div class="depthlabels"><span>0 km</span><span>70</span><span>300</span><span>700+</span></div>
```

**Beweis:** `DEPTH_EXPR` (Zeile 110) und `colorForDepth` (Zeile 56) haben
Stopps `[0,70,200,400,700]`, also 200 = gelb, 400 = cyan. Die Legende
beschriftet den mittleren Bereich mit `300` (und lässt 200/400 aus); der
CSS-Gradient verteilt die fünf Farben zudem gleichmäßig, nicht proportional
zu den km-Werten. Der Nutzer liest aus der Legende eine falsche Tiefenzuordnung.

#### D6 [NEBEN] Kaputtes `</code ...>` im Info-Panel verschluckt Methodentext
**Stelle:** Markup `index.html:632`

```html
<li><b>Seismische Energie</b> (Gutenberg–Richter): <code>E = 10^(1,5·M + 4,8)</code in Joule; Umrechnung in TNT-Äquivalent (1 t TNT = 4,184 GJ).</li>
```

**Beweis (Playwright DOM-Parse der echten Markup-Datei):** Der sichtbare
`li`-Text endet bei `...E = 10^(1,5·M + 4,8)`; `in Joule; Umrechnung ... 4,184 GJ).`
fehlt vollständig (`joulePresent: false`). Der HTML-Tokenizer liest
`</code in Joule; ... </li>` als ein fehlerhaftes End-Tag mit Attributen und
verschluckt den Rest bis zum nächsten `>`. Korrekt wäre `</code> in Joule; ...`.

---

### 3.3 Karten- und Interaktionsverhalten

#### K1 [KRITISCH] Tabellen-Klick und Popup-„Fokus" konvertieren USGS-IDs mit `Number()` → alle Klicks laufen ins Leere
**Stelle:** `index.html:1329-1331` und `1062-1064` (Nutzcode)

```js
// 1331
const q=state.quakeIndex.get(Number(tr.dataset.id)); if(q) openQuakePopup(q,true);
// 1064
if(b){ const q=state.quakeIndex.get(Number(b.dataset.focus)); if(q) map.flyTo(...); }
```

**Beweis:** `state.quakeIndex` ist mit den String-IDs aus `mapFeedFeature`
(`id:f.id`) bzw. `embeddedQuakes` (`id:a[0]`) befüllt. Alle 817 eingebetteten
IDs sind alphanumerisch (0 numerische; Beispiele `hv75084272`, `ci41589704`,
`us7000u616`). Playwright:
`state.quakeIndex.get('hv75084272')` → Treffer;
`state.quakeIndex.get(Number('hv75084272'))` → `undefined/NaN`.
**Fehlersituation:** Klick auf eine Tabellenzeile öffnet kein Popup und fliegt
nicht hin; der 🎯-Fokus-Button in jedem Quake-Popup bewirkt nichts. Beide
zentralen Interaktionen sind für reale USGS-IDs komplett funktionslos. (Die
Karten-Klick-Pfade nutzen dagegen direkt `e.features[0].properties.id`, daher
funktioniert nur der Klick auf den Kartenkreis.)

#### K2 [NEBEN] Schwarm-Zentroid/Durchmesser rechnet Längengrade arithmetisch – Cluster über der Datumsgrenze werden verworfen
**Stelle:** `index.html:721-728` (Nutzcode)

```js
let cx=0,cy=0,...
for(const m of members){ cx+=m.lat; cy+=m.lon; ... }
cx/=members.length; cy/=members.length;
...
for(const m of members){ const d=haversine(cx,cy,m.lat,m.lon); ... }
if(2*rKm > maxDiamKm){ skippedDiam++; continue; }
```

**Beweis:** Zwei Beben bei `lat=-20, lon=179` und `lat=-20, lon=-179` liegen
per Haversine nur 208,98 km auseinander. Der arithmetische Mittelwert
`cy=(179+(-179))/2=0` setzt den Zentroid bei `lon=0`; `haversine(-20,0,-20,179)`
= 15.565,96 km, also `2*rKm > 150` → der Cluster wird als „regionale Sequenz"
verworfen. Das trifft reale Schwarmregionen an der Datumsgrenze (Tonga, Fiji,
Kermadec). Korrekt wäre zirkulärer Mittelwert (Vektor-/Winkelmittel) bzw.
Antimeridian-Normalisierung.

#### K3 [NEBEN] Schließen des Popups löscht Auswahlmarkierung nicht
**Stelle:** `index.html:984-990`, `1401` (Nutzcode)

```js
function openQuakePopup(q, fly){
  state.selectedQuakeId=q.id;
  $$('#quakeTableBody tr').forEach(tr=>tr.classList.toggle('sel', tr.dataset.id===String(q.id)));
...
// 1401
else if(e.key==='Escape'){ if(popup)popup.remove(); $('#sidebar').classList.add('collapsed'); ... }
```

**Beweis:** Es gibt keinen `popup.on('close', ...)`-Handler. Der MapLibre-
Close-Button und Escape entfernen nur das Popup; `state.selectedQuakeId`
bleibt gesetzt und die Tabellenzeile behält `.sel`.
**Fehlersituation:** Nach Schließen des Popups bleibt eine Zeile dauerhaft
hervorgehoben, obwohl kein Detail mehr offen ist.

#### K4 [NEBEN] Schalter „Platten & Grenzen anzeigen" schaltet nur Platten, nicht Grenzen
**Stelle:** Markup `index.html:573-574`, Handler Nutzcode `1361`

```js
$('#platesEnabled').addEventListener('change',e=>{
  state.layers.plates=e.target.checked;
  $('#lyPlates').checked=e.target.checked;
  applyLayerSettings();
});
```

**Beweis:** `state.layers.boundaries` bleibt unverändert (Default `true`),
`#lyBoundaries` wird nicht synchronisiert. Die sichtbare Beschriftung
„Platten & Grenzen anzeigen" verspricht beide Layer.
**Fehlersituation:** Nutzer deaktiviert den Schalter im Platten-Panel; die
Plattengrenzen bleiben auf der Karte sichtbar, bis er zusätzlich den
separaten Schalter im Ebenen-Panel findet.

---

### 3.4 Filter / Suche / Zeiträume

#### Z1 [WICHTIG] Bei aktivem Zeitraffer rechnen KPIs und Chips weiter mit Echtzeit statt Timeline-Cursor
**Stelle:** `index.html:527-530` gegenüber `582-585` bzw. `602-608` (Nutzcode)

```js
// 527-530
if (state.timeline.active){
  const tf = Object.assign({}, f, { hours: TIMELINE_WINDOW_H });
  state.filtered = filterQuakes(state.quakes, tf, state.timeline.cursor)
    .filter(q=>q.time <= state.timeline.cursor);
}
// 582/602
const now = (state.offline && state.snapshotRef) ? state.snapshotRef : state.refNow;
const d24 = now-86400e3, d7 = now-7*86400e3;
```

**Beweis (Playwright):** Ein Beben 3 Tage alt, Timeline aktiv mit Cursor in
dessen Nähe → `state.filtered=["old"]`, aber `kpi24="0"`, `chip24="0"`,
`kpiMax="M 6,5"`. Der Timeline-Cursor wird von `renderKPIs()`/`updateChips()`
nicht berücksichtigt. Zusätzlich fehlt in `last24`/`last7` ein oberes
Zeitlimit (`q.time <= now`), sodass relativ zum Cursor in der Zukunft liegende
Einträge mitzählen (der Filter in Zeile 530 kappt dagegen korrekt).
**Fehlersituation:** Nutzer scrollt im Zeitraffer zu einem Ereignis-Cluster;
Karte/Liste/Histogramm zeigen den historischen Stand, KPI-Panel und Chips
zeigen weiter die 24-h-/7-Tage-Zahlen von jetzt. Die in Runde 2 hergestellte
Zeitbasis-Gleichheit gilt nur für Live/Demo, nicht für den Zeitraffer.

#### Z2 [NEBEN] Timeline-Aus nach <60 s und erneutes Einschalten stellt alten Cursor wieder her
**Stelle:** `index.html:1097-1105`, `1069-1074`, `1205` (Nutzcode)

```js
// 1103-1104
if(active){ tlSetRange(); state.timeline.cursor=Number($('#tlSlider').value); }
else { stopPlay(); state.timeline.cursor=Date.now(); }
// 1072
if(!state.timeline.active) sl.value=max;
```

**Beweis:** `setTimeline(false)` setzt `state.timeline.cursor=Date.now()`, aber
nicht `sl.value`. `tlSetRange()` setzt den Slider nur zurück, wenn
`!state.timeline.active` – und wird im inaktiven Zustand erst wieder vom
1-Minuten-Tick (`tickClock` Zeile 1205) aufgerufen. Wird der Zeitraffer
innerhalb dieser Minute erneut aktiviert, setzt Zeile 1103 den Cursor auf den
alten `slider.value` zurück. Browser-Check der Range-Input-Semantik bestätigt,
dass `value` ohne explizite Zuweisung erhalten bleibt.
**Fehlersituation:** Zeitraffer aus → sofort wieder ein → Cursor springt auf
die zuletzt betrachtete Zeit statt auf „jetzt"; nach bis zu 60 s wäre es
automatisch korrigiert.

#### Z3 [KOSMETISCH] Tiefenchip „Tief >300 km" enthält auch exakt 300,0 km
**Stelle:** Markup `index.html:465`, Filter Nutzcode `520-521`

```html
<button class="chip" data-dmin="300" data-dmax="9999">Tief &gt;300 km</button>
```
```js
q.depth >= f.dMin && q.depth < f.dMax
```

**Beweis:** `data-dmin=300` und `>=` bedeuten 300,0 km ist enthalten, obwohl
die Beschriftung `>300` lautet; gleichzeitig ist 300 in „Mittel 70–300"
(`dMax=300`, `<`) ausgeschlossen. Korrekt wäre `dMin=300.0001` bzw. Label
`≥300 km`/`ab 300 km`.

---

### 3.5 Barrierefreiheit / Bedienbarkeit

#### A1 [WICHTIG] Formularbedienelemente haben keine programmatischen Namen; Tabs/Chips keinen Auswahlzustand für Screenreader
**Stelle:** Markup `index.html:421-425` (Tabs), `442`/`446` (qSearch/qMinMag),
`504` (swRadius), `520`/`543`/`574`/`578` (Switches), `682-688` (Layer-Switches),
`718` (tlSlider); Handler setzen nur CSS-Klassen (`1318-1325`, `1347-1350`, `604`)

```html
<label class="sw"><input type="checkbox" id="lyPlates" checked><span class="tr"></span></label>
```
```html
<div class="label">Mindest-Magnitude <b id="qMinMagVal">M 0,0</b></div>
<input type="range" id="qMinMag" min="0" max="9" step="0.1" value="0">
```

**Beweis (Playwright auf Original-Markup):**
- Alle 11 Checkboxen: zugeordnetes `<label>` hat `textContent.trim() === ""`
  (nur Input + leerer Knob-Span), kein `aria-label`, kein `title`. Der
  sichtbare Text `.sl` steht außerhalb des `<label>`.
- Alle 6 Range-Inputs und beide Suchfelder: `labels.length === 0`, kein
  `aria-label`; die Suchfelder haben nur `placeholder`, der kein dauerhafter
  Name ist und beim Tippen verschwindet.
- Tabs `<nav class="tabs">` mit 5 `<button class="tab">`: kein `role="tab"`,
  `aria-selected`, `aria-controls`; aktive Klasse wird nur visuell getauscht.
- Zeit-/Tiefen-/Vulkanstatus-Chips setzen nur `classList` `active`/`on`,
  kein `aria-pressed`.

**Fehlersituation:** Screenreader liest „Checkbox" ohne Zweck, „Slider" ohne
Bezeichnung und kann bei Tabs/Filter-Chips den aktiven Zustand nicht
erkennen.

#### A2 [WICHTIG] Tabellenzeilen/Listenkarten sind nur per Maus bedienbar; Leertaste wird bei aktivem Zeitraffer global abgefangen
**Stelle:** `index.html:1329-1332` (Tabelle), `1340-1343` (Schwarmkarten),
`1351-1359` (Vulkankarten), `1363-1366` (Plattenkarten), `768` (Schwarmmarker),
`1396-1401` (Global-Keydown)

```js
$('#quakeTableBody').addEventListener('click', e=>{
  const tr=e.target.closest('tr[data-id]'); if(!tr) return;
  const q=state.quakeIndex.get(Number(tr.dataset.id)); ...
});
...
document.addEventListener('keydown',e=>{
  if(e.target.matches('input,select,textarea')) return;
  ...
  else if(e.key===' '&&state.timeline.active){ e.preventDefault(); state.timeline.playing?stopPlay():startPlay(); }
```

**Beweis:** Generierte `<tr>`-Zeilen (Zeile 570-574) und `.listcard`-Divs
(Zeile 823-830, 865-870) haben weder `tabindex` noch `role="button"` noch
`keydown`-Handler; `closest`-Click hört nur auf Klick. Die Schwarmmarker
(Zeile 767-769) sind Div-Elemente mit `addEventListener('click')`.
Zusätzlich matcht die globale Tastaturprüfung weder `button` noch `a`:
Fokussiert der Nutzer im aktiven Zeitraffer z. B. den CSV-Button und drückt
Leertaste, verhindert `preventDefault()` die Button-Auslösung und startet
stattdessen Play/Pause.
**Fehlersituation:** Tastatur-Nutzer können Tabellen-/Vulkan-/Plattenzeilen
nicht öffnen und verlieren bei aktivem Zeitraffer die Leertasten-Aktivierung
aller Buttons (außerhalb von `input/select/textarea`).

#### A3 [NEBEN] Sichtbarer Fokus fehlt bei Range-Slidern/Switches; `--faint`-Text verfehlt WCAG-AA-Kontrast
**Stelle:** CSS `index.html:15`, `119`, `126`, `231`; Verwendung z. B. `90`, `165`, `211`

```css
--faint:#5c7089;
input[type=range]{... outline:none}
.sw input{opacity:0;width:0;height:0;position:absolute}
```

**Beweis:** `#5c7089` auf `--card #121a26` hat Kontrast 3,44:1, auf
`--panel #0f1620` 3,58:1 (WCAG-AA für normalen Text verlangt 4,5:1). Der
Farbwert wird u. a. für 9-10,5-px-Texte (`.kchip .l`, `.depthlabels`, `.ks`,
`.hint`, `.lc-s`-Metadaten) verwendet. Range-Slider entfernen den Outline
ohne `:focus-visible`-Ersatz; `.sw input` ist 0×0 und transparent, der
Fokusring des nativen Checkbox ist unsichtbar.
**Fehlersituation:** Tastaturnutzer sehen bei Slidern/Switches nicht, wo der
Fokus steht; kleine graue Labels sind für sehbehinderte Nutzer schlecht lesbar.

---

### 3.6 Sicherheit

#### S1 [KRITISCH] Attribut-Injektion/XSS über `safeUrl()` + unescaped `href` im Quake-Popup
**Stelle:** `index.html:505-512` und `980` (Nutzcode; Datei 1304-1311, 1779)

```js
function safeUrl(url){
  if(!url) return '';
  try{
    const parsed=new URL(url);
    if(parsed.protocol==='https:'||parsed.protocol==='http:') return url;
  }catch(e){}
  return '#';
}
...
<a class="btn primary" href="${safeUrl(q.url)}" target="_blank" rel="noopener">Bei USGS öffnen ↗</a>
```

**Beweis (Node + Playwright):**
`new URL('https://x.com/"><img src=x onerror=alert(1)>')` wirft nicht – der
Parser akzeptiert die Zeichen, kodiert sie nur in `parsed.href`
(`https://x.com/%22%3E%3Cimg...`). `safeUrl()` prüft aber nur
`parsed.protocol` und gibt den **rohen Originalstring** zurück. Im Popup-Href
wird er ohne `escapeHtml()` eingesetzt. Playwright:
`quakePopupHTML({url:'https://x.com/"><img src=x onerror=alert(1)>', ...})`
erzeugt im DOM 1 `<img>` mit `onerror="alert(1)"`
(Snippet: `href="https://x.com/"><img src=x onerror=alert(1)>`).
**Fehlersituation:** `q.url` kommt aus dem USGS-Feed (JSON) bzw. lokalen
`feeds.json`. Ein manipulierter/fehlerhafter Feed-Eintrag mit `url` wie
`https://…/"><img src=x onerror=…>` reicht für XSS beim Öffnen des Popups
(MapLibre `popup.setHTML(quakePopupHTML(q))`). Die Tests decken nur
`javascript:`/`data:` ab und testen keine Quote-/Markup-Payload.

#### S2 [NEBEN] Eingebettete Vulkan-/Plattenfelder werden unescaped in `innerHTML`/`setHTML` geschrieben
**Stelle:** `index.html:826-827` (Vulkanliste), `839-849` (Vulkan-Popup),
`868-869` (Plattenliste), `1038` (Platten-Tooltip), `1056` (Vulkan-Tooltip)

```js
// 826-827
<div class="lc-t">${flagEmoji(v.cc)} ${v.name}</div>
<div class="lc-s">${v.country} · ${v.type||'Vulkan'} · letzter Ausbruch: ${last}</div>
// 839
<div class="pop-place">${flagEmoji(v.cc)} ${v.name}</div>
// 1038
showTip(`<span class="pn">${f.properties.name}</span><br><span class="pc">Platten-Code: ${f.properties.code} · PB2002</span>`, ...)
```

**Beweis:** Keine `escapeHtml()`-Aufrufe an diesen Stellen; `showTip()` und
`volcanoPopupHTML()` landen per `innerHTML`/`setHTML` im DOM. Aktuell sind
die Werte statisch in `index.html` eingebettet; eine Prüfung der 1209
Vulkannamen fand nur Apostrophe (`Kick 'em Jenny`, `Hunga Tonga-Hunga Ha'apai`),
keine `<`/`>`-Payload. Die Felder sind also derzeit nicht remote
angreifbar, aber die Sicherheitsgrenze ist inkonsistent (Quakes escapen,
Vulkane/Platten nicht). Bei einem fehlerhaften Snapshot-Rebuild oder
manipulierter Datei entsteht XSS; Fix ist `escapeHtml()` an allen Stellen.

---

### 3.7 Robustheit

#### R1 [WICHTIG] Offline-/Stale-Fehlerpfad: falscher Bannertext, 12-s-Toast alle 15 s, unbegrenzt wachsendes `feedErrors`
**Stelle:** Markup `index.html:672`; Nutzcode `1110-1123`, `1145-1168`, `305`, `328-350`, `1206`

```html
<!-- 672 -->
<div id="offlineBanner">⚠️ <b>Demo-Modus aktiv:</b> Es werden die eingebetteten Beispieldaten vom <span id="offlineGen">–</span> angezeigt. ...</div>
```
```js
// 1117-1121
if(on){
  nextRefreshAt = Date.now()+FAIL_RETRY_MS; // 15_000
...
// 1159-1162 (stale = Live-Daten vorhanden, Abruf fehlgeschlagen)
state.stale = true;
$('#offlineBanner').style.display='block';
$('#offlineGen').textContent = 'letzter Live-Stand: ' +
  new Date(state.lastRefresh || Date.now()).toLocaleString('de-DE');
...
// 1167
toast(`⚠️ <b>Live-Abruf fehlgeschlagen</b> (${detail}) – ...`,'err',12000);
```

**Beweis:**
1. **Falscher Banner:** Im Stale-Zweig bleibt der statische Bannertext
   „Demo-Modus aktiv ... eingebettete Beispieldaten" stehen, während
   `#offlineGen` in denselben Satz „letzter Live-Stand: <Datum>" einsetzt →
   „Demo-Modus aktiv: Es werden die eingebetteten Beispieldaten vom letzter
   Live-Stand: ... angezeigt." Gleichzeitig sind gar keine Demo-Daten aktiv
   (`state.offline=false`).
2. **Toast-Spam:** Jeder Fehlschlag ruft `setRefreshError(true)` (setzt
   `nextRefreshAt = jetzt + 15 s`) und danach **immer** `toast(..., 12000)`.
   `tickClock()` (Zeile 1206) startet bei `Date.now() >= nextRefreshAt` ein
   neues `doRefresh()`. Im Offline-Zustand (z. B. `file://`, DNS-Fehler, kein
   LAN) läuft damit alle 15 s ein neuer Abruf, während der vorherige Toast
   noch 12 s sichtbar ist → nahezu dauerhafte Toast-Kette; der Abruf wird
   nicht gedämpft/gebündelt. Es gibt keinen In-Flight-Schutz gegen
   überlappende Aufrufe (Retry-Button Zeile 1310 und Timer).
3. **`feedErrors` wächst unbegrenzt:** Jeder `fetchJson`-Fehlschlag pusht
   (`328`, `330`), lokale/Feed-Fehler pushen (`342`, `350`), `doRefresh` pusht
   (`1127`); bei Erfolg wird das Array nie geleert oder gekappt.

**Fehlersituation:** Nutzer ohne Internet sieht im Demo-Modus im Dauerbetrieb
alle 15 s einen neuen roten Fehler-Toast und einen unaufhörlichen
Netzwerk-Retry-Sturm; bei vorher vorhandenen Live-Daten steht zusätzlich die
falsche „Demo-Modus"-Erklärung im Banner.

#### R2 [NEBEN] [UNVERIFIZIERT] Ein einzelnes kaputtes Feature in einem direkten Feed verwirft alle drei Feeds
**Stelle:** `index.html:343-351`, `298-303` (Nutzcode)

```js
const [a,b,c] = await Promise.allSettled([...]);
for (const res of [a,b,c]){
  if(res.status==='fulfilled' && res.value && res.value.features){ out.push(...res.value.features.map(mapFeedFeature)); ok++; }
```

**Beweis:** `mapFeedFeature` greift ohne Guard auf `f.geometry.coordinates`
zu (Zeile 299). Ein Feature mit fehlender/`null`-Geometrie wirft innerhalb
des `for`-Loops; dieser Loop liegt nicht in einem `try/catch`. Daher lehnt
`fetchFeeds()` ab, `doRefresh()` fängt das als Gesamtfehler ab und verwirft
auch die beiden anderen erfolgreich geladenen Feeds. Ob USGS tatsächlich
jemals ein solches Feature liefert, ist **[UNVERIFIZIERT]**; der Code-Pfad
ist durch Lesen belegt.

---

### 3.8 Code-Qualität

#### C1 [NEBEN] Tote Rückgabewerte/Diagnosefelder – verhindern zugleich eine Frischeprüfung
**Stelle:** `index.html:334-354`, `340`, `1127-1132` (Nutzcode)

```js
function fetchFeeds(){
  const out=[]; let ok=0;
  ...
  if (local.features.length){ ... ok=3; if (local.generated) window.__feedGenerated = local.generated; }
  ...
  return { quakes: out, ok };
}
```

**Beweis:** `ok` wird lokal gepflegt, zurückgegeben und nirgends ausgewertet
(`doRefresh` prüft nur `res.quakes.length`). `window.__feedGenerated` wird
gesetzt und nirgends gelesen; `generated_epoch_ms` aus `fetch_usgs.py` wird
gar nicht erst übernommen. Das ist nicht nur toter Code, sondern die
konkrete Ursache von F1 (Herkunft/Alter gehen verloren).

#### C2 [NEBEN] `pillarInfoText()` beschreibt gekappte Säulen als „ohne Tiefensäule"
**Stelle:** `index.html:451-455` vs. `441-449` (Nutzcode)

```js
function pillarInfoText(total, shown){
  if(!total) return '';
  return shown < total
    ? `${shown} von ${total} Saeulen (+${total-shown} weitere Erdbeben ohne Tiefensaeule)`
    : `${shown} Saeulen`;
}
```

**Beweis:** `total` ist die Anzahl der *eligiblen* Beben (`magKnown===true &&
mag>=4.5`), `shown` ist `min(total, MAX_SAEULEN)`. Die Differenz entsteht in
erster Linie durch das Kappen auf 200 Säulen, nicht dadurch, dass diese Beben
keine Tiefensäule hätten. Text sollte z. B. „(+N weitere wegen Limit nicht
dargestellt)" lauten.

#### C3 [KOSMETISCH] Vulkan-Farben doppelt als Literale in `ensureVolcanoIcons()`
**Stelle:** `index.html:111` (`VOLC_COLORS`) und `175-176` (Nutzcode)

```js
const VOLC_COLORS = {aktiv:'#ff4d4f', historisch:'#fbbf24', holozan:'#60a5fa', pleistozan:'#64748b'};
...
const defs = { aktiv:'#ff4d4f', historisch:'#fbbf24', holozan:'#60a5fa', pleistozan:'#64748b' };
```

**Beweis:** Beide Werte sind aktuell identisch, aber Änderungen an
`VOLC_COLORS` ändern nicht die Icon-Farben. `ensureVolcanoIcons` sollte
`VOLC_COLORS` direkt iterieren; das ist eine kleine, konkrete
Konsistenzverbesserung (keine reine Formatierung).

---

## 4. TOP 7 MASSNAHMEN (nach Nutzen/Aufwand)

> Aufwand: **S** ≤ ~30 Min. / wenige Zeilen; **M** ~1–3 Std. inkl. Tests;
> **L** größerer Umbau. Jede Maßnahme ändert sichtbares Verhalten und ist
> per Regressionstest eindeutig prüfbar.

### TOP 1 – [S] Attribut-Injektion in `safeUrl()`/Popup-Link schließen (S1)
**Codestelle:** `index.html:509` (Nutzcode; Datei 1308) und `index.html:980`
(Nutzcode; Datei 1779)

**Alter Code:**
```js
if(parsed.protocol==='https:'||parsed.protocol==='http:') return url;
```
```html
<a class="btn primary" href="${safeUrl(q.url)}" target="_blank" rel="noopener">Bei USGS öffnen ↗</a>
```
**Neuer Code:**
```js
if(parsed.protocol==='https:'||parsed.protocol==='http:') return parsed.href;
```
```html
<a class="btn primary" href="${escapeHtml(safeUrl(q.url))}" target="_blank" rel="noopener">Bei USGS öffnen ↗</a>
```
**Verifikation:** Playwright-Test mit
`url='https://x.com/"><img src=x onerror=alert(1)>'` → `quakePopupHTML()`
in ein `<div>` einfügen: vorher `querySelectorAll('img').length === 1`;
nachher `0`, `href` enthält `%22%3E` und normaler Test
`safeUrl('https://example.org/x') === 'https://example.org/x'` bleibt grün.
Zusätzlich Payload `https://example.org/" onmouseover="alert(1)` → kein
`onmouseover`-Attribut. Wird die Änderung zurückgenommen, schlägt der
Img-Test sofort fehl.

### TOP 2 – [S] `magKnown`/`depthKnown` im Offline-Snapshot befüllen (D1)
**Codestelle:** `index.html:140-143` (Nutzcode; Datei 939-942)

**Alter Code:**
```js
function embeddedQuakes(){
  return (EMBED.quakes||[]).map(a=>({ id:a[0], time:a[1], lat:a[2], lon:a[3], place:a[4], mag:a[5],
    depth:a[6], tsu:a[7], net:a[8], url:a[9], alert:a[10], swarm:-1 }));
}
```
**Neuer Code:**
```js
function embeddedQuakes(){
  return (EMBED.quakes||[]).map(a=>{
    const magKnown = a[5]!=null && a[5]!=='' && Number.isFinite(+a[5]);
    const depthKnown = a[6]!=null && a[6]!=='' && Number.isFinite(+a[6]);
    return { id:a[0], time:a[1], lat:a[2], lon:a[3], place:a[4],
      mag:(magKnown?+a[5]:0), magKnown, depth:(depthKnown?+a[6]:0), depthKnown,
      tsu:a[7], net:a[8], url:a[9], alert:a[10], swarm:-1 };
  });
}
```
**Verifikation:** Mit `EMBED.quakes=[['hv1', now-3600e3, 19, -155, 'Hawaii',
5.4, 34.1, 0, 'hv', 'https://e', '']]` `loadEmbedded()` + `applyFilters()` +
`renderKPIs()` ausführen: nach Fix Tabelle `5,4`/`34,1 km`, `kpiMax=M 5,4`,
`kpiEnergy > 0,0 t`, `buildPillarFeatures(...).total === 1`, CSV enthält
`5,4;34,1`; vor Fix `unbekannt`/`0,0 t`/`0`. Der Test fällt bei Rücknahme
sofort.

### TOP 3 – [S] Alphanumerische IDs nicht durch `Number()` zerstören (K1)
**Codestelle:** `index.html:1331` und `index.html:1064` (Nutzcode; Datei
2130, 1863)

**Alter Code:**
```js
// Tabelle
const q=state.quakeIndex.get(Number(tr.dataset.id)); if(q) openQuakePopup(q,true);
// Popup-Fokus
if(b){ const q=state.quakeIndex.get(Number(b.dataset.focus)); if(q) map.flyTo(...); }
```
**Neuer Code:**
```js
// Tabelle
const id=tr.dataset.id;
const q=state.quakeIndex.get(id) || state.quakeIndex.get(Number(id));
if(q) openQuakePopup(q,true);
// Popup-Fokus
if(b){
  const id=b.dataset.focus;
  const q=state.quakeIndex.get(id) || state.quakeIndex.get(Number(id));
  if(q) map.flyTo(...);
}
```
**Verifikation:** Quake mit `id:'hv75084272'` anlegen, Tabellenzeile klicken:
`openQuakePopup`/`state.selectedQuakeId` muss gesetzt werden; im Popup
`[data-focus]` klicken: `map.flyTo`-Stub muss aufgerufen werden. Mit
`Number()` bleiben beide Aufrufe aus. Zusätzlicher Test mit rein numerischer
ID (`'123'`) prüft den Fallback.

### TOP 4 – [M] Offline-/Stale-Fehlerpfad: ehrlicher Bannertext + gedrosselter Retry/Toast (R1)
**Codestelle:** Markup `index.html:672`; Nutzcode `index.html:1110-1123`,
`1128-1133`, `1145-1168` (Datei 1909-1922, 1952-1967)

**Alter Code (Auszug):**
```html
<div id="offlineBanner">⚠️ <b>Demo-Modus aktiv:</b> Es werden die eingebetteten Beispieldaten vom <span id="offlineGen">–</span> angezeigt. ...</div>
```
```js
// setRefreshError(true)
nextRefreshAt = Date.now()+FAIL_RETRY_MS; // 15 s
...
// stale-Zweig
$('#offlineGen').textContent = 'letzter Live-Stand: ' + new Date(...).toLocaleString('de-DE');
...
// danach immer
toast(`⚠️ <b>Live-Abruf fehlgeschlagen</b> ...`,'err',12000);
```
**Neue Logik:**
```html
<div id="offlineBanner">
  <span id="offlineMsg">⚠️ <b>Demo-Modus aktiv:</b> Es werden die eingebetteten Beispieldaten vom <span id="offlineGen">–</span> angezeigt.</span>
  <button ... id="retryBtn">...</button>
</div>
```
- Im **Offline-Zweig** (`state.offline===true` bzw. `loadEmbedded()`):
  `offlineMsg` auf den Demo-Text setzen (mit `escapeHtml(EMBED.generated||'unbekannt')`),
  Badge `DEMO`.
- Im **Stale-Zweig** (`state.offline===false`):
  ```js
  $('#offlineMsg').innerHTML = '⚠️ <b>Veralteter Live-Stand:</b> Es werden die zuletzt geladenen Live-Daten vom ' +
    escapeHtml(new Date(state.lastRefresh || Date.now()).toLocaleString('de-DE',{timeZone:'Europe/Vienna'})) + ' angezeigt.';
  ```
  Badge `ALT`, `liveDot.off`.
- **Retry/Toast:** Top-Level `let refreshFailCount=0, lastFailToastAt=0;` Anlegen.
  Bei Erfolg `refreshFailCount=0; feedErrors.length=0;`.
  Bei Fehlschlag `refreshFailCount++;` und
  `nextRefreshAt = Date.now() + Math.min(120000, FAIL_RETRY_MS * Math.pow(2, refreshFailCount-1));`
  (Backoff 15/30/60/120 s). Toast nur noch, wenn
  `Date.now()-lastFailToastAt > 60000`; danach `lastFailToastAt=Date.now()`.
  `feedErrors` auf die letzten 20 Einträge kappen (`if(feedErrors.length>20) feedErrors.shift()`).
- **Verifikation:** In Playwright `fetchFeeds = async()=>{throw new Error('offline')}`
  setzen und `doRefresh()` dreimal aufrufen (Timer/`nextRefreshAt` prüfen):
  vorher 3 `.toast`-Elemente, Banner sagt „Demo-Modus" obwohl `state.offline=false`;
  nachher 1 Toast, `nextRefreshAt` wächst (≥30 s), `offlineMsg` enthält
  „Veralteter Live-Stand", und im echten Offline-Demo-Fall enthält
  `offlineMsg` weiterhin „Demo-Modus". Der Test schlägt bei Rücknahme der
  Toast-Drosselung oder der Banner-Unterscheidung fehl.

### TOP 5 – [M] Alter des lokalen Caches/Von-USGS-Fallback berücksichtigen (F1)
**Codestelle:** `index.html:333-354` und `1127-1137` (Nutzcode; Datei
1132-1153 und 1926-1936)

**Alter Code (Kern):**
```js
const local = await fetchJson(LOCAL_FEED, 12000);
if (local && local.features && local.features.length){
  out.push(...local.features.map(mapFeedFeature)); ok=3;
  if (local.generated) window.__feedGenerated = local.generated;
}
...
if(!out.length){ /* USGS direkt */ }
...
return { quakes: out, ok };
```
**Neue Logik:**
```js
const CACHE_MAX_AGE_MS = 25*60*1000; // Cron 10 min + Toleranz
let localMeta = null;
try{
  const local = await fetchJson(LOCAL_FEED, 12000);
  if (local && local.features && local.features.length){
    const genMs = Number(local.generated_epoch_ms) || Date.parse(local.generated || '') || 0;
    const ageMs = genMs ? Date.now()-genMs : Infinity;
    if (ageMs <= CACHE_MAX_AGE_MS){
      out.push(...local.features.map(mapFeedFeature));
      localMeta = { source:'local', generated:genMs, stale:false };
    } else {
      localMeta = { source:'local-stale', generated:genMs, stale:true,
        data: local.features.map(mapFeedFeature) };
    }
  }
}catch(e){ ... }
// Lokalen Cache nur bei Frische direkt nutzen; sonst zuerst USGS versuchen.
if (!out.length && !localMeta){ /* Promise.allSettled USGS */ }
if (!out.length && localMeta){
  out.push(...(localMeta.data || localMeta.quakes || localMeta)); // lokale Daten als Notfall-Fallback
  return { quakes: out, ok:1, source:'local-stale', generated:localMeta.generated, stale:true };
}
return { quakes: out, ok:3, source: localMeta?.source || 'usgs', generated: localMeta?.generated || 0, stale:false };
```
Wichtig in `doRefresh()` (Erfolgszweig): `state.lastRefresh = res.generated || Date.now();`
`state.stale = res.stale === true;` (bei stale Cache Badge `ALT`, Banner
„Server-Cache vom <Datum> (veraltet)"), nicht pauschal `LIVE`.
**Verifikation:** Test mit `fetchJson`-Stub: lokale Antwort mit
`generated_epoch_ms = Date.now()-3*86400e3` und einem Feature, USGS-Stub
wirft → vor Fix `state.stale===false`, Badge `LIVE`; nach Fix
`state.stale===true`, Badge `ALT`, Banner nennt Cache-Datum. Zweiter Fall:
lokaler Cache alt, USGS liefert frisches Feature → nach Fix wird das
USGS-Feature verwendet, nicht der Cache. Bei Rücknahme schlägt Test 1 fehl.

### TOP 6 – [M] Unbekannte Werte nicht als 0 in Filter/Karte/Histogramm/Säulen verwenden (D2)
**Kernstelle:** `index.html:520-521` (Nutzcode; Datei 1319-1320)

**Alter Code:**
```js
q.mag >= f.minMag && q.time >= t0 && q.time <= t1 &&
q.depth >= f.dMin && q.depth < f.dMax &&
```
**Neue Logik:**
```js
const magOk = q.magKnown ? q.mag >= f.minMag : (f.minMag === 0);
const depthAll = f.dMin === 0 && f.dMax >= 9999;
const depthOk = q.depthKnown ? (q.depth >= f.dMin && q.depth < f.dMax) : depthAll;
return list.filter(q => magOk && q.time >= t0 && q.time <= t1 && depthOk &&
  (!search || norm(q.place).includes(search)));
```
Zusätzlich an den weiteren Stellen:
- `drawHist()` Zeile 621: `if(!q.magKnown) continue;` (unbekannte nicht in
  `<1`-Bin werfen; optional separaten Zähler anzeigen).
- `buildPillarFeatures()` Zeile 445: `q.magKnown === true && q.depthKnown === true && q.mag >= 4.5`.
- `quakePopupHTML()` Zeile 972: Farbe `q.depthKnown ? colorForDepth(q.depth) : '#64748b'`.
- Karten-Layer `quake-circles` 246-247 / `quake-heat` 235-236: MapLibre-
  `case` auf `['==', ['to-boolean', ['get','depthKnown']], true]` mit
  `DEPTH_EXPR` sonst `'#64748b'`, und `magKnown`-Fallback-Radius/Heat-Weight 0.
- `renderList()` 553: unbekannte Tiefe ans Ende sortieren
  (`(b.depthKnown?b.depth:-1)-(a.depthKnown?a.depth:-1)`).
**Verifikation:** Playwright mit
`{mag:0,magKnown:false,depth:0,depthKnown:false}`:
`filterQuakes(...,{dMin:0,dMax:70})` muss `[]` liefern (vorher 1);
`buildPillarFeatures([...]).total === 0`; `quakeFC` feature property
`depthKnown===false`; Histogramm-Test mit einem unbekannten + einem M3-Beben
prüft, dass nur der M3-Bin belegt ist; Popup-Farbe ist `#64748b` statt rot.
Rücknahme lässt Filter-/Säulentests scheitern.

### TOP 7 – [S] KPIs/Chips an den Timeline-Cursor koppeln (Z1)
**Codestelle:** `index.html:582-585` und `index.html:602-608` (Nutzcode;
Datei 1381-1384 und 1401-1407)

**Alter Code:**
```js
// renderKPIs
const now = (state.offline && state.snapshotRef) ? state.snapshotRef : state.refNow;
const d24 = now-86400e3, d7 = now-7*86400e3;
const last24 = state.quakes.filter(q=>q.time>=d24);
const last7  = state.quakes.filter(q=>q.time>=d7);
// updateChips
const now = (state.offline && state.snapshotRef) ? state.snapshotRef : state.refNow;
...
const last7 = state.quakes.filter(q=>q.time>=now-7*86400e3);
```
**Neue Logik (beide Funktionen):**
```js
const now = state.timeline.active
  ? state.timeline.cursor
  : ((state.offline && state.snapshotRef) ? state.snapshotRef : state.refNow);
const d24 = now-86400e3, d7 = now-7*86400e3;
const last24 = state.quakes.filter(q=>q.time>=d24 && q.time<=now);
const last7  = state.quakes.filter(q=>q.time>=d7  && q.time<=now);
// updateChips:
$('#chip24h').textContent = NF.format(state.quakes.filter(q=>q.time>=now-86400e3 && q.time<=now).length);
const last7chip = state.quakes.filter(q=>q.time>=now-7*86400e3 && q.time<=now);
```
**Verifikation:** Playwright-Szenario aus Z1: ein Beben 3 Tage alt,
`state.timeline={active:true,cursor:now-3*86400e3+3600e3}`, `applyFilters()`,
`renderKPIs()`, `updateChips()` → nach Fix `kpi24/chip24` zählen das Beben
(im 24-h-Fenster des Cursors) und `kpiMax/chipMax` bleiben konsistent; ein
Beben nach dem Cursor wird in 24h/7d nicht mitgezählt. Mit altem Code ist
`kpi24=0` während `state.filtered` das Ereignis enthält; Test schlägt bei
Rücknahme fehl.

---

## 5. VERIFIZIERTE FALSCH-POSITIVE

| Verdacht | Prüfung am aktuellen Code | Ergebnis |
|---|---|---|
| `toast()` rendert Fremd-HTML/XSS ungeschützt | `toast()` Zeile 68 nutzt `sanitizeHtml(msg)` (Whitelist `b,strong,i,em,br,small,span`, nur `class`); Playwright-Test entfernt `<img>`/`<script>` vollständig | **Falsch-Positiv** – nicht erneut beauftragen |
| `alarmCheck()` setzt `q.place` roh in Toast-HTML → XSS | Zeile 1175 geht durch `toast()` → `sanitizeHtml`, `<img>`/`<script>` werden entfernt; nur Whitelist-Tags bleiben (Formatierungsspoofing möglich, kein Skript-XSS) | **Kein XSS-Fund** |
| `refNow` bleibt im Live-Betrieb stehen | `doRefresh()` setzt `state.refNow=Date.now()` bei Erfolg (1130) und Fehlschlag (1146); Tests Runde 2 (F1) prüfen das | **Falsch-Positiv** |
| Offline-Demo fällt aus dem 24h-Filter, weil `snapshotRef` fehlt | `loadEmbedded()` setzt `snapshotRef=newest+1000` (372-375); `applyFilters()` 532, `renderKPIs()` 582, `updateChips()` 602 nutzen ihn | **Falsch-Positiv** (nur Timeline-Pfad Z1 ist anders) |
| Unbekannte Magnitude/Tiefe erscheint als „M 0,0"/„0,0 km" | `renderList()` 571/574, `quakePopupHTML()` 964/972, `quakeTooltipHtml()` 995-996 nutzen `magKnown`/`depthKnown` korrekt | **Falsch-Positiv für Live-/Anzeigepfad**; separat sind D1 (Embedded-Flags fehlen) und D2 (0 in Karte/Filter/Hist/Säulen) real |
| `relTime()` stürzt ohne `Intl.RelativeTimeFormat` | Zeile 15 prüft auf `Intl.RelativeTimeFormat` (`rtf=null`), Fallback-Zweige 34-42 liefern Strings; Test `page_ohne_rtf` grün | **Falsch-Positiv** |
| `safeUrl()` erlaubt `javascript:`/`data:` | Protokollcheck 509 blockt beide (Rückgabe `#`); Tests bestätigen das | **Falsch-Positiv für Protokolle**; Quote-/Attribut-Injektion S1 bleibt real |
| ARIA an Toast/Projektionstasten fehlt | `#toasts` hat `role="status" aria-live="polite"` (Markup 730); `btn2d/btn3d` haben `aria-pressed` (407-408) und `setProjection()` aktualisiert es (1257-1258) | **Falsch-Positiv** |
| Reduced Motion/Kamera-Dauern nicht berücksichtigt | `motionDuration()` 1195, alle Kamera-Dauern nutzen `motionDuration(...)`, CSS `@media (prefers-reduced-motion: reduce)` vorhanden | **Falsch-Positiv** |
| Schwarm-Marker/Labels per `innerHTML` injizierbar | `updateSwarmMarkers()` 758-766 baut per `createElement`/`textContent`; Test Runde 3 bestätigt 0 Elementkinder | **Falsch-Positiv** |
| Clustering/Tiefensäulen/CSV-Schutz/Projektionszentrum fehlen | `quakeSourceOptions` 391-396, `buildPillarFeatures` 441-450, `csvField` 641-650, `setProjection` 1253-1263 + Tests Runde 2/3 vorhanden | **Falsch-Positiv** |
| `plateAt()` behandelt Löcher (Holes) falsch | XOR-Toggle über alle Ringe (904) ergibt für Außenring+Hole korrekt außen=false im Loch | **Falsch-Positiv** für Standard-Polygone; Datumsgrenze bei Schwarmzentroid ist separat K2 |

---

## 6. Abschluss: Was am stärksten drückt

1. **Sicherheit:** `safeUrl()` ist nur ein Protokollfilter, kein
   Attribut-Schutz. Die Kombination `return url` + `href="${safeUrl(q.url)}"`
   ist eine echte XSS-Lücke über Feed-Daten (S1) – mit S-Aufwand behebbar.
2. **Offline-Kernfähigkeit:** Der Demo-Snapshot ist wegen fehlender
   `magKnown`/`depthKnown`-Flags (D1) in der gesamten Liste/KPI/CSV/Säulen
   als „unbekannt" dargestellt, obwohl alle 817 Werte numerisch sind. Zusammen
   mit der fehlenden Demo-Bereinigung beim Reconnect (F2) ist die
   Datenherkunft im Offline-/Reconnect-Pfad nicht vertrauenswürdig.
3. **Interaktion:** Tabellenklick und Popup-Fokus sind für alle realen
   USGS-IDs (`hv…`, `ci…`, `us…`) tot, weil `Number(id)` `NaN` liefert (K1).
4. **Datenaktualität:** Lokaler Cache wird nie auf Alter geprüft (F1),
   Timeline-KPIs laufen an der Timeline vorbei (Z1), und der Fehlerpfad
   erzeugt falschen Bannertext plus 15-s-Toast-Spam (R1).

**Knapp außerhalb der Top 7, aber dringend mitzunehmen:** F2 (Demo-/Alt-Einträge
beim Live-Erfolg entfernen) und D2-Ergänzungen in den Karten-Layern
(`depthKnown`-Fallback). Beide sind mittlerer Aufwand und verhindern, dass
falsche Daten nach einem Reconnect bzw. auf der Karte stehen bleiben.
