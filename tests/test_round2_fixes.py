"""Verhaltenstests Runde 2: F1-F6 gegen die echten Funktionen aus index.html."""


class TestF1LiveRefNow:
    """F1: state.refNow wird bei jedem erfolgreichen Live-Abruf aktualisiert."""

    def test_do_refresh_setzt_ref_now_auch_online(self, page):
        """Im Live-Betrieb (offline=false) setzt doRefresh refNow auf jetzt."""
        ergebnis = page.evaluate(
            """async () => {
                const alterWert = Date.now() - 3600e3;
                state.quakes = [];
                state.quakeIndex = new Map();
                state.offline = false;
                state.refNow = alterWert;
                state.timeline = {active:false};
                window.applyFilters = () => {};
                window.scheduleSwarms = () => {};
                window.alarmCheck = () => {};
                window.fetchFeeds = async () => ({ok:1, quakes:[
                    {id:'live1', time:Date.now(), lat:10, lon:20, place:'Live', mag:4.2,
                     magKnown:true, depth:10, depthKnown:true, tsu:0, net:'us',
                     url:'https://e', alert:'', swarm:-1}
                ]});
                const vorher = Date.now();
                await doRefresh();
                const nachher = Date.now();
                return {refNow: state.refNow, alterWert, vorher, nachher,
                        offline: state.offline};
            }"""
        )
        assert ergebnis["offline"] is False, ergebnis
        assert ergebnis["refNow"] > ergebnis["alterWert"] + 1800e3, (
            f"refNow wurde im Live-Betrieb nicht aktualisiert: {ergebnis}"
        )
        assert ergebnis["vorher"] - 50 <= ergebnis["refNow"] <= ergebnis["nachher"] + 50, (
            f"refNow entspricht nicht der echten Uhrzeit: {ergebnis}"
        )


class TestF2KpiWerte:
    """F2: KPIs waehlen nur bekannte Magnituden und Tiefen."""

    def test_render_kpis_zeigt_bekannte_magnitude_statt_unbekannt(self, page):
        """Ein unbekanntes Beben (M 0) verdraengt keine bekannte Magnitude M 5.4."""
        ergebnis = page.evaluate(
            """() => {
                const now = Date.now();
                state.refNow = now;
                state.offline = false;
                state.quakes = [
                    {id:'unk', time:now-1000, mag:0, magKnown:false,
                     depth:0, depthKnown:false, place:'Unbekannt'},
                    {id:'bek', time:now-2000, mag:5.4, magKnown:true,
                     depth:70, depthKnown:true, place:'Bekannter Ort'}
                ];
                renderKPIs();
                return {
                    max: document.querySelector('#kpiMax').textContent,
                    maxSub: document.querySelector('#kpiMaxSub').textContent,
                    deep: document.querySelector('#kpiDeep').textContent,
                    deepSub: document.querySelector('#kpiDeepSub').textContent
                };
            }"""
        )
        assert ergebnis["max"] == "M 5,4", ergebnis
        assert ergebnis["maxSub"] == "Bekannter Ort", ergebnis
        assert ergebnis["deep"] == "70,0 km", ergebnis
        assert ergebnis["deepSub"] == "Bekannter Ort", ergebnis

    def test_render_kpis_ignoriert_unbekannte_mag_wenn_bekannte_negativ(self, page):
        """Unbekannte Magnitude 0 darf eine bekannte negative Magnitude nicht verdraengen."""
        ergebnis = page.evaluate(
            """() => {
                const now = Date.now();
                state.refNow = now;
                state.offline = false;
                state.quakes = [
                    {id:'unk', time:now-1000, mag:0, magKnown:false,
                     depth:0, depthKnown:false, place:'Unbekannt'},
                    {id:'neg', time:now-2000, mag:-0.5, magKnown:true,
                     depth:0, depthKnown:false, place:'Leicht'}
                ];
                renderKPIs();
                return {max: document.querySelector('#kpiMax').textContent,
                        deep: document.querySelector('#kpiDeep').textContent};
            }"""
        )
        assert ergebnis["max"] == "M -0,5", ergebnis
        assert ergebnis["deep"] == "unbekannt", (
            f"unbekannte Tiefe darf nicht als 0,0 km erscheinen: {ergebnis}"
        )

    def test_render_kpis_unbekannte_tiefe_allein_zeigt_unbekannt(self, page):
        """Ohne bekannte Tiefe zeigt das KPI 'unbekannt' statt '0,0 km'."""
        ergebnis = page.evaluate(
            """() => {
                const now = Date.now();
                state.refNow = now;
                state.offline = false;
                state.quakes = [
                    {id:'u1', time:now-1000, mag:4.0, magKnown:true,
                     depth:0, depthKnown:false, place:'Ort A'},
                    {id:'u2', time:now-2000, mag:3.0, magKnown:true,
                     depth:0, depthKnown:false, place:'Ort B'}
                ];
                renderKPIs();
                return {deep: document.querySelector('#kpiDeep').textContent};
            }"""
        )
        assert ergebnis["deep"] == "unbekannt", ergebnis


class TestF3ChipMax:
    """F3: Chip 'Max' waehlt nur Beben mit bekannter Magnitude."""

    def test_update_chips_zeigt_bekannte_magnitude(self, page):
        """Unbekannte Magnitude 0 verdraengt keine bekannte Magnitude M 5.4."""
        ergebnis = page.evaluate(
            """() => {
                const now = Date.now();
                state.refNow = now;
                state.swarms = [];
                state.quakes = [
                    {id:'unk', time:now-1000, mag:0, magKnown:false,
                     depth:0, depthKnown:false, place:'Unbekannt'},
                    {id:'bek', time:now-2000, mag:5.4, magKnown:true,
                     depth:70, depthKnown:true, place:'Bekannter Ort'}
                ];
                updateChips();
                return document.querySelector('#chipMax').textContent;
            }"""
        )
        assert ergebnis == "M 5,4", ergebnis

    def test_update_chips_ignoriert_unbekannte_mag_bei_negativer_bekannter(self, page):
        """Unbekannte Magnitude 0 darf eine bekannte negative Magnitude nicht verdraengen."""
        ergebnis = page.evaluate(
            """() => {
                const now = Date.now();
                state.refNow = now;
                state.swarms = [];
                state.quakes = [
                    {id:'neg', time:now-1000, mag:-0.5, magKnown:true,
                     depth:10, depthKnown:true, place:'Leicht'},
                    {id:'unk', time:now-2000, mag:0, magKnown:false,
                     depth:0, depthKnown:false, place:'Unbekannt'}
                ];
                updateChips();
                return document.querySelector('#chipMax').textContent;
            }"""
        )
        assert ergebnis == "M -0,5", ergebnis


class TestF4CsvExport:
    """F4: CSV-Export erhaelt 'unbekannt' und wirft nicht bei String-Koordinaten."""

    def test_export_csv_schreibt_unbekannt_und_vertraegt_string_koordinaten(self, page):
        """exportCsv exportiert unbekannte Werte als 'unbekannt' und parst lat/lon als Zahl."""
        ergebnis = page.evaluate(
            """async () => {
                const blobs = [];
                const altCreate = URL.createObjectURL;
                const altRevoke = URL.revokeObjectURL;
                const altClick = HTMLAnchorElement.prototype.click;
                URL.createObjectURL = (b) => { blobs.push(b); return 'blob:test'; };
                URL.revokeObjectURL = () => {};
                HTMLAnchorElement.prototype.click = () => {};
                try {
                    state.filtered = [
                        {id:'q1', time: 1797186860590, mag:0, magKnown:false,
                         depth:0, depthKnown:false, lat:'12.3456', lon:'34.5678',
                         place:'Ort', net:'us', tsu:0, alert:'', url:'https://e'},
                        {id:'q2', time: 1797186860000, mag:5.4, magKnown:true,
                         depth:70, depthKnown:true, lat:10, lon:20,
                         place:'Bekannt', net:'us', tsu:0, alert:'', url:'https://e'}
                    ];
                    exportCsv();
                    const text = blobs.length ? await blobs[0].text() : '';
                    return {count: blobs.length, text};
                } finally {
                    URL.createObjectURL = altCreate;
                    URL.revokeObjectURL = altRevoke;
                    HTMLAnchorElement.prototype.click = altClick;
                }
            }"""
        )
        assert ergebnis["count"] == 1, ergebnis
        zeilen = ergebnis["text"].lstrip("\ufeff").split("\n")
        assert zeilen[0] == (
            "id;zeit_utc;magnitude;tiefe_km;breite;laenge;ort;netz;tsunami;alert;url"
        ), zeilen[0]
        unbekannt = next(z for z in zeilen if z.startswith("q1;"))
        assert ";unbekannt;unbekannt;12.3456;34.5678;" in unbekannt, unbekannt
        bekannt = next(z for z in zeilen if z.startswith("q2;"))
        assert ";5,4;70;10.0000;20.0000;" in bekannt, bekannt


class TestF5KartenTooltip:
    """F5: quakeFC liefert Known-Flags, Tooltip zeigt unbekannt statt erfundener Werte."""

    def test_quake_fc_enthaelt_mag_und_depth_known(self, page):
        """quakeFC nimmt magKnown und depthKnown in die Feature-Properties auf."""
        props = page.evaluate(
            """() => {
                const fc = quakeFC([
                    {id:'u', lon:20, lat:10, mag:0, magKnown:false, depth:0,
                     depthKnown:false, place:'Unbekannt', time:1000, tsu:0, alert:''},
                    {id:'k', lon:21, lat:11, mag:5.4, magKnown:true, depth:70,
                     depthKnown:true, place:'Bekannt', time:2000, tsu:0, alert:''}
                ]);
                return fc.features.map(f => f.properties);
            }"""
        )
        assert props[0]["magKnown"] is False, props[0]
        assert props[0]["depthKnown"] is False, props[0]
        assert props[1]["magKnown"] is True, props[1]
        assert props[1]["depthKnown"] is True, props[1]

    def test_tooltip_zeigt_unbekannt_statt_null_werten(self, page):
        """Tooltip fuer unbekannte Magnitude/Tiefe zeigt 'unbekannt', nicht M 0.0."""
        html = page.evaluate(
            """() => {
                const fc = quakeFC([{id:'u', lon:20, lat:10, mag:0,
                    magKnown:false, depth:0, depthKnown:false,
                    place:'Unbekannt', time:1000, tsu:0, alert:''}]);
                return quakeTooltipHtml(fc.features[0].properties);
            }"""
        )
        assert "unbekannt" in html, html
        assert "M 0,0" not in html, html
        assert "0,0 km" not in html, html
        assert "#fb923c" in html, f"neutrale magClass-Farbe fehlt: {html}"

    def test_tooltip_zeigt_bekannte_werte_und_farbe(self, page):
        """Tooltip fuer bekannte Werte zeigt Magnitude, Tiefe und passende Farbe."""
        html = page.evaluate(
            """() => {
                const fc = quakeFC([{id:'k', lon:20, lat:10, mag:5.4,
                    magKnown:true, depth:70, depthKnown:true,
                    place:'Bekannt', time:1000, tsu:0, alert:''}]);
                return quakeTooltipHtml(fc.features[0].properties);
            }"""
        )
        assert "M 5,4" in html, html
        assert "70,0 km tief" in html, html
        assert "#f87171" in html, f"magClass(5.4,true)-Farbe fehlt: {html}"
        assert "Bekannt" in html, html


class TestF6KpiPlaceFehlt:
    """F6: renderKPIs wirft nicht, wenn einem Beben der Ort fehlt."""

    def test_render_kpis_ohne_place_wirft_nicht(self, page):
        """place undefined fuehrt nicht zu TypeError in renderKPIs."""
        ergebnis = page.evaluate(
            """() => {
                const now = Date.now();
                state.refNow = now;
                state.offline = false;
                state.quakes = [
                    {id:'ohneOrt', time:now-1000, mag:5.4, magKnown:true,
                     depth:70, depthKnown:true}
                ];
                let fehler = '';
                try { renderKPIs(); } catch (e) { fehler = String(e); }
                return {
                    fehler,
                    max: document.querySelector('#kpiMax').textContent,
                    maxSub: document.querySelector('#kpiMaxSub').textContent,
                    deep: document.querySelector('#kpiDeep').textContent,
                    deepSub: document.querySelector('#kpiDeepSub').textContent
                };
            }"""
        )
        assert ergebnis["fehler"] == "", ergebnis
        assert ergebnis["max"] == "M 5,4", ergebnis
        assert ergebnis["deep"] == "70,0 km", ergebnis
        assert ergebnis["maxSub"] == "—", ergebnis
        assert ergebnis["deepSub"] == "—", ergebnis
