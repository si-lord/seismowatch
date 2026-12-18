"""Runde 5: Verhaltenstests fuer F-01, D-01, A-01 und R-01.

Alle Tests laufen gegen die echten Funktionen/Listener aus index.html
(siehe conftest.py) und pruefen Verhalten, nicht Quelltext.
"""


class TestRunde5:
    """F-01: Zeitraffer im Offline/Demo-Modus bezieht sich auf den Snapshot."""

    def test_tl_set_range_offline_nutzt_snapshot_stand(self, page):
        ergebnis = page.evaluate(
            """() => {
                const sl = document.createElement('input');
                sl.type = 'range'; sl.id = 'tlSlider';
                document.body.appendChild(sl);
                for (const id of ['tlFrom', 'tlTo', 'tlCursor']) {
                    const el = document.createElement('span');
                    el.id = id;
                    document.body.appendChild(el);
                }
                const snap = Date.now() - 5 * 86400e3;
                state.offline = true;
                state.snapshotRef = snap;
                state.timeline = {active: false, playing: false, cursor: Date.now(), speedH: 12};
                tlSetRange();
                return {
                    snap,
                    max: Number(sl.max),
                    min: Number(sl.min),
                    step: Number(sl.step),
                    value: Number(sl.value),
                    cursor: state.timeline.cursor
                };
            }"""
        )
        assert ergebnis["max"] == ergebnis["snap"], ergebnis
        assert ergebnis["min"] == ergebnis["snap"] - 7 * 86400_000, ergebnis
        assert ergebnis["step"] == 3600_000, ergebnis
        assert ergebnis["value"] == ergebnis["snap"], ergebnis
        assert ergebnis["cursor"] == ergebnis["snap"], ergebnis

    def test_tl_set_range_online_nutzt_jetzt_zeit(self, page):
        ergebnis = page.evaluate(
            """() => {
                const sl = document.createElement('input');
                sl.type = 'range'; sl.id = 'tlSlider';
                document.body.appendChild(sl);
                for (const id of ['tlFrom', 'tlTo', 'tlCursor']) {
                    const el = document.createElement('span');
                    el.id = id;
                    document.body.appendChild(el);
                }
                const snap = Date.now() - 5 * 86400e3;
                state.offline = false;
                state.snapshotRef = snap;
                state.timeline = {active: false, playing: false, cursor: snap, speedH: 12};
                const before = Date.now();
                tlSetRange();
                const after = Date.now();
                return {
                    snap, before, after,
                    max: Number(sl.max),
                    min: Number(sl.min),
                    value: Number(sl.value),
                    cursor: state.timeline.cursor
                };
            }"""
        )
        assert ergebnis["before"] <= ergebnis["max"] <= ergebnis["after"], ergebnis
        assert ergebnis["max"] != ergebnis["snap"], ergebnis
        assert ergebnis["value"] == ergebnis["max"], ergebnis
        assert ergebnis["cursor"] == ergebnis["max"], ergebnis
        assert ergebnis["min"] == ergebnis["max"] - 7 * 86400_000, ergebnis

    def test_timeline_aktivierung_nutzt_snapshot_basis(self, page):
        ergebnis = page.evaluate(
            """() => {
                const sl = document.createElement('input');
                sl.type = 'range'; sl.id = 'tlSlider';
                sl.min = '0'; sl.max = '100'; sl.value = '50';
                document.body.appendChild(sl);
                for (const id of ['tlFrom', 'tlTo', 'tlCursor']) {
                    const el = document.createElement('span');
                    el.id = id;
                    document.body.appendChild(el);
                }
                const bar = document.createElement('div');
                bar.id = 'timelineBar';
                document.body.appendChild(bar);
                const snap = Date.now() - 5 * 86400e3;
                state.offline = true;
                state.snapshotRef = snap;
                state.refNow = snap;
                state.quakes = [];
                state.filtered = [];
                state.swarms = [];
                state.filters = {minMag: 0, hours: 24, dMin: 0, dMax: 9999, search: '', sort: 'time-desc'};
                state.timeline = {active: false, playing: false, cursor: Date.now(), speedH: 12};
                setTimeline(true);
                return {
                    snap,
                    active: state.timeline.active,
                    cursor: state.timeline.cursor,
                    value: Number(sl.value),
                    max: Number(sl.max),
                    min: Number(sl.min)
                };
            }"""
        )
        assert ergebnis["active"] is True, ergebnis
        assert ergebnis["max"] == ergebnis["snap"], ergebnis
        assert ergebnis["value"] == ergebnis["snap"], ergebnis
        assert ergebnis["cursor"] == ergebnis["snap"], ergebnis

    def test_offline_zeitraffer_zeigt_snapshot_beben(self, page):
        ergebnis = page.evaluate(
            """() => {
                const sl = document.createElement('input');
                sl.type = 'range'; sl.id = 'tlSlider';
                document.body.appendChild(sl);
                for (const id of ['tlFrom', 'tlTo', 'tlCursor']) {
                    const el = document.createElement('span');
                    el.id = id;
                    document.body.appendChild(el);
                }
                const bar = document.createElement('div');
                bar.id = 'timelineBar';
                document.body.appendChild(bar);
                const now = Date.now();
                const qtime = now - 5 * 86400e3;
                state.quakeIndex = new Map();
                state.quakes = [];
                state.filtered = [];
                state.swarms = [];
                state.offline = false;
                state.snapshotRef = null;
                state.filters = {minMag: 0, hours: 24, dMin: 0, dMax: 9999, search: '', sort: 'time-desc'};
                state.timeline = {active: false, playing: false, cursor: now, speedH: 12};
                EMBED.quakes = [
                    ['demo1', qtime, 19.4, -155.3, 'Hawaii', 5.4, 34.1, 0, 'hv', 'https://e', '']
                ];
                loadEmbedded();
                setTimeline(true);
                return {
                    offline: state.offline,
                    snapshotRef: state.snapshotRef,
                    cursor: state.timeline.cursor,
                    filteredIds: state.filtered.map(q => q.id),
                    tableText: document.querySelector('#quakeTableBody').textContent,
                    quakeTime: qtime
                };
            }"""
        )
        assert ergebnis["offline"] is True, ergebnis
        assert ergebnis["snapshotRef"] == ergebnis["quakeTime"] + 1000, ergebnis
        assert ergebnis["cursor"] == ergebnis["snapshotRef"], ergebnis
        assert ergebnis["filteredIds"] == ["demo1"], ergebnis
        assert "Hawaii" in ergebnis["tableText"], ergebnis


class TestRunde5UnbekannteWerte:
    """D-01: Unbekannte Tiefe/Energie nicht als echte 0-Werte darstellen."""

    def test_liste_unbekannte_tiefe_ohne_km(self, page):
        ergebnis = page.evaluate(
            """() => {
                const mkQ = (id, depth, depthKnown) => ({
                    id, time: Date.now() - 3600e3, lat: 10, lon: 20, place: 'Testort',
                    mag: 4.2, magKnown: true, depth, depthKnown, tsu: 0,
                    net: 'us', url: 'https://example.org/x', alert: '', swarm: -1
                });
                state.swarms = [];
                state.filters = {minMag: 0, hours: 24, dMin: 0, dMax: 9999, search: '', sort: 'time-desc'};
                state.quakes = [
                    mkQ('unbekannt', 0, false),
                    mkQ('bekannt', 34.1, true)
                ];
                state.filtered = state.quakes.slice();
                renderList();
                const nachId = {};
                for (const tr of document.querySelectorAll('#quakeTableBody tr')) {
                    nachId[tr.dataset.id] = tr.querySelector('td.dcell').textContent;
                }
                return nachId;
            }"""
        )
        assert ergebnis["unbekannt"] == "unbekannt", ergebnis
        assert "km" not in ergebnis["unbekannt"], ergebnis
        assert ergebnis["bekannt"] == "34,1 km", ergebnis

    def test_popup_unbekannte_tiefe_und_energie_ohne_falschwerte(self, page):
        ergebnis = page.evaluate(
            """() => {
                const q = {
                    id: 'popup1', time: Date.now(), lat: 10, lon: 20, place: 'Ort',
                    mag: 0, magKnown: false, depth: 0, depthKnown: false, tsu: 0,
                    net: 'us', url: 'https://example.org/x', alert: '', swarm: -1
                };
                const div = document.createElement('div');
                div.innerHTML = quakePopupHTML(q);
                const keys = Array.from(div.querySelectorAll('.pop-grid .k'));
                const findVal = (label) => {
                    const key = keys.find(el => el.textContent.includes(label));
                    return key ? key.nextElementSibling : null;
                };
                const depth = findVal('Tiefe');
                const energy = findVal('Energie');
                return {
                    depthText: depth ? depth.textContent : null,
                    depthStyle: depth ? depth.getAttribute('style') : null,
                    energyText: energy ? energy.textContent : null
                };
            }"""
        )
        assert ergebnis["depthText"] == "unbekannt", ergebnis
        assert "km" not in ergebnis["depthText"], ergebnis
        assert "var(--muted)" in (ergebnis["depthStyle"] or ""), ergebnis
        assert "ff1744" not in (ergebnis["depthStyle"] or "").lower(), ergebnis
        assert ergebnis["energyText"] == "unbekannt", ergebnis
        assert "TNT" not in ergebnis["energyText"], ergebnis

    def test_popup_bekannte_tiefe_und_energie_mit_einheit(self, page):
        ergebnis = page.evaluate(
            """() => {
                const q = {
                    id: 'popup2', time: Date.now(), lat: 10, lon: 20, place: 'Ort',
                    mag: 5.4, magKnown: true, depth: 34.1, depthKnown: true, tsu: 0,
                    net: 'us', url: 'https://example.org/x', alert: '', swarm: -1
                };
                const div = document.createElement('div');
                div.innerHTML = quakePopupHTML(q);
                const keys = Array.from(div.querySelectorAll('.pop-grid .k'));
                const findVal = (label) => {
                    const key = keys.find(el => el.textContent.includes(label));
                    return key ? key.nextElementSibling : null;
                };
                const depth = findVal('Tiefe');
                const energy = findVal('Energie');
                return {
                    depthText: depth ? depth.textContent : null,
                    depthStyle: depth ? depth.getAttribute('style') : null,
                    energyText: energy ? energy.textContent : null,
                    expectedColor: colorForDepth(34.1)
                };
            }"""
        )
        assert ergebnis["depthText"] == "34,1 km", ergebnis
        assert ergebnis["expectedColor"] in (ergebnis["depthStyle"] or ""), ergebnis
        assert "var(--muted)" not in (ergebnis["depthStyle"] or ""), ergebnis
        assert ergebnis["energyText"].endswith(" TNT"), ergebnis
        assert ergebnis["energyText"] != "unbekannt", ergebnis


class TestRunde5SpaceTaste:
    """A-01: Space auf fokussiertem Button wird nicht als Play/Pause gekapert."""

    def test_space_auf_fokussiertem_button_nicht_abgefangen(self, page):
        ergebnis = page.evaluate(
            """() => {
                state.timeline = {active: true, playing: false, cursor: Date.now(), speedH: 12};
                window.__calls = [];
                window.startPlay = () => window.__calls.push('startPlay');
                window.stopPlay = () => window.__calls.push('stopPlay');
                const btn = document.createElement('button');
                btn.id = 'testBtn';
                btn.textContent = 'Zeitraffer';
                document.body.appendChild(btn);
                btn.focus();
                const ev = new KeyboardEvent('keydown', {
                    key: ' ', bubbles: true, cancelable: true
                });
                const dispatchResult = btn.dispatchEvent(ev);
                return {
                    focused: document.activeElement === btn,
                    calls: window.__calls.slice(),
                    defaultPrevented: ev.defaultPrevented,
                    dispatchResult
                };
            }"""
        )
        assert ergebnis["focused"] is True, ergebnis
        assert ergebnis["calls"] == [], ergebnis
        assert ergebnis["defaultPrevented"] is False, ergebnis
        assert ergebnis["dispatchResult"] is True, ergebnis

    def test_space_auf_normalem_hintergrund_startet_zeitraffer(self, page):
        ergebnis = page.evaluate(
            """() => {
                state.timeline = {active: true, playing: false, cursor: Date.now(), speedH: 12};
                window.__calls = [];
                window.startPlay = () => window.__calls.push('startPlay');
                window.stopPlay = () => window.__calls.push('stopPlay');
                const ev = new KeyboardEvent('keydown', {
                    key: ' ', bubbles: true, cancelable: true
                });
                document.body.dispatchEvent(ev);
                return {
                    calls: window.__calls.slice(),
                    defaultPrevented: ev.defaultPrevented
                };
            }"""
        )
        assert ergebnis["calls"] == ["startPlay"], ergebnis
        assert ergebnis["defaultPrevented"] is True, ergebnis


class TestRunde5OnlineRecovery:
    """R-01: Online-Recovery greift auch nach Fallback auf den Offline-Stil."""

    def test_online_nach_offline_fallback_laedt_dark(self, page):
        ergebnis = page.evaluate(
            """() => {
                state.offlineStyle = true;
                state.style = 'offline';
                window.__applyCalls = [];
                window.__toastCalls = [];
                window.applyStyle = (key) => {
                    window.__applyCalls.push(key);
                    return Promise.resolve();
                };
                window.toast = (msg, kind, ms) => {
                    window.__toastCalls.push({msg, kind, ms});
                };
                window.dispatchEvent(new Event('online'));
                return {
                    applyCalls: window.__applyCalls.slice(),
                    toastCount: window.__toastCalls.length
                };
            }"""
        )
        assert ergebnis["applyCalls"] == ["dark"], ergebnis
        assert ergebnis["toastCount"] == 1, ergebnis

    def test_online_mit_offline_style_behaelt_gewaehlten_style(self, page):
        ergebnis = page.evaluate(
            """() => {
                state.offlineStyle = true;
                state.style = 'satellite';
                window.__applyCalls = [];
                window.applyStyle = (key) => {
                    window.__applyCalls.push(key);
                    return Promise.resolve();
                };
                window.toast = () => {};
                window.dispatchEvent(new Event('online'));
                return window.__applyCalls.slice();
            }"""
        )
        assert ergebnis == ["satellite"], ergebnis

    def test_online_ohne_offline_style_keine_aktion(self, page):
        ergebnis = page.evaluate(
            """() => {
                state.offlineStyle = false;
                state.style = 'dark';
                window.__applyCalls = [];
                window.applyStyle = (key) => {
                    window.__applyCalls.push(key);
                    return Promise.resolve();
                };
                window.toast = () => {};
                window.dispatchEvent(new Event('online'));
                return window.__applyCalls.slice();
            }"""
        )
        assert ergebnis == [], ergebnis
