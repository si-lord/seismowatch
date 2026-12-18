# Analyse SeismoWatch (R4)

## Kopf

- **Datei:** `/home/silord/projects/seismowatch/index.html`
- **Groesse:** 1,9 MB (1.976.389 Bytes laut Dateisystem)
- **Commit-Stand:** `b19000a` (`fix(a11y): Reduced Motion respektieren, Uhrzeit-Semantik, Swarm-Marker per DOM`), Branch `main`
- **Arbeitsbaum:** sauber (vor diesem Report; dieser Report ist die einzige neue Datei)
- **Analysedatum:** 2026-12-18
- **Methode:** Nur Lesen/Extraktion. Der Nutzcode-Block (Block 3, Datei-Zeilen 800-2244, ~1445 Zeilen) und der kleine Global-Export-Block (Block 4, 2246-2261) wurden per Python extrahiert; der minified MapLibre-Block wurde nicht per grep durchsucht. Markup wurde separat per Zeilennummern geprueft. Keine Aenderung an `index.html`, `fetch_usgs.py`, `tests/` oder anderen Repo-Dateien.

## Legende

- **[KRITISCH]**: Funktion bricht spuerbar oder zeigt aktiv falsche Daten.
- **[WICHTIG]**: Deutlicher Funktions-/Daten-/Bedienfehler, aber nicht totaler Ausfall.
- **[NEBEN]**: Kleinerer Fehler, Inkonsistenz oder Robustheitsluecke.
- **[KOSMETISCH]**: Nur Text/Optik, kein Nutzeneffekt fuer Verhalten/Daten.
- **[UNVERIFIZIERT]**: Verdacht aus Code-Lesen, ohne Laufzeitbeweis.
- **[BEREITS BEHOBEN/UMGESETZT]** (nicht als Befund gewertet): die in der Aufgabe genannten Punkte 1-7 sowie die genannten Feature-/Sicherheitsfixes (Clustering, Pillar-Cap, CSV-Hartung, Offline-Demo, Reduced Motion, Uhr-Semantik, Swarm-Marker per DOM, escapeHtml/sanitizeHtml/safeUrl, Projektion behaelt Center/Zoom). Diese wurden im Code bestaetigt und nicht erneut beauftragt.

---

## 1) Funktionsverhalten / Datenaktualitaet

### [KRITISCH] F-01 - Listen-Klick und Popup-"Fokus" finden kein Beben (USGS-ID wird als Number() geparst)

- **Datei:Zeile:** `index.html:1863`, `index.html:2130` (auch betroffen: Datenmodell `index.html:1101`, `index.html:1159-1164`).
- **Beweis (Code):**
  - Popup-Fokus-Button: `index.html:1863`
    ```js
    if(b){ const q=state.quakeIndex.get(Number(b.dataset.focus)); if(q) map.flyTo({center:[q.lon,q.lat], zoom:6.5, pitch: state.projection==='globe'?60:35, duration:motionDuration(1400)}); }
    ```
  - Tabellen-Klick: `index.html:2128-2131`
    ```js
    $('#quakeTableBody').addEventListener('click', e=>{
      const tr=e.target.closest('tr[data-id]'); if(!tr) return;
      const q=state.quakeIndex.get(Number(tr.dataset.id)); if(q) openQuakePopup(q,true);
    });
    ```
  - IDs werden als String gespeichert/indiziert: `index.html:1101` (`id:f.id` aus USGS-Feature), `index.html:1159` (`state.quakeIndex.set(q.id, q)`).
  - Eingebettete Demo-Daten zeigen alphanumerische IDs: `"hv75084272"`, `"us7000u616"` usw. (EMBED-Quakes im Markup).
- **Warum real:** `Number("hv75084272")` ergibt `NaN`; `Map.get(NaN)` liefert `undefined`. Damit scheitert der Lookup fuer alle realen USGS-IDs (alphanumerisch). Die Karten-Kreis-Klicks funktionieren dagegen, weil `index.html:1818-1819` die ID direkt (`state.quakeIndex.get(id)`) verwendet.
- **Auswirkung:** Klick auf einen Listeneintrag oeffnet kein Popup/kein FlyTo; der "Fokus"-Button im Popup fliegt nicht zum Beben. Kerninteraktion der Liste ist damit kaputt.

### [WICHTIG] F-02 - Zeitraffer im Demo/Offline-Modus zeigt leer, weil der Zeitbereich auf echte "Jetzt"-Zeit statt Snapshot-Zeit gesetzt wird

- **Datei:Zeile:** `index.html:1869-1875`, `index.html:1896-1905`, `index.html:1326-1333`.
- **Beweis (Code):**
  - Zeitbereich/Cursor: `index.html:1869-1875`
    ```js
    function tlSetRange(){
      const max=Date.now(), min=max-7*86400e3;
      const sl=$('#tlSlider'); sl.min=min; sl.max=max; sl.step=3600e3;
      if(!state.timeline.active) sl.value=max;
      state.timeline.cursor=Number(sl.value)||max;
      tlLabels();
    }
    ```
  - Aktivierung setzt Cursor auf Slider-Max: `index.html:1902` (`state.timeline.cursor=Number($('#tlSlider').value);`).
  - Timeline-Filter nutzt Cursor als Bezugszeit mit festem 36h-Fenster: `index.html:1326-1330`
    ```js
    if (state.timeline.active){
      const tf = Object.assign({}, f, { hours: TIMELINE_WINDOW_H });
      state.filtered = filterQuakes(state.quakes, tf, state.timeline.cursor)
        .filter(q=>q.time <= state.timeline.cursor);
    }
    ```
- **Warum real:** Demo-Snapshot-Daten liegen um 2026-12-13 (z. B. `1797186860590` = 2026-12-13 UTC). Bei realem "Heute" 2026-12-18 ergibt `max=Date.now()` ein Fenster ca. 2026-12-18 minus 36h bis 2026-12-18. Die Snapshot-Beben (5 Tage alt) liegen komplett ausserhalb dieses Fensters. Offline-Filter/KPIs nutzen dagegen korrekt `state.snapshotRef` (`index.html:1331`, `index.html:1381`, `index.html:1401`).
- **Auswirkung:** Zeitraffer liefert im Demo/Offline-Modus typischerweise eine leere Karte/Liste, obwohl Daten vorhanden sind.

### [WICHTIG] F-03 - Nach fehlgeschlagenem Live-Abruf wird im "stale/offline-vorhanden"-Pfad kein Re-Filter/KPI-Update ausgefuehrt

- **Datei:Zeile:** `index.html:1945-1968`, `index.html:1996-2006`.
- **Beweis (Code):**
  - `refNow` wird bei Fehlschlag auf echte Jetztzeit gesetzt: `index.html:1945`.
  - Bei vorhandenem Live-Datenbestand, aber fehlgeschlagenem Abruf: `index.html:1957-1967` setzt nur `stale`, Banner/Badge/Text und Toast; kein `applyFilters()`, kein `renderKPIs()`, kein `scheduleSwarms()`.
  - Bei vorhandenem Offline-Demo-Datenbestand (Fehlschlag nach bereits geladenem Demo): `index.html:1952-1956` zeigt nur Banner/Generierungszeit; ebenfalls kein Re-Filter/KPI-Update.
  - Der Takt (`tickClock`) rendert nur Uhr/Countdown und alle 60s die Liste bzw. setzt Timeline-Range neu; er ruft kein `applyFilters()`/`renderKPIs()` auf (`index.html:1996-2006`).
- **Warum real:** Der 24h-/Zeitfensterfilter basiert auf `state.refNow` (`index.html:1313-1333`). Wird `refNow` aktualisiert, aber `state.filtered` nicht neu berechnet, bleibt die gefilterte Menge bis zum naechsten erfolgreichen Refresh oder einer User-Aktion stehen. Im stale-Pfad ist genau das der Fall.
- **Auswirkung:** Rolling-Window (24h/7d-Bezug in Filter/KPIs) kann nach Fehlabruf sichtbar driften; der Status "ALT" ist sichtbar, die Zahlen/Liste aber nicht sauber auf die aktualisierte Referenzzeit neu berechnet.

### [NEBEN] F-04 - `relTime()` nutzt immer echte Echtzeit, nicht die Demo-Snapshot-Referenz

- **Datei:Zeile:** `index.html:825-842`, `index.html:1371`, `index.html:1766`, `index.html:1381`, `index.html:1401`.
- **Beweis (Code):** `relTime()` berechnet Differenz mit `Date.now()` (`index.html:831`) und hat keinen Referenzzeit-Parameter. Liste/Popup rendern `relTime(q.time)` (`index.html:1371`, `index.html:1766`). Filter/KPIs/Chips verwenden dagegen im Offline-Modus `state.snapshotRef` (`index.html:1331`, `index.html:1381-1382`, `index.html:1401-1402`).
- **Warum real:** Bei Demo-Daten, deren Snapshot-Zeit bewusst von Echtzeit entkoppelt ist (`index.html:1173-1177`), sind relative Zeittexte ("vor X ...") gegen eine andere Zeitbasis berechnet als Filter/KPI.
- **Auswirkung:** Kleine, aber echte Zeitbasis-Inkonsistenz in der Demo-Ansicht (besonders bei aelter werdendem Snapshot).

---

## 2) Datenqualitaet / Ehrlichkeit der Anzeige

### [WICHTIG] D-01 - Unbekannte Magnitude/Tiefe/Energie werden teils irrefuehrend dargestellt ("unbekannt km", "0,0 t TNT", Tiefe farblich als 0 km)

- **Datei:Zeile:** `index.html:1101`, `index.html:1373`, `index.html:1771`, `index.html:1774`.
- **Beweis (Code):**
  - Mapping setzt unbekannte Werte auf `0`: `index.html:1101` (`mag:(magKnown?+p.mag:0), ... depth:(depthKnown?+c[2]:0)`).
  - Liste: `index.html:1373` -> `${q.depthKnown ? NF1.format(q.depth) : 'unbekannt'} km` (haengt "km" auch bei unbekannt an).
  - Popup Tiefe: `index.html:1771` -> Text `unbekannt km`, aber Farbe kommt immer aus `colorForDepth(q.depth)`; bei unbekannt ist `q.depth==0`, also flach/rot.
  - Popup Energie: `index.html:1774` -> `${fmtEnergy(energyTNT(q.mag, q.magKnown))} TNT`; `energyTNT()` gibt bei unbekannt 0 zurueck (`index.html:871-874`), `fmtEnergy(0)` formatiert "0,0 t" (`index.html:875-879`).
- **Warum real:** Die Anzeige unterscheidet zwar bekannt/unbekannt im Text teilweise, transportiert aber gleichzeitig falsche Signale (Einheit "km" bei unbekannt, 0-Energie als echter Wert, rote Tiefenfarbe fuer unbekannt=0).
- **Auswirkung:** Daten wirken praeziser als sie sind; unbekannte Tiefe/Energie kann als echter Null-/Flachwert fehlinterpretiert werden.

### [NEBEN] D-02 - Timeline ignoriert die aktive Zeit-Chip-Auswahl still (UI zeigt Chip aktiv, Filter nutzt fest 36h)

- **Datei:Zeile:** `index.html:1326-1333`, `index.html:1341-1345`, `index.html:1403`.
- **Beweis (Code):** Im Timeline-Modus wird `hours` hart auf `TIMELINE_WINDOW_H` (36) gesetzt (`index.html:1327-1329`). `setTimeFilter()` setzt weiter `state.filters.hours` und die Chip-Aktivklasse (`index.html:1341-1345`), `updateChips()` markiert den gewaehlten Stundenchip aktiv (`index.html:1403`).
- **Warum real:** Die UI signalisiert einen aktiven Zeitraumchip, aber `applyFilters()` ueberschreibt den Zeitraum im Timeline-Modus komplett.
- **Auswirkung:** Bedienung wirkt inkonsistent; Nutzer kann einen anderen Zeitraum erwarten.

---

## 3) Karten- und Interaktionsverhalten

### [WICHTIG] K-01 - Heatmap zeigt nur ungeclusterte Punkte, weil Cluster aktiv bleiben und geclusterte Beben aus der Quelle verschwinden

- **Datei:Zeile:** `index.html:1009`, `index.html:1034-1039`, `index.html:1085-1088`, `index.html:1190-1195`.
- **Beweis (Code):**
  - Quelle ist immer geclustert: `index.html:1009` (`map.addSource('quakes', quakeSourceOptions())`), `index.html:1190-1195` (`cluster:true`).
  - Heatmap-Layer nutzt dieselbe Quelle und filtert Cluster-Features heraus: `index.html:1034` (`filter:['!',['has','point_count']]`).
  - Heatmap-Button blendet nur Layer um, aendert aber nicht die Quell-Clusterung: `index.html:1085-1088`.
- **Warum real:** MapLibre-GeoJSON-Clustering gibt geclusterte Einzelpunkte nicht mehr als Einzel-Features aus; es gibt Cluster-Features (`point_count`) und nur ungeclusterte Punkte. Da der Heatmap-Layer Cluster-Features explizit ausschliesst und die Quelle geclustert bleibt, fehlen genau die dichten Bereiche (die clusterbaren Beben) in der Heatmap.
- **Auswirkung:** Heatmap untertreibt Hotspots in dichten Regionen und kann die Verteilung verfalschen.

### [NEBEN] K-02 - Offline-Stil ist nicht wirklich offline-faehig (Glyphs von externer URL), Cluster-Labels koennen fehlen

- **Datei:Zeile:** `index.html:906-909`, `index.html:1205-1208`.
- **Beweis (Code):** `OFFLINE_STYLE` setzt `glyphs:'https://fonts.openmaptiles.org/{fontstack}/{range}.pbf'` (`index.html:907`). Cluster-Count-Layer braucht Textglyphen (`'text-font':['Open Sans Bold']`, `index.html:1205-1208`). Der Stilname/Kommentar behauptet "eingebaute Offline-Karte" / "funktioniert ohne Internet" (`index.html:905-906`).
- **Warum real:** Ohne Internet koennen Glyphen nicht geladen werden; Text-/Symbolrendering fuer Cluster-Zahlen ist dann von der Verfuegbarkeit dieser Remote-Ressource abhaengig.
- **Auswirkung:** Offline-Modus zeigt Karte/Punkte moeglichweise, aber Cluster-Anzahlen/Labels koennen fehlen; die "funktioniert ohne Internet"-Aussage ist zu absolut. **[UNVERIFIZIERT]** in welcher MapLibre-Konfiguration ein Glyph-Fail nur Text oder mehr beeinflusst; der Remote-Abhaengigkeitsbeweis ist aber direkt im Code sichtbar.

---

## 4) Filter / Suche / Zeitraeume

### [NEBEN] Filt-01 - Such-/Filterlogik selbst ist grundsaechlich konsistent, aber Zeitfenster-Drift wird nicht regelmaessig neu bewertet

- **Datei:Zeile:** `index.html:1313-1339`, `index.html:1996-2006`.
- **Beweis (Code):** `filterQuakes()` beruecksichtigt Min-Mag, Stundenfenster, Tiefenbereich, Textsuche (`index.html:1313-1323`). `scheduleFilters()` wird bei UI-Aenderungen aufgerufen (`index.html:1340`, `index.html:2115-2125`). Es gibt aber keinen periodischen `applyFilters()`-Tick; nur Refresh/Interaktion loest Neu-Berechnung aus.
- **Auswirkung:** Kein falscher Filterausdruck, aber das Zeitfenster "rutscht" nicht aktiv mit, ausser bei Refresh/Interaktion (siehe F-03).

---

## 5) Barrierefreiheit / Bedienbarkeit

### [WICHTIG] A-01 - Space-Tastaturhandler uebernimmt im Timeline-Modus auch bei Buttons und verhindert normale Button-Aktivierung

- **Datei:Zeile:** `index.html:2195-2201`.
- **Beweis (Code):**
  ```js
  document.addEventListener('keydown',e=>{
    if(e.target.matches('input,select,textarea')) return;
    if(e.key==='g'||e.key==='G') setProjection(state.projection==='globe'?'mercator':'globe');
    else if(e.key==='l'||e.key==='L') $('#legendToggle').click();
    else if(e.key===' '&&state.timeline.active){ e.preventDefault(); state.timeline.playing?stopPlay():startPlay(); }
    else if(e.key==='Escape'){ if(popup)popup.remove(); $('#sidebar').classList.add('collapsed'); setTimeout(()=>map.resize(),300); }
  });
  ```
- **Warum real:** Der Handler ignoriert nur `input,select,textarea`, nicht `button`/`a`/`[role=button]`. Bei aktivem Zeitraffer wird Space global abgefangen (`preventDefault`) und als Play/Pause verwendet. Dadurch bekommt ein fokussierter Button (z. B. "Live", "Zeitstraffer", "Legende", Retry) im Timeline-Modus kein normales Space-Aktivierungsverhalten.
- **Auswirkung:** Tastaturbedienung wird im Timeline-Modus unzuverlaessig; echter A11y-Interaktionsfehler.

### [NEBEN] A-02 - Timeline-Slider hat kein eigenes Label/ARIA-Label

- **Datei:Zeile:** Markup `index.html:718` (`#tlSlider`), Nutzung `index.html:1870-1879`, `index.html:2193`.
- **Beweis (Code/Markup):** `<input type="range" id="tlSlider" min="0" max="1000" step="1" value="1000">` ohne `aria-label`, ohne `aria-labelledby`, ohne sichtbares `<label>`.
- **Auswirkung:** Screenreader-Name des zentralen Zeitreglers ist unklar/fehlend. (Kontrast/ARIA fuer Toast und Projektion sind dagegen vorhanden.)

---

## 6) Sicherheit

### [KEIN OFFENER HAUPTBEFUND] S-01 - XSS-/URL-Haertung ist im aktuellen Stand vorhanden

- **Datei:Zeile:** `index.html:866-870`, `index.html:1265-1311`, `index.html:1761-1779`.
- **Beweis (Code):** `toast()` nutzt `sanitizeHtml()`; `sanitizeHtml()` whitelisted Tags/Attribute per DOM-Parser; `safeUrl()` erlaubt nur http/https; Popup/Tabelleninhalte nutzen `escapeHtml()`/`safeUrl()`.
- **Bewertung:** Fuer die geprueften Pfade kein neuer konkreter XSS-/URL-Injektionsbefund gefunden. (Kein Befund fuer Top 7.)

---

## 7) Robustheit

### [WICHTIG] R-01 - Online-Recovery greift nicht, wenn vorher auf den Offline-Stil zurueckgefallen wurde

- **Datei:Zeile:** `index.html:2021-2036`, `index.html:2044-2046`.
- **Beweis (Code):**
  - Fallback bei Style-Ladeproblem setzt explizit Offline-Stil: `index.html:2032-2035`
    ```js
    state.style='offline'; $('#styleSelect').value='offline'; state.offlineStyle=true;
    setStyleRobust(JSON.parse(JSON.stringify(OFFLINE_STYLE)));
    ```
  - Online-Handler: `index.html:2044-2046`
    ```js
    window.addEventListener('online', ()=>{
      if (state.offlineStyle && state.style!=='offline'){ toast('📡 Verbindung wiederhergestellt – lade Live-Karte …','',3000); applyStyle('dark'); }
    });
    ```
- **Warum real:** Nach dem Fallback ist `offlineStyle===true` UND `style==='offline'`. Die Bedingung ist damit falsch, obwohl die Verbindung zurueck sein kann. Der frische Offline-Boot-Fall (`initStyle()` bei `navigator.onLine===false`) setzt dagegen nur `offlineStyle=true` und laesst `state.style` auf Default `dark` (`index.html:2039-2042`), wodurch Recovery dort funktionieren kann.
- **Auswirkung:** Nach Netzwerkfehler/Fallback bleibt die App u. U. dauerhaft im Offline-Stil, bis Nutzer manuell umschaltet.

### [NEBEN] R-02 - Retry/Refresh bei bereits vorhandenem Offline-Demo zeigt keinen neuen Ladeversuch-Zustand ausser Toast

- **Datei:Zeile:** `index.html:1952-1956`, `index.html:2109`.
- **Beweis (Code):** Retry-Button ruft nur `toast(...); doRefresh();` (`index.html:2109`). Im Fehlerpfad mit bestehendem `state.offline` wird nur Bannertext gesetzt; kein Filter/KPI/Status-Refresh, kein "letzter Versuch"-Hinweis.
- **Auswirkung:** Bedienfeedback ist duenn; Nutzer sieht kaum, ob ein Retry wirklich etwas geaendert hat (ausser spaeterem Erfolg/Fehler-Toast).

---

## 8) Code-Qualitaet

### [NEBEN] Q-01 - Tote/ueberfluessige Fehlerbehandlung und kleine Inkonsistenzen

- **Datei:Zeile:** `index.html:826-828`, `index.html:1948-1951`, `index.html:1755`.
- **Beweis (Code):**
  - `relTime()`: `try { t = Number(ts); } catch(e) { return 'unbekannt'; }` (`index.html:826-828`) - `Number()` wirft nicht; try/catch ist wirkungslos.
  - Nach `loadEmbedded()` im Fehlerpfad wird `state.refNow = Date.now()` erneut gesetzt (`index.html:1948-1950`), obwohl `loadEmbedded()` bereits `snapshotRef/refNow` auf Snapshot-Basis stellt (`index.html:1171-1177`); Kommentar erklaert die Trennung, aber die Zuweisung ist ueberfluessig/verwirrend.
  - Popup-Text: `index.html:1755` enthaelt "Subduktionszone (Konverenz)" (Tippfehler), kosmetisch.
- **Auswirkung:** Kein direkter Laufzeitfehler, aber erhoehte Lesbarkeit-/Wartungskosten.

### [NEBEN] Q-02 - Doppelter Active-Status-Write fuer Zeitchips

- **Datei:Zeile:** `index.html:1343`, `index.html:1403`, `index.html:2117-2120`.
- **Beweis (Code):** `setTimeFilter()` setzt Chip-Active-Klasse und ruft `applyFilters()`; `applyFilters()`/`updateChips()` setzen dieselbe Klasse erneut. Ebenso initiale Bindung setzt aktiv und Klick setzt nochmal.
- **Auswirkung:** Harmlos, aber doppelte Logik.

---

## TOP 7 MASSNAHMEN (nach Nutzen/Aufwand)

### 1. [S] Quake-ID-Lookup nicht mehr als Number() erzwingen (F-01)
- **Nutzen:** Stellt Listen-Klick und Popup-Fokus fuer echte USGS-IDs wieder her.
- **Exakte Codestelle:**
  - `index.html:1863`
    - Alt: `if(b){ const q=state.quakeIndex.get(Number(b.dataset.focus)); if(q) map.flyTo({center:[q.lon,q.lat], zoom:6.5, pitch: state.projection==='globe'?60:35, duration:motionDuration(1400)}); }`
    - Neu: `if(b){ const q=state.quakeIndex.get(b.dataset.focus); if(q) map.flyTo({center:[q.lon,q.lat], zoom:6.5, pitch: state.projection==='globe'?60:35, duration:motionDuration(1400)}); }`
  - `index.html:2130`
    - Alt: `const q=state.quakeIndex.get(Number(tr.dataset.id)); if(q) openQuakePopup(q,true);`
    - Neu: `const q=state.quakeIndex.get(tr.dataset.id); if(q) openQuakePopup(q,true);`
- **Verifikation:** In der geladenen App (Demo oder Live) auf einen Listeneintrag mit alphanumerischer ID (z. B. `us...`/`hv...`) klicken: Popup oeffnet und Karte fliegt. "Fokus" im Popup fliegt zur Position. Rueckbau auf `Number(...)` laesst beide Aktionen wirkungslos.

### 2. [S] Timeline-Referenz im Offline/Demo-Modus auf Snapshot-Datenbasis setzen (F-02)
- **Nutzen:** Zeitraffer funktioniert auch mit Demo-Snapshot.
- **Exakte Codestelle:**
  - `index.html:1869-1875`
    - Alt:
      ```js
      function tlSetRange(){
        const max=Date.now(), min=max-7*86400e3;
        const sl=$('#tlSlider'); sl.min=min; sl.max=max; sl.step=3600e3;
        if(!state.timeline.active) sl.value=max;
        state.timeline.cursor=Number(sl.value)||max;
        tlLabels();
      }
      ```
    - Neu (Logik):
      ```js
      function tlSetRange(){
        const max = (state.offline && state.snapshotRef) ? state.snapshotRef : Date.now();
        const min = max-7*86400e3;
        const sl=$('#tlSlider'); sl.min=min; sl.max=max; sl.step=3600e3;
        if(!state.timeline.active) sl.value=max;
        state.timeline.cursor=Number(sl.value)||max;
        tlLabels();
      }
      ```
  - Optional defensiv in `index.html:1902` denselben Basiswert verwenden (falls aktiviert, Cursor auf Snapshot-Max setzen).
- **Verifikation:** App im Demo-Modus starten (Live-Abruf blockieren/offline laden), "Zeitraffer" aktivieren: Liste/Karte zeigen Beben im 36h-Fenster des Snapshots. Rueckbau auf `Date.now()` ergibt leere Timeline.

### 3. [M] Heatmap von Clustering entkoppeln (K-01)
- **Nutzen:** Heatmap zeigt wieder alle gefilterten Beben, auch in dichten Gebieten.
- **Exakte Codestelle:**
  - `index.html:1009-1014` (Quellenaufbau) und `index.html:1034-1039` (Heatmap-Layer) plus `index.html:1190-1195`.
  - Alt: Heatmap nutzt `source:'quakes'` (geclusterte Quelle) mit Filter `['!',['has','point_count']]`.
  - Neu (Logik): zweite ungeclusterte Quelle einfuehren, z. B. `quakes-heat`:
    - `if (!map.getSource('quakes-heat')) map.addSource('quakes-heat', {type:'geojson', data:{type:'FeatureCollection',features:[]}});`
    - Heatmap-Layer auf `source:'quakes-heat'` umstellen (kein point_count-Filter noetig).
    - In `applyFilters()` (`index.html:1334-1338`) auch `quakes-heat` mit `quakeFC(state.filtered)` befuellen.
- **Verifikation:** Bei dichtem Datensatz Heatmap aktivieren und hineinzoomen: Hotspots bleiben sichtbar. Vergleich vorher/nachher: vorher verschwinden geclusterte Beben aus der Heatmap. Rueckbau auf geclusterte Quelle reproduziert den Verlust.

### 4. [S] Online-Recovery nach Offline-Style-Fallback erlauben (R-01)
- **Nutzen:** Live-Kacheln kommen nach Netzrueckkehr automatisch wieder.
- **Exakte Codestelle:**
  - `index.html:2044-2046`
    - Alt:
      ```js
      window.addEventListener('online', ()=>{
        if (state.offlineStyle && state.style!=='offline'){ toast('📡 Verbindung wiederhergestellt – lade Live-Karte …','',3000); applyStyle('dark'); }
      });
      ```
    - Neu (Logik):
      ```js
      window.addEventListener('online', ()=>{
        if (state.offlineStyle){
          const target = (state.style === 'offline') ? 'dark' : state.style;
          toast('📡 Verbindung wiederhergestellt – lade Live-Karte …','',3000);
          applyStyle(target);
        }
      });
      ```
- **Verifikation:** Online starten, Netz/Style-Fetch scheitern lassen bis Fallback auf Offline-Stil aktiv ist (`state.style==='offline'`, `state.offlineStyle===true`), dann `online`-Event/Netz rueckkehren: Style wird neu geladen. Rueckbau verhindert Recovery.

### 5. [S] Space-Handler nicht auf Buttons/Links wirken lassen (A-01)
- **Nutzen:** Tastaturbedienung im Timeline-Modus bleibt standardkonform.
- **Exakte Codestelle:**
  - `index.html:2195-2200`
    - Alt: prueft nur `input,select,textarea`.
    - Neu (Logik):
      ```js
      if(e.target.matches('input,select,textarea,button,a,[role="button"]')) return;
      ```
      oder vor dem Space-Branch explizit `if (e.key===' ' && state.timeline.active && !e.target.matches('button,a,[role="button"]')) { ... }`.
- **Verifikation:** Timeline aktivieren, Fokus auf einen Button setzen (Tab), Space druecken: Button wird aktiviert (nicht Play/Pause getoggelt). Rueckbau: Space toggelt Play/Pause und verschluckt Button-Aktivierung.

### 6. [S] Unbekannte Tiefe/Energie ehrlich anzeigen (D-01)
- **Nutzen:** Keine falschen 0-km/0-t-Signale.
- **Exakte Codestelle:**
  - `index.html:1373`
    - Alt: `${q.depthKnown ? NF1.format(q.depth) : 'unbekannt'} km`
    - Neu: `${q.depthKnown ? NF1.format(q.depth)+' km' : 'unbekannt'}`
  - `index.html:1771`
    - Alt: `<span class="v" style="color:${colorForDepth(q.depth)}">${q.depthKnown ? NF1.format(q.depth) : 'unbekannt'} km</span>`
    - Neu: `<span class="v" style="color:${q.depthKnown ? colorForDepth(q.depth) : 'var(--muted)'}">${q.depthKnown ? NF1.format(q.depth)+' km' : 'unbekannt'}</span>`
  - `index.html:1774`
    - Alt: `<span class="v">${fmtEnergy(energyTNT(q.mag, q.magKnown))} TNT</span>`
    - Neu: `<span class="v">${q.magKnown ? fmtEnergy(energyTNT(q.mag, q.magKnown))+' TNT' : 'unbekannt'}</span>`
- **Verifikation:** Datensatz mit `magKnown/depthKnown=false` rendern (z. B. lokal im Feed simuliert): Liste/Popup zeigen "unbekannt" ohne "km"/ohne "0,0 t TNT" und ohne rote Tiefenfarbe. Rueckbau zeigt "unbekannt km" und "0,0 t TNT".

### 7. [S] Bei Refresh-Fehlschlag (stale/offline-vorhanden) UI neu berechnen (F-03)
- **Nutzen:** Referenzzeit, KPIs und Filterfenster bleiben konsistent.
- **Exakte Codestelle:**
  - `index.html:1952-1967`
    - Alt: beide Zweige (`state.offline` vorhanden / stale live) setzen nur Banner/Badge/Variablen.
    - Neu (Logik): nach Setzen von `state.refNow`/Status in diesen Zweigen `applyFilters(); updateChips();` (oder `applyFilters()` allein, da es bereits renderKPIs/updateChips/drawHist aufruft) ausfuehren; bei stale ggf. ohne `scheduleSwarms()`, wenn keine neuen Daten vorliegen.
- **Verifikation:** Live-Daten vorhanden, dann Refresh fehlschlagen lassen (Netz blockieren): Badge/Banner wechseln auf ALT, aber KPIs/Liste werden sofort neu berechnet (Zeitfenster bezogen auf aktualisiertes `refNow`). Rueckbau: Status wechselt, Zahlen/Liste bleiben bis naechster erfolgreicher Aktion unveraendert.

---

## VERIFIZIERTE FALSCH-POSITIVE (nicht umsetzen)

1. **"Toast ist XSS-anfaellig (innerHTML)"** - Falsch im aktuellen Stand. `toast()` nutzt `sanitizeHtml()` (`index.html:866-870`), `sanitizeHtml()` whitelistet nur `b/strong/i/em/br/small/span` und `class` (`index.html:1270-1302`).
2. **"CSV-Export ist Formel-Injection-anfaellig"** - Falsch im aktuellen Stand. `csvField()` neutralisiert `= + - @` (ausser echten Zahlen), escaped Quotes/Semikolon und normalisiert Newlines (`index.html:1440-1450`).
3. **"Popup/Links erlauben javascript:-URLs"** - Falsch im geprueften Pfad. `safeUrl()` erlaubt nur `http:`/`https:` (`index.html:1304-1311`), Popup-Link nutzt `safeUrl(q.url)` (`index.html:1779`).
4. **"Zeitbasis renderKPIs/updateChips ist uneinheitlich"** - Bereits behoben. Beide nutzen `(state.offline && state.snapshotRef) ? state.snapshotRef : state.refNow` (`index.html:1381`, `index.html:1401`).
5. **"Cluster-/Pillar-Features fehlen"** - Bereits umgesetzt (Cluster-Quelle/Layer `index.html:1190-1209`, Pillar-Cap/Filter `index.html:1225-1264`).
6. **"Kartenklick auf Beben funktioniert nicht"** - Falsch als Allgemeinaussage. Kartenkreis-Klick nutzt direkte ID (`index.html:1816-1820`). Defekt ist spezifisch der Number()-Lookup in Liste/Fokus (F-01).

---

## Abschluss (was am staerksten drueckt)

Am staerksten drueckt **F-01**: Die Listen-/Popup-Interaktion ist fuer reale USGS-IDs faktisch kaputt, weil IDs per `Number()` in `NaN` verwandelt werden. Direkt danach kommen die zwei Daten-/Darstellungsfehler, die Nutzer leicht falsch lesen: **K-01** (Heatmap verliert geclusterte Beben) und **F-02/D-01** (Demo-Zeitraffer leer; unbekannte Werte wirken wie echte 0-Werte). Die restlichen Punkte sind kleinere, aber klar verifizierbare Robustheits-/A11y-Luecken.