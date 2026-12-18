"""Verhaltenstests Runde 2 (F1-F8) gegen die echten Funktionen aus index.html."""

import json

HEADER_CSV = "id;zeit_utc;magnitude;tiefe_km;breite;laenge;ort;netz;tsunami;alert;url"


class TestF1ZeitfensterFilter:
    """F1: Zeitfenster-Filter fuer Karte und Tabelle."""

    def test_zeitfilter_hat_6h_und_alle(self, page):
        """Die Filterleiste bietet 6 Stunden und 'Alle' (hours=0) an."""
        werte = page.evaluate(
            "() => Array.from(document.querySelectorAll('#timeChips .chip'))"
            ".map(c => c.dataset.hours)"
        )
        assert "1" in werte, f"1 Std fehlt: {werte}"
        assert "6" in werte, f"6 Std fehlt: {werte}"
        assert "24" in werte, f"24 Std fehlt: {werte}"
        assert "168" in werte, f"7 Tage fehlt: {werte}"
        assert "0" in werte, f"'Alle' (hours=0) fehlt: {werte}"

    def test_filter_quakes_24h_und_alle(self, page):
        """filterQuakes schneidet auf das gewaehlte Zeitfenster zu."""
        ergebnis = page.evaluate(
            """() => {
                const now = Date.now();
                const liste = [
                    {id:'a', time:now-1*3600e3, mag:5, depth:10, place:'A'},
                    {id:'b', time:now-10*3600e3, mag:4, depth:20, place:'B'},
                    {id:'c', time:now-30*3600e3, mag:3, depth:30, place:'C'},
                    {id:'d', time:now-200*3600e3, mag:2, depth:40, place:'D'}
                ];
                const basis = {minMag:0, hours:24, dMin:0, dMax:9999, search:'', sort:'time-desc'};
                return {
                    h24: filterQuakes(liste, basis, now).map(q => q.id),
                    h6: filterQuakes(liste, Object.assign({}, basis, {hours:6}), now).map(q => q.id),
                    alle: filterQuakes(liste, Object.assign({}, basis, {hours:0}), now).map(q => q.id)
                };
            }"""
        )
        assert ergebnis["h24"] == ["a", "b"], f"24h-Filter falsch: {ergebnis}"
        assert ergebnis["h6"] == ["a"], f"6h-Filter falsch: {ergebnis}"
        assert ergebnis["alle"] == ["a", "b", "c", "d"], f"Alle-Filter falsch: {ergebnis}"

    def test_set_time_filter_aendert_state_und_aktiven_chip(self, page):
        """setTimeFilter setzt state.filters.hours und markiert den Chip."""
        ergebnis = page.evaluate(
            """() => {
                window.scheduleFilters = () => {};
                state.filters.hours = 24;
                setTimeFilter(6);
                const aktiv = Array.from(document.querySelectorAll('#timeChips .chip.active'))
                    .map(c => c.dataset.hours);
                return {hours: state.filters.hours, aktiv};
            }"""
        )
        assert ergebnis["hours"] == 6, f"hours nicht gesetzt: {ergebnis}"
        assert ergebnis["aktiv"] == ["6"], f"falscher aktiver Chip: {ergebnis}"

    def test_kpi_24h_bleibt_24h_trotz_filter(self, page):
        """KPI 'Anzahl 24h' folgt nicht dem Zeitfilter, sondern bleibt bei 24h."""
        ergebnis = page.evaluate(
            """() => {
                const now = Date.now();
                state.refNow = now;
                state.filters = {minMag:0, hours:1, dMin:0, dMax:9999, search:'', sort:'time-desc'};
                state.quakes = [
                    {id:'a', time:now-2*3600e3, mag:4, depth:10, place:'A', magKnown:true, depthKnown:true},
                    {id:'b', time:now-10*3600e3, mag:4, depth:10, place:'B', magKnown:true, depthKnown:true},
                    {id:'c', time:now-30*3600e3, mag:4, depth:10, place:'C', magKnown:true, depthKnown:true}
                ];
                renderKPIs();
                return {
                    kpi: document.querySelector('#kpi24h').textContent,
                    filter: state.filters.hours
                };
            }"""
        )
        assert ergebnis["kpi"] == "2", f"KPI 24h falsch: {ergebnis}"
        assert ergebnis["filter"] == 1


class TestFilterDefaults:
    """N2: Standard-Zeitfenster und aktive UI-Markierung wirklich pruefen."""

    def test_default_zeitfenster_ist_24_stunden(self, page):
        """state.filters.hours kommt aus index.html und ist 24."""
        hours = page.evaluate("() => state.filters.hours")
        assert hours == 24, f"Standard-Zeitfenster ist nicht 24h: {hours!r}"

    def test_ui_markiert_24h_aktiv_und_bietet_alle_an(self, page):
        """Der 24-Std-Chip ist aktiv, der Alle-Chip (hours=0) existiert."""
        ergebnis = page.evaluate(
            """() => ({
                aktiv24: document.querySelector('#timeChips .chip[data-hours="24"]')
                    ?.classList.contains('active') || false,
                aktiv: Array.from(document.querySelectorAll('#timeChips .chip.active'))
                    .map(c => c.dataset.hours),
                alle: !!document.querySelector('#timeChips .chip[data-hours="0"]')
            })"""
        )
        assert ergebnis["aktiv24"] is True, f"24h-Chip nicht aktiv: {ergebnis}"
        assert ergebnis["aktiv"] == ["24"], f"falsche aktive Chips: {ergebnis}"
        assert ergebnis["alle"] is True, f"Alle-Button (hours=0) fehlt: {ergebnis}"


class TestF2MapClustering:
    """F2: MapLibre-Cluster auf der Quellen-Ebene."""

    def test_quake_source_ist_geclustert(self, page):
        """Die Quellen-Optionen aktivieren Clustering sinnvoll."""
        opts = page.evaluate("quakeSourceOptions()")
        assert opts["cluster"] is True, f"cluster nicht aktiv: {opts}"
        assert 40 <= opts["clusterRadius"] <= 90, f"clusterRadius unpassend: {opts}"
        assert 5 <= opts["clusterMaxZoom"] <= 10, f"clusterMaxZoom unpassend: {opts}"

    def test_cluster_layer_farbe_groesse_und_anzahl(self, page):
        """Cluster-Ebenen skalieren nach point_count und zeigen die Anzahl."""
        specs = page.evaluate("quakeClusterLayerSpecs()")
        by_id = {s["id"]: s for s in specs}
        assert "quake-clusters" in by_id, f"Cluster-Kreis fehlt: {list(by_id)}"
        assert "quake-cluster-count" in by_id, f"Cluster-Zahl fehlt: {list(by_id)}"

        kreis = by_id["quake-clusters"]
        assert "point_count" in json.dumps(kreis["paint"]["circle-color"]), kreis
        assert "point_count" in json.dumps(kreis["paint"]["circle-radius"]), kreis
        assert kreis["filter"] == ["has", "point_count"]

        zahl = by_id["quake-cluster-count"]
        assert "point_count" in json.dumps(zahl["layout"]), zahl

    def test_normale_punkte_haben_keinen_cluster_filter(self, page):
        """Der Einzelpunkt-Filter schliesst Cluster-Features aus."""
        quelle = page.evaluate(
            """() => {
                return quakeClusterLayerSpecs().map(s => ({id:s.id, filter:s.filter}));
            }"""
        )
        ids = {s["id"]: s["filter"] for s in quelle}
        assert ids["quake-clusters"] == ["has", "point_count"]
        assert ids["quake-cluster-count"] == ["has", "point_count"]

    def test_rebuild_overlays_nutzt_cluster_quelle_und_ebenen(self, page):
        """rebuildOverlays verdrahtet Cluster-Quelle/-Ebenen, Schwarm bleibt separat."""
        ergebnis = page.evaluate(
            """() => {
                const sources = {}, layers = {};
                window.ensureVolcanoIcons = () => {};
                window.applyLayerSettings = () => {};
                window.applySky = () => {};
                window.volcanoFC = () => ({type:'FeatureCollection', features:[]});
                window.updatePillars = () => {};
                // Live-Stil mit Glyphen - der Cluster-Zaehler braucht sie.
                const style = {version:8, glyphs:'https://fonts.openmaptiles.org/{fontstack}/{range}.pbf'};
                window.map = {
                    getStyle: () => style,
                    getSource: (id) => sources[id] || null,
                    addSource: (id, spec) => { sources[id] = spec; },
                    getLayer: (id) => layers[id] || null,
                    addLayer: (spec) => { layers[spec.id] = spec; }
                };
                rebuildOverlays();
                return {
                    quakes: sources.quakes,
                    circleFilter: layers['quake-circles'] ? layers['quake-circles'].filter : null,
                    heatFilter: layers['quake-heat'] ? layers['quake-heat'].filter : null,
                    heatSource: layers['quake-heat'] ? layers['quake-heat'].source : null,
                    heatSourceDef: sources['quakes-heat'] || null,
                    clusters: !!layers['quake-clusters'],
                    clusterCount: !!layers['quake-cluster-count'],
                    swarmSource: !!sources.swarmsrc
                };
            }"""
        )
        assert ergebnis["quakes"]["cluster"] is True, ergebnis
        assert ergebnis["clusters"] is True, f"Cluster-Ebene fehlt: {ergebnis}"
        assert ergebnis["clusterCount"] is True, f"Cluster-Zahl-Ebene fehlt: {ergebnis}"
        assert ergebnis["circleFilter"] == ["!", ["has", "point_count"]], ergebnis
        # K-01: Heatmap laeuft ueber die ungeclusterte Quelle, ohne point_count-Filter.
        assert ergebnis["heatSource"] == "quakes-heat", ergebnis
        assert ergebnis["heatFilter"] is None, ergebnis
        assert ergebnis["heatSourceDef"] is not None, f"Heatmap-Quelle fehlt: {ergebnis}"
        assert ergebnis["heatSourceDef"].get("cluster") in (None, False), ergebnis
        assert ergebnis["swarmSource"] is True, f"Schwarm-Quelle fehlt: {ergebnis}"

    def test_cluster_klick_zoomt_per_expansion_zoom(self, page):
        """Klick auf Cluster nutzt getClusterExpansionZoom und easeTo."""
        ergebnis = page.evaluate(
            """async () => {
                const calls = [];
                const fake = {
                    getZoom: () => 3,
                    getSource: () => ({
                        getClusterExpansionZoom: () => Promise.resolve(7)
                    }),
                    easeTo: (o) => calls.push(o)
                };
                const ret = onClusterClick(fake, {
                    properties: {cluster: true, cluster_id: 42},
                    geometry: {coordinates: [10, 20]}
                });
                await new Promise(r => setTimeout(r, 20));
                return {ret, calls};
            }"""
        )
        assert ergebnis["ret"] and ergebnis["ret"]["clusterId"] == 42
        assert len(ergebnis["calls"]) == 1, f"easeTo nicht aufgerufen: {ergebnis}"
        ziel = ergebnis["calls"][0]
        assert ziel["center"] == [10, 20], f"falsches Zentrum: {ziel}"
        assert ziel["zoom"] == 7, f"falscher Zoom: {ziel}"

    def test_cluster_klick_fallback_und_normaler_punkt(self, page):
        """Ohne Expansion-Zoom wird hineingezoomt; normale Punkte ignorieren den Klick."""
        ergebnis = page.evaluate(
            """async () => {
                const calls = [];
                const fake = {
                    getZoom: () => 4,
                    getSource: () => null,
                    easeTo: (o) => calls.push(o)
                };
                const normal = onClusterClick(fake, {
                    properties: {cluster: false},
                    geometry: {coordinates: [1, 2]}
                });
                const cluster = onClusterClick(fake, {
                    properties: {cluster: true, cluster_id: 9},
                    geometry: {coordinates: [3, 4]}
                });
                await new Promise(r => setTimeout(r, 10));
                return {normal, cluster, calls};
            }"""
        )
        assert ergebnis["normal"] is None, "normaler Punkt darf nicht zoomen"
        assert ergebnis["cluster"] is not None
        assert ergebnis["calls"][0]["zoom"] == 6, f"Fallback-Zoom falsch: {ergebnis}"


class TestF3Tiefensaeulen:
    """F3: Tiefensaeulen nur im Filter, ab M4.5 und gekapselt."""

    def test_nur_gefilterte_beben_ab_m45_mit_bekannter_magnitude(self, page):
        """Nur Beben aus der Filterliste mit bekannter Magnitude >= M4.5 werden Saeulen."""
        ergebnis = page.evaluate(
            """() => {
                const liste = [
                    {id:'a', mag:4.5, magKnown:true, depth:10, lat:10, lon:20, place:'A'},
                    {id:'b', mag:5.2, magKnown:true, depth:100, lat:11, lon:21, place:'B'},
                    {id:'c', mag:4.4, magKnown:true, depth:50, lat:12, lon:22, place:'C'},
                    {id:'d', mag:6.8, magKnown:false, depth:80, lat:13, lon:23, place:'D'},
                    {id:'e', mag:0, magKnown:false, depth:40, lat:14, lon:24, place:'E'}
                ];
                const r = buildPillarFeatures(liste);
                return {total:r.total, shown:r.shown, ids:r.features.map(f => f.properties.id)};
            }"""
        )
        assert ergebnis["total"] == 2, f"M4.5/magKnown-Grenze falsch: {ergebnis}"
        assert set(ergebnis["ids"]) == {"a", "b"}, f"falsche Beben: {ergebnis}"

    def test_kapselung_200_groesste_zuerst(self, page):
        """Maximal MAX_SAEULEN (200) Saeulen, sortiert nach Magnitude absteigend."""
        ergebnis = page.evaluate(
            """() => {
                const liste = [];
                for (let i = 0; i < 250; i++) {
                    liste.push({id:'q'+i, mag: 4.5 + (i % 50) / 10, magKnown:true,
                                depth: 10 + i, lat: 10, lon: 20, place: 'p'});
                }
                const r = buildPillarFeatures(liste);
                const mags = r.features.map(f => f.properties.mag);
                return {konstante: MAX_SAEULEN, total:r.total, shown:r.shown,
                        hidden:r.hidden, n:r.features.length,
                        first:mags[0], last:mags[mags.length-1],
                        sortiert:mags.every((m,i) => i === 0 || mags[i-1] >= m)};
            }"""
        )
        assert ergebnis["konstante"] == 200, ergebnis
        assert ergebnis["total"] == 250, ergebnis
        assert ergebnis["shown"] == 200, ergebnis
        assert ergebnis["hidden"] == 50, ergebnis
        assert ergebnis["n"] == 200, ergebnis
        assert ergebnis["sortiert"] is True, f"nicht absteigend sortiert: {ergebnis}"

    def test_gleiche_magnitude_tiefere_beben_zuerst(self, page):
        """Bei gleicher Magnitude kommen tiefere Beben zuerst."""
        ids = page.evaluate(
            """() => {
                const liste = [
                    {id:'flach', mag:5.5, magKnown:true, depth:10, lat:10, lon:20, place:'F'},
                    {id:'tief', mag:5.5, magKnown:true, depth:400, lat:10, lon:20, place:'T'},
                    {id:'mittel', mag:5.5, magKnown:true, depth:100, lat:10, lon:20, place:'M'}
                ];
                return buildPillarFeatures(liste).features.map(f => f.properties.id);
            }"""
        )
        assert ids == ["tief", "mittel", "flach"], f"Tiefen-Tiebreak falsch: {ids}"

    def test_saeulenhoehe_mindesthoehe_und_proportional(self, page):
        """Flache Beben bleiben sichtbar (2 km), tiefe wachsen proportional."""
        werte = page.evaluate(
            "() => [pillarHeight({depth:0}), pillarHeight({depth:1}), "
            "pillarHeight({depth:10}), pillarHeight({depth:100})]"
        )
        assert werte == [2000, 2000, 10000, 100000], f"Hoehen falsch: {werte}"

    def test_hinweis_auf_weitere_saeulen(self, page):
        """pillarInfoText nennt sichtbare Gesamtzahl und '+N weitere'."""
        texte = page.evaluate(
            "() => [pillarInfoText(350, 200), pillarInfoText(200, 200), pillarInfoText(0, 0)]"
        )
        assert "200" in texte[0] and "350" in texte[0] and "+150" in texte[0], texte
        assert "weitere Erdbeben ohne Tiefensaeule" in texte[0], texte
        assert "200" in texte[1] and "weitere" not in texte[1], texte
        assert texte[2] == "", texte

    def test_update_pillars_setzt_quelle_und_info(self, page):
        """updatePillars schreibt nur state.filtered-Saeulen in Karte und UI."""
        ergebnis = page.evaluate(
            """() => {
                const daten = [];
                window.map = {
                    getSource: (id) => id === 'pillars'
                        ? {setData: (d) => daten.push(d)} : null
                };
                state.quakes = [
                    {id:'nichtImFilter', mag:7.0, magKnown:true, depth:50, lat:1, lon:2, place:'X'}
                ];
                state.filtered = [
                    {id:'a', mag:5.0, magKnown:true, depth:30, lat:10, lon:20, place:'A'},
                    {id:'b', mag:4.0, magKnown:true, depth:30, lat:10, lon:20, place:'B'},
                    {id:'c', mag:5.5, magKnown:false, depth:30, lat:10, lon:20, place:'C'}
                ];
                const r = updatePillars();
                return {shown:r.shown, n:daten[0].features.length,
                        ids:daten[0].features.map(f => f.properties.id),
                        info:document.querySelector('#pillarInfo').textContent};
            }"""
        )
        assert ergebnis["shown"] == 1, ergebnis
        assert ergebnis["n"] == 1, ergebnis
        assert ergebnis["ids"] == ["a"], ergebnis
        assert "1" in ergebnis["info"], ergebnis


class TestF4Projektion:
    """F4: Projektionswechsel erhaelt Kamera, zeigt Toast, baut Saeulen neu."""

    def test_projektionswechsel_erhaelt_mitte_zoom_und_toast(self, page):
        """setProjection behaelt center/zoom, setzt aria und meldet die Projektion."""
        ergebnis = page.evaluate(
            """() => {
                const calls = [];
                let layerCalls = 0, pillarCalls = 0;
                window.applyLayerSettings = () => { layerCalls++; };
                window.updatePillars = () => { pillarCalls++; };
                window.map = {
                    getCenter: () => ({lng: 12.34, lat: 56.78}),
                    getZoom: () => 5.5,
                    setProjection: (p) => calls.push({art: 'proj', p}),
                    setSky: () => {},
                    easeTo: (o) => calls.push({art: 'ease', o})
                };
                setProjection('mercator');
                const toast = document.querySelector('#toasts .toast');
                return {
                    calls, layerCalls, pillarCalls,
                    toast: toast ? toast.textContent : '',
                    aria2d: document.querySelector('#btn2d').getAttribute('aria-pressed'),
                    aria3d: document.querySelector('#btn3d').getAttribute('aria-pressed')
                };
            }"""
        )
        ease = next(c for c in ergebnis["calls"] if c["art"] == "ease")["o"]
        assert ease["center"] == [12.34, 56.78], f"Mittelpunkt verloren: {ease}"
        assert ease["zoom"] == 5.5, f"Zoom verloren: {ease}"
        assert "Mercator" in ergebnis["toast"], f"Toast fehlt: {ergebnis['toast']!r}"
        assert ergebnis["aria2d"] == "true" and ergebnis["aria3d"] == "false"
        assert ergebnis["layerCalls"] == 1 and ergebnis["pillarCalls"] == 1, ergebnis

    def test_projektionswechsel_nach_3d_meldet_globus(self, page):
        """Der Wechsel zu 3D zeigt einen Globus-Hinweis."""
        ergebnis = page.evaluate(
            """() => {
                window.applyLayerSettings = () => {};
                window.updatePillars = () => {};
                window.map = {
                    getCenter: () => ({lng: 0, lat: 0}),
                    getZoom: () => 2,
                    setProjection: () => {},
                    setSky: () => {},
                    easeTo: () => {}
                };
                setProjection('globe');
                const toast = document.querySelector('#toasts .toast');
                return {
                    toast: toast ? toast.textContent : '',
                    aria3d: document.querySelector('#btn3d').getAttribute('aria-pressed')
                };
            }"""
        )
        assert "Globus" in ergebnis["toast"], ergebnis
        assert ergebnis["aria3d"] == "true"

    def test_saeulen_nur_in_3d_sichtbar(self, page):
        """applyLayerSettings zeigt Tiefensaeulen nur bei globe."""
        ergebnis = page.evaluate(
            """() => {
                const sicht = [];
                window.map = {
                    getLayer: (id) => id === 'quake-pillars' ? {} : null,
                    setLayoutProperty: (id, prop, val) => {
                        if (id === 'quake-pillars') sicht.push(val);
                    },
                    setPaintProperty: () => {},
                    getSource: () => null
                };
                state.layers = {plates:false, boundaries:false, volcanoes:false,
                    swarms:false, pillars:true, heat:false, alarm:false, subHighlight:false};
                state.projection = 'mercator';
                applyLayerSettings();
                state.projection = 'globe';
                applyLayerSettings();
                return sicht;
            }"""
        )
        assert ergebnis == ["none", "visible"], f"Sichtbarkeit falsch: {ergebnis}"


class TestF5Zeitbezug:
    """F5: Demo-Snapshot bezieht Filter auf Snapshot-Stand, Live auf jetzt."""

    def test_load_embedded_setzt_refnow_auf_snapshot_stand(self, page):
        """loadEmbedded setzt refNow auf neuestes Beben + 1000, nicht auf Date.now()."""
        ergebnis = page.evaluate(
            """() => {
                const alt = Date.now() - 10 * 86400e3;
                EMBED.generated = '2026-12-13 19:03 UTC';
                EMBED.quakes = [['x1', alt, 10, 20, 'Ort', 5, 10, 0, 'us', 'https://e', '']];
                state.quakes = [];
                state.quakeIndex = new Map();
                state.offline = false;
                state.stale = false;
                loadEmbedded();
                return {
                    ref: state.refNow, alt,
                    rel: relTime(alt),
                    gen: document.querySelector('#offlineGen').textContent,
                    banner: document.querySelector('#offlineBanner').style.display,
                    badge: document.querySelector('#liveBadge').textContent,
                    offline: state.offline,
                    stale: state.stale
                };
            }"""
        )
        assert ergebnis["ref"] == ergebnis["alt"] + 1000, ergebnis
        assert "vor 0" not in ergebnis["rel"], f"falsches 'vor 0': {ergebnis['rel']!r}"
        assert ergebnis["rel"] != "gerade eben", f"alter Snapshot als 'jetzt' angezeigt: {ergebnis}"
        assert ergebnis["gen"] == "2026-12-13 19:03 UTC", ergebnis
        assert ergebnis["banner"] == "block", ergebnis
        assert ergebnis["offline"] is True, ergebnis
        assert ergebnis["stale"] is False, ergebnis
        assert ergebnis["badge"] == "DEMO", ergebnis

    def test_demo_snapshot_3_tage_alt_bleibt_im_24h_filter_sichtbar(self, page):
        """Regression K1: alter Demo-Snapshot darf nicht aus dem 24h-Filter fallen."""
        ergebnis = page.evaluate(
            """() => {
                const alt = Date.now() - 3 * 86400e3;
                EMBED.generated = '2026-12-13 19:03 UTC';
                EMBED.quakes = [['x1', alt, 10, 20, 'Ort', 5, 10, 0, 'us', 'https://e', '']];
                state.quakes = [];
                state.quakeIndex = new Map();
                state.filtered = [];
                state.swarms = [];
                state.filters = {minMag:0, hours:24, dMin:0, dMax:9999, search:'', sort:'time-desc'};
                state.timeline = {active:false};
                window.map = {getSource: () => null};
                window.drawHist = () => {};
                loadEmbedded();
                applyFilters();
                return {
                    ids: state.filtered.map(q => q.id),
                    ref: state.refNow,
                    erwartet: alt + 1000,
                    jetzt: Date.now(),
                    zeilen: Array.from(document.querySelectorAll('#quakeTableBody tr'))
                        .map(r => r.dataset.id)
                };
            }"""
        )
        assert "x1" in ergebnis["ids"], f"Demo-Beben faellt aus 24h-Filter: {ergebnis}"
        assert ergebnis["zeilen"] == ["x1"], f"Liste zeigt Demo-Beben nicht: {ergebnis}"
        assert ergebnis["ref"] == ergebnis["erwartet"], ergebnis
        assert ergebnis["ref"] < ergebnis["jetzt"] - 3600e3, (
            f"refNow liegt nicht am Snapshot-Stand: {ergebnis}"
        )

    def test_zukunft_wird_auf_gerade_eben_geklemmt(self, page):
        """Ein Zeitstempel in der Zukunft zeigt nicht 'in X Minuten'."""
        werte = page.evaluate(
            "() => [relTime(Date.now() + 120000), relTime(Date.now() + 3600000)]"
        )
        assert werte == ["gerade eben", "gerade eben"], f"Zukunft nicht geklemmt: {werte}"

    def test_snapshot_aelter_als_2_min_keine_null_sekunden(self, page):
        """Ein 10 Minuten alter Snapshot erzeugt keine 'vor 0 Sekunden'-Anzeige."""
        rel = page.evaluate("relTime(Date.now() - 10 * 60e3)")
        assert "vor 0" not in rel, f"falsche Null-Anzeige: {rel!r}"
        assert "Min" in rel, f"erwartete Minutenanzeige: {rel!r}"


class TestF6Tabelle:
    """F6: Tabelle sortiert nach Zeit, absoluter Titel, CAP-Hinweis."""

    def test_neueste_zuerst_und_absoluter_titel(self, page):
        """renderList sortiert neueste zuerst und liefert Zeit im title."""
        ergebnis = page.evaluate(
            """() => {
                const jetzt = Date.now();
                const alt = {id:'alt', time:jetzt-7200000, lat:10, lon:20, place:'Alt',
                    mag:4.0, magKnown:true, depth:10, depthKnown:true, tsu:0, net:'us',
                    url:'https://e', alert:'', swarm:-1};
                const neu = {id:'neu', time:jetzt-60000, lat:11, lon:21, place:'Neu',
                    mag:5.0, magKnown:true, depth:12, depthKnown:true, tsu:0, net:'us',
                    url:'https://e', alert:'', swarm:-1};
                state.filters = {minMag:0, hours:24, dMin:0, dMax:9999, search:'', sort:'time-desc'};
                state.swarms = [];
                state.selectedQuakeId = null;
                state.quakes = [alt, neu];
                state.filtered = [alt, neu];
                renderList();
                const rows = Array.from(document.querySelectorAll('#quakeTableBody tr'));
                const titel = rows[0].querySelector('.tcell').getAttribute('title');
                return {
                    ersteId: rows[0].dataset.id,
                    titel,
                    erwartet: fmtAbs(neu.time) + ' \u00b7 ' + fmtUtc(neu.time)
                };
            }"""
        )
        assert ergebnis["ersteId"] == "neu", f"nicht neueste zuerst: {ergebnis}"
        assert "Uhr" in ergebnis["titel"] and "UTC" in ergebnis["titel"], ergebnis["titel"]
        assert ergebnis["titel"] == ergebnis["erwartet"], ergebnis

    def test_fmt_abs_nutzt_europe_vienna(self, page_utc):
        """fmtAbs liefert die absolute Zeit explizit in Europe/Vienna."""
        ergebnis = page_utc.evaluate(
            """() => {
                const ts = 1797186860590; // 2026-12-13 18:34 UTC
                const d = new Date(ts);
                const erwartet =
                    d.toLocaleDateString('de-DE', {day:'2-digit', month:'2-digit',
                        year:'numeric', timeZone:'Europe/Vienna'}) + ' ' +
                    d.toLocaleTimeString('de-DE', {hour:'2-digit', minute:'2-digit',
                        timeZone:'Europe/Vienna'}) + ' Uhr';
                return {ist: fmtAbs(ts), erwartet};
            }"""
        )
        assert ergebnis["ist"] == ergebnis["erwartet"], ergebnis
        assert "19:34" in ergebnis["ist"], f"nicht Wiener Zeit: {ergebnis}"

    def test_cap_hinweis_zeige_600_von_n(self, page):
        """Bei mehr als 600 Beben zeigt die Tabelle 'zeige 600 von N'."""
        ergebnis = page.evaluate(
            """() => {
                const jetzt = Date.now();
                const liste = [];
                for (let i = 0; i < 601; i++) {
                    liste.push({id:'q'+i, time:jetzt-i*1000, lat:10, lon:20, place:'Ort',
                        mag:3.0, magKnown:true, depth:10, depthKnown:true, tsu:0,
                        net:'us', url:'https://e', alert:'', swarm:-1});
                }
                state.filters = {minMag:0, hours:24, dMin:0, dMax:9999, search:'', sort:'time-desc'};
                state.swarms = [];
                state.selectedQuakeId = null;
                state.quakes = liste;
                state.filtered = liste;
                renderList();
                return {
                    hinweis: document.querySelector('#loadState').textContent,
                    zeilen: document.querySelectorAll('#quakeTableBody tr').length
                };
            }"""
        )
        assert ergebnis["zeilen"] == 600, ergebnis
        assert "600" in ergebnis["hinweis"] and "601" in ergebnis["hinweis"], ergebnis


class TestF7CsvExport:
    """F7: CSV-Escaping und Schutz vor Formel-Injektion."""

    def _csv(self, page, felder):
        return page.evaluate(
            """(f) => {
                const q = Object.assign({
                    id:'q1', time: 1797186860590, mag: 4.5, depth: 10.0,
                    lat: 12.3456, lon: 34.5678, place: 'Ort', net: 'us',
                    tsu: 0, alert: 'green', url: 'https://earthquake.usgs.gov/e'
                }, f);
                return buildCsv([q]);
            }""",
            felder,
        )

    def test_header_bleibt_stabil(self, page):
        csv = self._csv(page, {})
        assert csv.split("\n")[0] == HEADER_CSV

    def test_newline_im_ort_wird_ersetzt_und_gequotet(self, page):
        csv = self._csv(page, {"place": "A\nB"})
        zeilen = csv.split("\n")
        assert len(zeilen) == 2, f"Newline hat CSV-Zeile zerrissen: {csv!r}"
        assert '"A B"' in zeilen[1], f"Feld nicht gequotet/ersetzt: {zeilen[1]!r}"

    def test_semikolon_und_anfuehrungszeichen_escaped(self, page):
        csv_semi = self._csv(page, {"place": "x;y"})
        assert '"x;y"' in csv_semi.split("\n")[1], csv_semi
        csv_quote = self._csv(page, {"place": 'a"b'})
        assert '"a""b"' in csv_quote.split("\n")[1], csv_quote

    def test_formel_injektion_mit_apostroph_entschaerft(self, page):
        for payload in ["=1+1", "+CMD", "-2+3", "@SUM"]:
            csv = self._csv(page, {"place": payload, "net": payload})
            zeile = csv.split("\n")[1]
            assert "'" + payload in zeile, f"Formel nicht entschaerft ({payload}): {zeile!r}"

    def test_negative_koordinaten_bleiben_zahlen(self, page):
        csv = self._csv(page, {"lat": -118.2012, "lon": -33.5})
        zeile = csv.split("\n")[1]
        assert ";-118.2012;-33.5000;" in zeile, f"negative Koordinaten veraendert: {zeile!r}"


class TestF8RefreshOffline:
    """F8: Offline-Zustand und Refresh-Fehler ehrlich anzeigen."""

    def test_fehlschlag_zeigt_offline_banner_und_kurzen_retry(self, page):
        """Fehlgeschlagener Abruf setzt Banner, Fehlerring und 15-s-Retry."""
        ergebnis = page.evaluate(
            """async () => {
                state.quakes = [{id:'x', time:Date.now(), mag:4, depth:10, place:'p'}];
                state.offline = true;
                state.timeline = {active:false};
                window.fetchFeeds = async () => { throw new Error('offline'); };
                document.querySelector('#offlineBanner').style.display = 'none';
                document.querySelector('#offlineGen').textContent = '';
                await doRefresh();
                const ring = document.querySelector('#refreshRing');
                const toast = document.querySelector('#toasts .toast');
                return {
                    banner: document.querySelector('#offlineBanner').style.display,
                    gen: document.querySelector('#offlineGen').textContent,
                    ringError: ring.classList.contains('error'),
                    sec: document.querySelector('#refreshSec').textContent,
                    restMs: (window.nextRefreshAt || 0) - Date.now(),
                    toast: toast ? toast.textContent : ''
                };
            }"""
        )
        assert ergebnis["banner"] == "block", ergebnis
        assert ergebnis["gen"] != "", f"Datenstand fehlt im Banner: {ergebnis}"
        assert ergebnis["ringError"] is True, f"kein Fehlerzustand am Ring: {ergebnis}"
        assert int(ergebnis["sec"]) <= 30, f"Zaehler nicht verkuerzt: {ergebnis}"
        assert ergebnis["restMs"] <= 30000, f"Retry zu spaet: {ergebnis}"
        assert "fehlgeschlagen" in ergebnis["toast"], ergebnis

    def test_live_daten_fehler_werden_als_veraltet_markiert(self, page):
        """Live-Daten + Fehlschlag bleiben offline=false, gelten aber als veraltet."""
        ergebnis = page.evaluate(
            """async () => {
                const jetzt = Date.now();
                state.quakes = [{id:'x', time:jetzt-60000, mag:4, depth:10, place:'p'}];
                state.offline = false;
                state.stale = false;
                state.refNow = jetzt;
                state.lastRefresh = jetzt - 60000;
                state.timeline = {active:false};
                window.fetchFeeds = async () => { throw new Error('offline'); };
                await doRefresh();
                renderKPIs();
                return {
                    offline: state.offline,
                    stale: state.stale,
                    banner: document.querySelector('#offlineBanner').style.display,
                    gen: document.querySelector('#offlineGen').textContent,
                    badge: document.querySelector('#liveBadge').textContent,
                    kpiSub: document.querySelector('#kpi24hSub').textContent,
                    ringError: document.querySelector('#refreshRing').classList.contains('error')
                };
            }"""
        )
        assert ergebnis["offline"] is False, f"Live-Daten falsch als Demo markiert: {ergebnis}"
        assert ergebnis["stale"] is True, ergebnis
        assert ergebnis["banner"] == "block", ergebnis
        assert "Live-Stand" in ergebnis["gen"], ergebnis
        assert ergebnis["badge"] != "DEMO", f"Live-Daten als DEMO ausgezeichnet: {ergebnis}"
        assert ergebnis["badge"] == "ALT", ergebnis
        assert ergebnis["kpiSub"] == "letzter Live-Stand (veraltet)", ergebnis
        assert ergebnis["ringError"] is True, ergebnis

    def test_erfolg_setzt_now_entfernt_fehler(self, page):
        """Erfolgreicher Abruf setzt refNow auf jetzt und loescht den Fehlerzustand."""
        ergebnis = page.evaluate(
            """async () => {
                const jetzt = Date.now();
                state.quakes = [];
                state.quakeIndex = new Map();
                state.offline = true;
                state.refNow = 0;
                state.timeline = {active:false};
                document.querySelector('#offlineBanner').style.display = 'block';
                document.querySelector('#refreshRing').classList.add('error');
                window.applyFilters = () => {};
                window.scheduleSwarms = () => {};
                window.alarmCheck = () => {};
                window.fetchFeeds = async () => ({ok:1, quakes:[
                    {id:'n1', time:jetzt, lat:10, lon:20, place:'Neu', mag:4.2,
                     magKnown:true, depth:10, depthKnown:true, tsu:0, net:'us',
                     url:'https://e', alert:'', swarm:-1}
                ]});
                const vorher = Date.now();
                await doRefresh();
                const nachher = Date.now();
                return {
                    ref: state.refNow, vorher, nachher,
                    offline: state.offline,
                    banner: document.querySelector('#offlineBanner').style.display,
                    ringError: document.querySelector('#refreshRing').classList.contains('error'),
                    badge: document.querySelector('#liveBadge').textContent
                };
            }"""
        )
        assert ergebnis["vorher"] <= ergebnis["ref"] <= ergebnis["nachher"] + 50, ergebnis
        assert ergebnis["offline"] is False, ergebnis
        assert ergebnis["banner"] == "none", ergebnis
        assert ergebnis["ringError"] is False, ergebnis
        assert ergebnis["badge"] == "LIVE", ergebnis

    def test_erfolg_nach_veraltet_setzt_stale_zurueck(self, page):
        """Erfolgreicher Abruf loescht stale, Banner, ALT-Badge und Offline-Punkt."""
        ergebnis = page.evaluate(
            """async () => {
                const jetzt = Date.now();
                state.quakes = [{id:'alt', time:jetzt-60000, mag:4, depth:10, place:'p'}];
                state.quakeIndex = new Map([['alt', state.quakes[0]]]);
                state.offline = false;
                state.stale = true;
                state.refNow = jetzt;
                state.lastRefresh = jetzt - 60000;
                state.timeline = {active:false};
                document.querySelector('#offlineBanner').style.display = 'block';
                document.querySelector('#liveBadge').textContent = 'ALT';
                document.querySelector('#liveDot').classList.add('off');
                window.applyFilters = () => {};
                window.scheduleSwarms = () => {};
                window.alarmCheck = () => {};
                window.fetchFeeds = async () => ({ok:1, quakes:[
                    {id:'n1', time:jetzt, lat:10, lon:20, place:'Neu', mag:4.2,
                     magKnown:true, depth:10, depthKnown:true, tsu:0, net:'us',
                     url:'https://e', alert:'', swarm:-1}
                ]});
                await doRefresh();
                return {
                    offline: state.offline,
                    stale: state.stale,
                    banner: document.querySelector('#offlineBanner').style.display,
                    badge: document.querySelector('#liveBadge').textContent,
                    dotOff: document.querySelector('#liveDot').classList.contains('off')
                };
            }"""
        )
        assert ergebnis["offline"] is False, ergebnis
        assert ergebnis["stale"] is False, ergebnis
        assert ergebnis["banner"] == "none", ergebnis
        assert ergebnis["badge"] == "LIVE", ergebnis
        assert ergebnis["dotOff"] is False, ergebnis
