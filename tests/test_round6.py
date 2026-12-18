"""Runde 6: Verhaltenstests fuer B1-B7.

Alle Tests laufen gegen die echten Funktionen/Konstanten aus index.html
(siehe conftest.py) und pruefen Verhalten, nicht das Vorhandensein von
Bezeichnern im Quelltext.
"""

import json


def _banner_setup_js():
    return """
        const jetzt = Date.now();
        const q = {id:'x', time:jetzt-60000, lat:10, lon:20, place:'Ort',
            mag:4.0, magKnown:true, depth:10, depthKnown:true, tsu:0,
            net:'us', url:'https://e', alert:'', swarm:-1};
        state.quakes = [q];
        state.quakeIndex = new Map([['x', q]]);
        state.filtered = [];
        state.swarms = [];
        state.offline = false;
        state.stale = false;
        state.refNow = jetzt;
        state.lastRefresh = jetzt - 60000;
        state.timeline = {active:false, playing:false, cursor:jetzt, speedH:12};
        window.fetchFeeds = async () => { throw new Error('offline'); };
        window.scheduleSwarms = () => {};
        window.alarmCheck = () => {};
    """


class TestB1DrosselungUndBanner:
    """B1: Toasts gedrosselt, Backoff waechst, Banner ehrlich."""

    def test_drei_fehler_ein_toast_und_wachsender_backoff(self, page):
        ergebnis = page.evaluate(
            """async () => {
                """ + _banner_setup_js() + """
                document.querySelector('#toasts').innerHTML = '';
                await doRefresh();
                const r1 = nextRefreshAt - Date.now();
                const c1 = refreshFailCount;
                const s1 = document.querySelector('#refreshSec').textContent;
                await doRefresh();
                const r2 = nextRefreshAt - Date.now();
                const c2 = refreshFailCount;
                const s2 = document.querySelector('#refreshSec').textContent;
                await doRefresh();
                const r3 = nextRefreshAt - Date.now();
                return {
                    toasts: document.querySelectorAll('#toasts .toast').length,
                    r1, r2, r3, c1, c2, s1, s2,
                    failCount: refreshFailCount
                };
            }"""
        )
        assert ergebnis.get("toasts") == 1, ergebnis
        assert ergebnis.get("c1") == 1, ergebnis
        assert ergebnis.get("c2") == 2, ergebnis
        assert ergebnis.get("failCount") == 3, ergebnis
        assert ergebnis.get("r2", 0) >= 29000, (
            f"Backoff beim 2. Fehler nicht mindestens 30 s: {ergebnis}"
        )
        assert ergebnis.get("r2", 0) > ergebnis.get("r1", 0), ergebnis
        assert ergebnis.get("r3", 0) > ergebnis.get("r2", 0), ergebnis
        assert ergebnis.get("s2") == "30", (
            f"Countdown zeigt nicht die neue Backoff-Dauer: {ergebnis}"
        )

    def test_stale_banner_nennt_veralteten_live_stand(self, page):
        ergebnis = page.evaluate(
            """async () => {
                """ + _banner_setup_js() + """
                await doRefresh();
                const msg = document.querySelector('#offlineMsg');
                return {
                    msg: msg ? msg.textContent : null,
                    display: document.querySelector('#offlineBanner').style.display,
                    stale: state.stale
                };
            }"""
        )
        assert ergebnis.get("display") == "block", ergebnis
        assert ergebnis.get("stale") is True, ergebnis
        assert ergebnis.get("msg") is not None, ergebnis
        assert "Veralteter Live-Stand" in (ergebnis.get("msg") or ""), ergebnis

    def test_demo_banner_nennt_demo_modus(self, page):
        ergebnis = page.evaluate(
            """async () => {
                """ + _banner_setup_js() + """
                state.offline = true;
                await doRefresh();
                const msg = document.querySelector('#offlineMsg');
                return {
                    msg: msg ? msg.textContent : null,
                    display: document.querySelector('#offlineBanner').style.display
                };
            }"""
        )
        assert ergebnis.get("display") == "block", ergebnis
        assert ergebnis.get("msg") is not None, ergebnis
        assert "Demo-Modus" in (ergebnis.get("msg") or ""), ergebnis

    def test_load_embedded_setzt_demo_text(self, page):
        ergebnis = page.evaluate(
            """() => {
                const alt = Date.now() - 3*86400e3;
                EMBED.generated = '2026-12-13 19:03 UTC';
                EMBED.quakes = [['d1', alt, 10, 20, 'Ort', 4.0, 10, 0, 'us', 'https://e', '']];
                state.quakes = [];
                state.quakeIndex = new Map();
                state.offline = false;
                state.stale = false;
                loadEmbedded();
                const msg = document.querySelector('#offlineMsg');
                return {msg: msg ? msg.textContent : null};
            }"""
        )
        assert ergebnis.get("msg") is not None, ergebnis
        assert "Demo-Modus" in (ergebnis.get("msg") or ""), ergebnis


class TestB2StaleUiNeuBerechnen:
    """B2: Bei Refresh-Fehlschlag wird die UI sofort neu berechnet."""

    def test_fehler_berechnet_filterliste_neu(self, page):
        ergebnis = page.evaluate(
            """async () => {
                """ + _banner_setup_js() + """
                state.filtered = [];
                await doRefresh();
                return {
                    stale: state.stale,
                    filtered: state.filtered.map(q => q.id)
                };
            }"""
        )
        assert ergebnis.get("stale") is True, ergebnis
        assert ergebnis.get("filtered") == ["x"], (
            f"applyFilters wurde bei Fehlschlag nicht aufgerufen: {ergebnis}"
        )


class TestB3RelTimeReferenz:
    """B3: relTime akzeptiert eine Referenzzeit und nutzt sie konsistent."""

    def test_rel_time_mit_referenz(self, page):
        ergebnis = page.evaluate(
            """() => {
                const ref = Date.now();
                return {
                    mitRef: relTime(ref - 5*60000, ref),
                    ohneRef: relTime(Date.now() - 5*60000),
                    zukunft: relTime(ref + 10*60000, ref)
                };
            }"""
        )
        assert "5 Min" in (ergebnis.get("mitRef") or ""), ergebnis
        assert "in " not in (ergebnis.get("mitRef") or ""), ergebnis
        assert "5 Min" in (ergebnis.get("ohneRef") or ""), ergebnis
        assert ergebnis.get("zukunft") == "gerade eben", ergebnis

    def test_render_list_nutzt_timeline_cursor(self, page):
        ergebnis = page.evaluate(
            """() => {
                const jetzt = Date.now();
                const cursor = jetzt - 3*86400e3;
                const q = {id:'alt', time:cursor - 5*60000, lat:10, lon:20,
                    place:'Ort', mag:4.0, magKnown:true, depth:10,
                    depthKnown:true, tsu:0, net:'us', url:'https://e',
                    alert:'', swarm:-1};
                state.timeline = {active:true, playing:false, cursor:cursor, speedH:12};
                state.filters.sort = 'time-desc';
                state.swarms = [];
                state.selectedQuakeId = null;
                state.filtered = [q];
                renderList();
                const zelle = document.querySelector('#quakeTableBody .tcell');
                return {text: zelle ? zelle.textContent : null};
            }"""
        )
        text = ergebnis.get("text") or ""
        assert "5 Min" in text, f"Zeit nicht am Timeline-Cursor: {ergebnis}"
        assert "Tag" not in text, f"falsche Tagesanzeige trotz Cursor: {ergebnis}"


class TestB4OfflineGlyphen:
    """B4: Offline-Stil ohne externe Glyphen und ohne Cluster-Textlayer."""

    def test_offline_style_ohne_glyphen_url(self, page):
        style = page.evaluate("() => OFFLINE_STYLE")
        assert isinstance(style, dict), style
        assert not style.get("glyphs"), f"glyphs noch im Offline-Stil: {style}"
        assert "fonts.openmaptiles.org" not in json.dumps(style), style

    def test_offline_style_baut_ohne_fehler_und_ohne_zaehlerlayer(self, page):
        ergebnis = page.evaluate(
            """() => {
                const sources = {}, layers = {};
                window.ensureVolcanoIcons = () => {};
                window.applyLayerSettings = () => {};
                window.applySky = () => {};
                window.volcanoFC = () => ({type:'FeatureCollection', features:[]});
                window.updatePillars = () => {};
                const style = JSON.parse(JSON.stringify(OFFLINE_STYLE));
                window.map = {
                    getStyle: () => style,
                    getSource: (id) => sources[id] || null,
                    addSource: (id, spec) => { sources[id] = spec; },
                    getLayer: (id) => layers[id] || null,
                    addLayer: (spec) => { layers[spec.id] = spec; },
                    removeLayer: (id) => { delete layers[id]; }
                };
                let fehler = '';
                try { rebuildOverlays(); } catch (e) { fehler = String(e); }
                return {
                    fehler,
                    quellen: Object.keys(sources),
                    ebenen: Object.keys(layers),
                    clusterKreis: !!layers['quake-clusters'],
                    clusterZahl: !!layers['quake-cluster-count']
                };
            }"""
        )
        assert ergebnis.get("fehler") == "", ergebnis
        assert ergebnis.get("clusterKreis") is True, ergebnis
        assert ergebnis.get("clusterZahl") is False, (
            f"Text-Zaehler ohne Glyphen angelegt: {ergebnis}"
        )

    def test_live_style_hat_weiter_cluster_zaehler(self, page):
        ergebnis = page.evaluate(
            """() => {
                const sources = {}, layers = {};
                window.ensureVolcanoIcons = () => {};
                window.applyLayerSettings = () => {};
                window.applySky = () => {};
                window.volcanoFC = () => ({type:'FeatureCollection', features:[]});
                window.updatePillars = () => {};
                const style = {version:8, sources:{},
                    glyphs:'https://example.org/{fontstack}/{range}.pbf', layers:[]};
                window.map = {
                    getStyle: () => style,
                    getSource: (id) => sources[id] || null,
                    addSource: (id, spec) => { sources[id] = spec; },
                    getLayer: (id) => layers[id] || null,
                    addLayer: (spec) => { layers[spec.id] = spec; },
                    removeLayer: (id) => { delete layers[id]; }
                };
                let fehler = '';
                try { rebuildOverlays(); } catch (e) { fehler = String(e); }
                return {
                    fehler,
                    clusterKreis: !!layers['quake-clusters'],
                    clusterZahl: !!layers['quake-cluster-count']
                };
            }"""
        )
        assert ergebnis.get("fehler") == "", ergebnis
        assert ergebnis.get("clusterKreis") is True, ergebnis
        assert ergebnis.get("clusterZahl") is True, (
            f"Cluster-Zaehler im Live-Stil fehlt: {ergebnis}"
        )


class TestB5HeatmapEntkoppelt:
    """B5: Heatmap nutzt eigene ungeclusterte Quelle quakes-heat."""

    def test_heatmap_layer_nutzt_quakes_heat(self, page):
        ergebnis = page.evaluate(
            """() => {
                const sources = {}, layers = {};
                window.ensureVolcanoIcons = () => {};
                window.applyLayerSettings = () => {};
                window.applySky = () => {};
                window.volcanoFC = () => ({type:'FeatureCollection', features:[]});
                window.updatePillars = () => {};
                const style = {version:8, sources:{}, glyphs:'x', layers:[]};
                window.map = {
                    getStyle: () => style,
                    getSource: (id) => sources[id] || null,
                    addSource: (id, spec) => { sources[id] = spec; },
                    getLayer: (id) => layers[id] || null,
                    addLayer: (spec) => { layers[spec.id] = spec; },
                    removeLayer: (id) => { delete layers[id]; }
                };
                let fehler = '';
                try { rebuildOverlays(); } catch (e) { fehler = String(e); }
                const heat = layers['quake-heat'] || {};
                return {
                    fehler,
                    hatQuelle: !!sources['quakes-heat'],
                    quelleQuelle: heat.source || null,
                    filter: heat.filter,
                    quakeHeatCluster: sources['quakes-heat']
                        ? !!sources['quakes-heat'].cluster : null
                };
            }"""
        )
        assert ergebnis.get("fehler") == "", ergebnis
        assert ergebnis.get("hatQuelle") is True, ergebnis
        assert ergebnis.get("quelleQuelle") == "quakes-heat", ergebnis
        assert "point_count" not in json.dumps(ergebnis.get("filter")), ergebnis
        assert ergebnis.get("quakeHeatCluster") is False, ergebnis

    def test_apply_filters_fuellt_quakes_heat_mit_gleichen_features(self, page):
        ergebnis = page.evaluate(
            """() => {
                const daten = {};
                const jetzt = Date.now();
                const q = {id:'h1', time:jetzt-60000, lat:10, lon:20, place:'Ort',
                    mag:5.0, magKnown:true, depth:10, depthKnown:true, tsu:0,
                    net:'us', url:'https://e', alert:'', swarm:-1};
                state.quakes = [q];
                state.filtered = [];
                state.swarms = [];
                state.offline = false;
                state.snapshotRef = null;
                state.refNow = jetzt;
                state.timeline = {active:false, playing:false, cursor:jetzt, speedH:12};
                window.map = {
                    getSource: (id) => (id === 'quakes' || id === 'quakes-heat')
                        ? {setData: (d) => { daten[id] = d; }} : null
                };
                applyFilters();
                const quakes = (daten.quakes && daten.quakes.features) || [];
                const heat = (daten['quakes-heat'] && daten['quakes-heat'].features) || [];
                return {
                    quakesIds: quakes.map(f => f.properties && f.properties.id),
                    heatIds: heat.map(f => f.properties && f.properties.id),
                    quakesProps: quakes.map(f => f.properties),
                    heatProps: heat.map(f => f.properties)
                };
            }"""
        )
        assert ergebnis.get("quakesIds") == ["h1"], ergebnis
        assert ergebnis.get("heatIds") == ["h1"], ergebnis
        assert ergebnis.get("heatProps") == ergebnis.get("quakesProps"), ergebnis


class TestB6UnbekannteWerte:
    """B6: Unbekannte Magnitude/Tiefe nicht wie echte 0 behandeln."""

    def test_filter_unbekannte_tiefe_nicht_in_0_70(self, page):
        ergebnis = page.evaluate(
            """() => {
                const ref = Date.now();
                const unbekannt = {id:'u', time:ref-3600e3, mag:0, magKnown:false,
                    depth:0, depthKnown:false, place:'Unbekannt'};
                const basis = {minMag:0, hours:24, dMin:0, dMax:70, search:'', sort:'time-desc'};
                const flach = filterQuakes([unbekannt], basis, ref).map(q => q.id);
                const alle = filterQuakes([unbekannt], Object.assign({}, basis, {dMax:9999}), ref)
                    .map(q => q.id);
                return {flach, alle};
            }"""
        )
        assert ergebnis.get("flach") == [], (
            f"Unbekannte Tiefe faellt in 0-70 km: {ergebnis}"
        )
        assert ergebnis.get("alle") == ["u"], ergebnis

    def test_filter_unbekannte_magnitude_erst_ab_minmag_null(self, page):
        ergebnis = page.evaluate(
            """() => {
                const ref = Date.now();
                const unbekannt = {id:'u', time:ref-3600e3, mag:0, magKnown:false,
                    depth:10, depthKnown:true, place:'Unbekannt'};
                const basis = {minMag:2, hours:24, dMin:0, dMax:9999, search:'', sort:'time-desc'};
                const mitZwei = filterQuakes([unbekannt], basis, ref).map(q => q.id);
                const mitNull = filterQuakes([unbekannt], Object.assign({}, basis, {minMag:0}), ref)
                    .map(q => q.id);
                return {mitZwei, mitNull};
            }"""
        )
        assert ergebnis.get("mitZwei") == [], ergebnis
        assert ergebnis.get("mitNull") == ["u"], ergebnis

    def test_histogramm_zaehlt_unbekannte_magnitude_separat(self, page):
        ergebnis = page.evaluate(
            """() => {
                const rects = [];
                const ctx = {
                    scale(){}, clearRect(){}, beginPath(){}, moveTo(){}, lineTo(){},
                    stroke(){}, fillText(){},
                    createLinearGradient(){ return {addColorStop(){}}; },
                    fillRect(x, y, w, h){ rects.push({x, y, w, h}); }
                };
                const cv = document.querySelector('#histCanvas');
                cv.getContext = () => ctx;
                const jetzt = Date.now();
                state.filtered = [
                    {id:'u', time:jetzt, place:'U', mag:0, magKnown:false,
                     depth:0, depthKnown:false},
                    {id:'m3', time:jetzt, place:'M3', mag:3.0, magKnown:true,
                     depth:10, depthKnown:true}
                ];
                drawHist();
                const note = document.querySelector('#histNote');
                return {
                    rects,
                    note: note ? note.textContent : null
                };
            }"""
        )
        rects = ergebnis.get("rects") or []
        assert len(rects) == 9, ergebnis
        assert rects[0].get("h") == 0, (
            f"Unbekannte Magnitude landet im M<1-Bin: {ergebnis}"
        )
        assert rects[3].get("h", 0) > 0, (
            f"M3-Bin fehlt: {ergebnis}"
        )
        note = ergebnis.get("note") or ""
        assert "unbekannt" in note.lower(), ergebnis
        assert "1" in note, ergebnis

    def test_karte_circle_farbe_hat_depth_known_fallback(self, page):
        ergebnis = page.evaluate(
            """() => {
                const sources = {}, layers = {};
                window.ensureVolcanoIcons = () => {};
                window.applyLayerSettings = () => {};
                window.applySky = () => {};
                window.volcanoFC = () => ({type:'FeatureCollection', features:[]});
                window.updatePillars = () => {};
                const style = {version:8, sources:{}, glyphs:'x', layers:[]};
                window.map = {
                    getStyle: () => style,
                    getSource: (id) => sources[id] || null,
                    addSource: (id, spec) => { sources[id] = spec; },
                    getLayer: (id) => layers[id] || null,
                    addLayer: (spec) => { layers[spec.id] = spec; },
                    removeLayer: (id) => { delete layers[id]; }
                };
                let fehler = '';
                try { rebuildOverlays(); } catch (e) { fehler = String(e); }
                const circle = layers['quake-circles'] || {};
                const heat = layers['quake-heat'] || {};
                const paint = circle.paint || {};
                const heatPaint = heat.paint || {};
                return {
                    fehler,
                    circleColor: paint['circle-color'],
                    heatWeight: heatPaint['heatmap-weight']
                };
            }"""
        )
        assert ergebnis.get("fehler") == "", ergebnis
        color = json.dumps(ergebnis.get("circleColor"))
        assert "depthKnown" in color, ergebnis
        assert "#64748b" in color.lower(), ergebnis
        weight = json.dumps(ergebnis.get("heatWeight"))
        assert "magKnown" in weight, ergebnis
        assert "#64748b" not in weight, ergebnis

    def test_liste_sortiert_unbekannte_tiefe_ans_ende(self, page):
        ergebnis = page.evaluate(
            """() => {
                const jetzt = Date.now();
                const mk = (id, depth, depthKnown) => ({id, time:jetzt-3600e3,
                    lat:10, lon:20, place:'Ort', mag:4.0, magKnown:true,
                    depth, depthKnown, tsu:0, net:'us', url:'https://e',
                    alert:'', swarm:-1});
                state.filters.sort = 'depth-desc';
                state.swarms = [];
                state.selectedQuakeId = null;
                state.filtered = [
                    mk('ohne', 0, false),
                    mk('tief', 300, true),
                    mk('flach', 20, true)
                ];
                renderList();
                return Array.from(document.querySelectorAll('#quakeTableBody tr'))
                    .map(tr => tr.dataset.id);
            }"""
        )
        assert ergebnis == ["tief", "flach", "ohne"], (
            f"Unbekannte Tiefe nicht am Ende: {ergebnis}"
        )


class TestB7ServerCacheAlter:
    """B7: Veralteter lokaler Server-Cache wird nicht als Live deklariert."""

    def _feature(self, fid, time):
        return {
            "id": fid,
            "type": "Feature",
            "geometry": {"coordinates": [10, 20, 5]},
            "properties": {
                "mag": 4.0,
                "place": "Ort " + fid,
                "time": time,
                "tsunami": 0,
                "net": "us",
                "url": "https://e",
                "alert": "",
            },
        }

    def test_alter_cache_mit_usgs_ausfall_ist_stale(self, page):
        alt = page.evaluate("() => Date.now() - 3*86400e3")
        feature = self._feature("old", alt)
        ergebnis = page.evaluate(
            """async (args) => {
                const {alt, feature} = args;
                window.fetchJson = async (url) => {
                    if (url === LOCAL_FEED) {
                        return {generated:'alt', generated_epoch_ms: alt,
                                features: [feature]};
                    }
                    throw new Error('usgs down');
                };
                feedErrors.length = 0;
                const res = await fetchFeeds();
                return {
                    stale: res.stale,
                    generated: res.generated,
                    source: res.source,
                    ids: res.quakes.map(q => q.id)
                };
            }""",
            {"alt": alt, "feature": feature},
        )
        assert ergebnis.get("stale") is True, ergebnis
        assert ergebnis.get("ids") == ["old"], ergebnis
        assert ergebnis.get("generated") == alt, ergebnis
        assert ergebnis.get("source") != "live", ergebnis

    def test_alter_cache_aber_frisches_usgs_nutzt_usgs(self, page):
        alt = page.evaluate("() => Date.now() - 3*86400e3")
        old_feature = self._feature("old", alt)
        fresh_feature = self._feature("fresh", alt + 3 * 86400e3)
        ergebnis = page.evaluate(
            """async (args) => {
                const {alt, oldFeature, freshFeature} = args;
                window.fetchJson = async (url) => {
                    if (url === LOCAL_FEED) {
                        return {generated:'alt', generated_epoch_ms: alt,
                                features: [oldFeature]};
                    }
                    if (url === FEED_URLS.hour) {
                        return {features: [freshFeature]};
                    }
                    return {features: []};
                };
                feedErrors.length = 0;
                const res = await fetchFeeds();
                return {
                    stale: res.stale,
                    source: res.source,
                    ids: res.quakes.map(q => q.id)
                };
            }""",
            {
                "alt": alt,
                "oldFeature": old_feature,
                "freshFeature": fresh_feature,
            },
        )
        ids = ergebnis.get("ids") or []
        assert "fresh" in ids, f"Frisches USGS-Feature fehlt: {ergebnis}"
        assert "old" not in ids, f"Veralteter Cache wurde verwendet: {ergebnis}"
        assert ergebnis.get("stale") is False, ergebnis
        assert ergebnis.get("source") == "live", ergebnis


class TestB7DoRefreshStaleCache:
    """B7: doRefresh mit stale Server-Cache bleibt ALT und nennt Cache-Datum."""

    def test_do_refresh_stale_cache_badge_alt_und_banner_datum(self, page):
        cache_time = page.evaluate("() => Date.now() - 3*86400e3")
        ergebnis = page.evaluate(
            """async (cacheTime) => {
                const q = {id:'cache1', time:cacheTime, lat:10, lon:20, place:'Ort',
                    mag:4.0, magKnown:true, depth:10, depthKnown:true, tsu:0,
                    net:'us', url:'https://e', alert:'', swarm:-1};
                state.quakes = [];
                state.quakeIndex = new Map();
                state.filtered = [];
                state.swarms = [];
                state.offline = true;
                state.stale = false;
                state.lastRefresh = 0;
                state.timeline = {active:false, playing:false, cursor:Date.now(), speedH:12};
                window.scheduleSwarms = () => {};
                window.alarmCheck = () => {};
                window.fetchFeeds = async () => ({
                    ok: 1, quakes: [q], stale: true, generated: cacheTime,
                    source: 'local-stale'
                });
                await doRefresh();
                const msg = document.querySelector('#offlineMsg');
                return {
                    stale: state.stale,
                    offline: state.offline,
                    lastRefresh: state.lastRefresh,
                    badge: document.querySelector('#liveBadge').textContent,
                    banner: document.querySelector('#offlineBanner').style.display,
                    msg: msg ? msg.textContent : null
                };
            }""",
            cache_time,
        )
        assert ergebnis.get("stale") is True, ergebnis
        assert ergebnis.get("offline") is False, ergebnis
        assert ergebnis.get("lastRefresh") == cache_time, ergebnis
        assert ergebnis.get("badge") == "ALT", ergebnis
        assert ergebnis.get("banner") == "block", ergebnis
        msg = ergebnis.get("msg") or ""
        assert "Server-Cache vom" in msg, ergebnis
        assert "veraltet" in msg, ergebnis
