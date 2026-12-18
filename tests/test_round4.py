"""Runde 4: Verhaltenstests fuer die fuenf Fixes (K1, D1, S1, S2, Z1).

Alle Tests laufen gegen die echten Funktionen/Listener aus index.html
(siehe conftest.py) und pruefen Verhalten, nicht Quelltext.
"""


class TestK1AlphanumerischeIds:
    """K1: Tabellen-Klick und Fokus-Button duerfen IDs nicht mit Number() zerstoeren."""

    def test_tabellenklick_alphanumerische_id_oeffnet_popup(self, page):
        ergebnis = page.evaluate(
            """() => {
                const q = {
                    id:'aka2026yylykr', time:Date.now(), lat:10, lon:20, place:'Testort',
                    mag:4.2, magKnown:true, depth:10, depthKnown:true, tsu:0,
                    net:'us', url:'https://example.org/x', alert:'', swarm:-1
                };
                state.quakeIndex = new Map([[q.id, q]]);
                state.selectedQuakeId = null;
                window.__popupCalls = [];
                window.openQuakePopup = (quake, fly) => {
                    window.__popupCalls.push({id:quake.id, fly:fly});
                    state.selectedQuakeId = quake.id;
                };
                const tbody = document.querySelector('#quakeTableBody');
                tbody.innerHTML = `<tr data-id="${q.id}"><td>${q.place}</td></tr>`;
                tbody.querySelector('tr').click();
                return {selected: state.selectedQuakeId, calls: window.__popupCalls};
            }"""
        )
        assert ergebnis["selected"] == "aka2026yylykr", ergebnis
        assert len(ergebnis["calls"]) == 1, ergebnis
        assert ergebnis["calls"][0] == {"id": "aka2026yylykr", "fly": True}, ergebnis

    def test_tabellenklick_numerische_id_string_key(self, page):
        ergebnis = page.evaluate(
            """() => {
                const q = {
                    id:'12345', time:Date.now(), lat:1, lon:2, place:'Numerisch',
                    mag:3.1, magKnown:true, depth:5, depthKnown:true, tsu:0,
                    net:'us', url:'https://example.org/x', alert:'', swarm:-1
                };
                state.quakeIndex = new Map([['12345', q]]);
                state.selectedQuakeId = null;
                window.__popupCalls = [];
                window.openQuakePopup = (quake, fly) => {
                    window.__popupCalls.push({id:quake.id, fly:fly});
                    state.selectedQuakeId = quake.id;
                };
                const tbody = document.querySelector('#quakeTableBody');
                tbody.innerHTML = '<tr data-id="12345"><td>Numerisch</td></tr>';
                tbody.querySelector('tr').click();
                return {selected: state.selectedQuakeId, calls: window.__popupCalls};
            }"""
        )
        assert ergebnis["selected"] == "12345", ergebnis
        assert len(ergebnis["calls"]) == 1, ergebnis

    def test_tabellenklick_numerische_id_numerischer_key_fallback(self, page):
        ergebnis = page.evaluate(
            """() => {
                const q = {
                    id:12345, time:Date.now(), lat:1, lon:2, place:'Numerisch',
                    mag:3.1, magKnown:true, depth:5, depthKnown:true, tsu:0,
                    net:'us', url:'https://example.org/x', alert:'', swarm:-1
                };
                state.quakeIndex = new Map([[12345, q]]);
                state.selectedQuakeId = null;
                window.__popupCalls = [];
                window.openQuakePopup = (quake, fly) => {
                    window.__popupCalls.push({id:quake.id, fly:fly});
                    state.selectedQuakeId = quake.id;
                };
                const tbody = document.querySelector('#quakeTableBody');
                tbody.innerHTML = '<tr data-id="12345"><td>Numerisch</td></tr>';
                tbody.querySelector('tr').click();
                return {selected: state.selectedQuakeId, calls: window.__popupCalls};
            }"""
        )
        assert ergebnis["selected"] == 12345, ergebnis
        assert len(ergebnis["calls"]) == 1, ergebnis

    def test_fokus_button_alphanumerische_id_fliegt_hin(self, page):
        ergebnis = page.evaluate(
            """() => {
                const q = {
                    id:'us7000u6xp', time:Date.now(), lat:12.5, lon:34.5, place:'Testort',
                    mag:5.1, magKnown:true, depth:20, depthKnown:true, tsu:0,
                    net:'us', url:'https://example.org/x', alert:'', swarm:-1
                };
                state.quakeIndex = new Map([[q.id, q]]);
                state.projection = 'globe';
                window.__flyCalls = [];
                window.map = {flyTo: (opts) => { window.__flyCalls.push(opts); }};
                const btn = document.createElement('button');
                btn.dataset.focus = q.id;
                document.body.appendChild(btn);
                btn.click();
                return {calls: window.__flyCalls};
            }"""
        )
        assert len(ergebnis["calls"]) == 1, ergebnis
        call = ergebnis["calls"][0]
        assert call["center"] == [34.5, 12.5], call
        assert call["zoom"] == 6.5, call

    def test_fokus_button_numerische_id_fliegt_hin(self, page):
        ergebnis = page.evaluate(
            """() => {
                const q = {
                    id:'12345', time:Date.now(), lat:-20, lon:130, place:'Numerisch',
                    mag:4.0, magKnown:true, depth:10, depthKnown:true, tsu:0,
                    net:'us', url:'https://example.org/x', alert:'', swarm:-1
                };
                state.quakeIndex = new Map([['12345', q]]);
                state.projection = 'mercator';
                window.__flyCalls = [];
                window.map = {flyTo: (opts) => { window.__flyCalls.push(opts); }};
                const btn = document.createElement('button');
                btn.dataset.focus = '12345';
                document.body.appendChild(btn);
                btn.click();
                return {calls: window.__flyCalls};
            }"""
        )
        assert len(ergebnis["calls"]) == 1, ergebnis
        assert ergebnis["calls"][0]["center"] == [130, -20], ergebnis

    def test_fokus_button_numerischer_map_key_fallback(self, page):
        ergebnis = page.evaluate(
            """() => {
                const q = {
                    id:12345, time:Date.now(), lat:-20, lon:130, place:'Numerisch',
                    mag:4.0, magKnown:true, depth:10, depthKnown:true, tsu:0,
                    net:'us', url:'https://example.org/x', alert:'', swarm:-1
                };
                state.quakeIndex = new Map([[12345, q]]);
                state.projection = 'mercator';
                window.__flyCalls = [];
                window.map = {flyTo: (opts) => { window.__flyCalls.push(opts); }};
                const btn = document.createElement('button');
                btn.dataset.focus = '12345';
                document.body.appendChild(btn);
                btn.click();
                return {calls: window.__flyCalls};
            }"""
        )
        assert len(ergebnis["calls"]) == 1, ergebnis

    def test_merge_quakes_legt_string_keys_an(self, page):
        ergebnis = page.evaluate(
            """() => {
                const bauen = (id) => ({
                    id:id, time:Date.now(), lat:10, lon:20, place:'Testort',
                    mag:4.2, magKnown:true, depth:10, depthKnown:true, tsu:0,
                    net:'us', url:'https://example.org/x', alert:'', swarm:-1
                });
                // Alphanumerische USGS-ID
                state.quakeIndex = new Map();
                state.quakes = [];
                mergeQuakes([bauen('hv75084272')]);
                const alphaString = state.quakeIndex.get('hv75084272');
                const alphaNaN = state.quakeIndex.get(Number('hv75084272'));
                const alphaHas = state.quakeIndex.has('hv75084272');
                // Numerische ID als String bleibt String-Key
                state.quakeIndex = new Map();
                state.quakes = [];
                mergeQuakes([bauen('12345')]);
                const numString = state.quakeIndex.get('12345');
                const numAsNumber = state.quakeIndex.get(12345);
                const numHas = state.quakeIndex.has('12345');
                return {
                    alphaId: alphaString ? alphaString.id : null,
                    alphaHas: alphaHas,
                    alphaNaNFound: alphaNaN !== undefined,
                    numId: numString ? numString.id : null,
                    numHas: numHas,
                    numAsNumberFound: numAsNumber !== undefined
                };
            }"""
        )
        # String-Key fuer alphanumerische ID, NaN-Key findet nichts
        assert ergebnis["alphaId"] == "hv75084272", ergebnis
        assert ergebnis["alphaHas"] is True, ergebnis
        assert ergebnis["alphaNaNFound"] is False, ergebnis
        # Numerische ID als String bleibt String-Key (kein Number()-Key)
        assert ergebnis["numId"] == "12345", ergebnis
        assert ergebnis["numHas"] is True, ergebnis
        assert ergebnis["numAsNumberFound"] is False, ergebnis


class TestD1OfflineSnapshotFlags:
    """D1: embeddedQuakes() befuellt magKnown/depthKnown aus dem Snapshot."""

    def test_embedded_quakes_numerisch_setzt_flags(self, page):
        ergebnis = page.evaluate(
            """() => {
                EMBED.quakes = [
                    ['hv1', 1000, 19.4, -155.3, 'Hawaii', 5.4, 34.1, 0, 'hv', 'https://e', '']
                ];
                return embeddedQuakes();
            }"""
        )
        assert len(ergebnis) == 1, ergebnis
        q = ergebnis[0]
        assert q["mag"] == 5.4, q
        assert q["depth"] == 34.1, q
        assert q.get("magKnown") is True, q
        assert q.get("depthKnown") is True, q
        assert q["swarm"] == -1, q

    def test_embedded_quakes_null_und_leer_setzen_flags_false(self, page):
        ergebnis = page.evaluate(
            """() => {
                EMBED.quakes = [
                    ['a', 1000, 1, 2, 'A', null, 10, 0, 'x', 'https://e', ''],
                    ['b', 1000, 1, 2, 'B', '', 10, 0, 'x', 'https://e', ''],
                    ['c', 1000, 1, 2, 'C', 4.2, null, 0, 'x', 'https://e', ''],
                    ['d', 1000, 1, 2, 'D', 4.2, '', 0, 'x', 'https://e', ''],
                    ['e', 1000, 1, 2, 'E', 'keine-zahl', 'abc', 0, 'x', 'https://e', '']
                ];
                return embeddedQuakes();
            }"""
        )
        by_id = {q["id"]: q for q in ergebnis}
        assert by_id["a"].get("magKnown") is False and by_id["a"]["mag"] == 0, by_id["a"]
        assert by_id["b"].get("magKnown") is False and by_id["b"]["mag"] == 0, by_id["b"]
        assert by_id["c"].get("depthKnown") is False and by_id["c"]["depth"] == 0, by_id["c"]
        assert by_id["d"].get("depthKnown") is False and by_id["d"]["depth"] == 0, by_id["d"]
        assert by_id["e"].get("magKnown") is False and by_id["e"].get("depthKnown") is False, by_id["e"]
        assert by_id["a"].get("depthKnown") is True, by_id["a"]

    def test_offline_snapshot_kpi_zeigt_m_5_4_statt_unbekannt(self, page):
        ergebnis = page.evaluate(
            """() => {
                const now = Date.now();
                state.quakeIndex = new Map();
                state.quakes = [];
                state.filtered = [];
                state.swarms = [];
                state.offline = false;
                state.snapshotRef = null;
                state.filters = {minMag:0, hours:24, dMin:0, dMax:9999, search:'', sort:'time-desc'};
                state.timeline = {active:false, playing:false, cursor:now, speedH:12};
                state.volcanoFilter = {search:'', status:'all'};
                EMBED.quakes = [
                    ['hv1', now - 3600e3, 19.4, -155.3, 'Hawaii', 5.4, 34.1, 0, 'hv', 'https://e', '']
                ];
                loadEmbedded();
                applyFilters();
                const pillars = buildPillarFeatures(state.filtered);
                return {
                    kpiMax: document.querySelector('#kpiMax').textContent,
                    kpiDeep: document.querySelector('#kpiDeep').textContent,
                    kpi24: document.querySelector('#kpi24h').textContent,
                    kpiEnergy: document.querySelector('#kpiEnergy').textContent,
                    chip24: document.querySelector('#chip24h').textContent,
                    chipMax: document.querySelector('#chipMax').textContent,
                    tableText: document.querySelector('#quakeTableBody').textContent,
                    filterText: document.querySelector('#listEmpty').textContent,
                    pillars: pillars,
                    magKnown: state.quakes[0].magKnown,
                    depthKnown: state.quakes[0].depthKnown,
                    filteredIds: state.filtered.map(q => q.id)
                };
            }"""
        )
        assert ergebnis["magKnown"] is True, ergebnis
        assert ergebnis["depthKnown"] is True, ergebnis
        assert ergebnis["filteredIds"] == ["hv1"], ergebnis
        assert ergebnis["kpiMax"] == "M 5,4", ergebnis
        assert ergebnis["kpiMax"] != "unbekannt", ergebnis
        assert ergebnis["kpiDeep"] == "34,1 km", ergebnis
        assert ergebnis["kpi24"] == "1", ergebnis
        assert ergebnis["chip24"] == "1", ergebnis
        assert ergebnis["chipMax"] == "M 5,4", ergebnis
        assert ergebnis["kpiEnergy"] != "0,0 t", ergebnis
        assert "5,4" in ergebnis["tableText"], ergebnis
        assert "34,1 km" in ergebnis["tableText"], ergebnis
        assert "unbekannt" not in ergebnis["tableText"].lower(), ergebnis
        assert ergebnis["pillars"]["total"] == 1, ergebnis
        assert ergebnis["pillars"]["shown"] == 1, ergebnis


class TestS1SafeUrl:
    """S1: safeUrl() normalisiert und das Popup escaped das href-Attribut."""

    def test_safe_url_gueltige_https_bleibt_erhalten(self, page):
        ergebnis = page.evaluate(
            """() => ({
                normal: safeUrl('https://example.org/x'),
                http: safeUrl('http://example.org/y'),
                js: safeUrl('javascript:alert(1)'),
                data: safeUrl('data:text/html,x'),
                leer: safeUrl('')
            })"""
        )
        assert ergebnis["normal"] == "https://example.org/x", ergebnis
        assert ergebnis["http"] == "http://example.org/y", ergebnis
        assert ergebnis["js"] == "#", ergebnis
        assert ergebnis["data"] == "#", ergebnis
        assert ergebnis["leer"] == "", ergebnis

    def test_safe_url_enthaelt_keine_rohen_anfuehrungszeichen(self, page):
        ergebnis = page.evaluate(
            """() => {
                const payload = 'https://x.com/"><img src=x onerror=alert(1)>';
                const safe = safeUrl(payload);
                return {safe: safe, hatQuote: safe.includes('"')};
            }"""
        )
        assert ergebnis["hatQuote"] is False, ergebnis
        assert '"' not in ergebnis["safe"], ergebnis

    def test_popup_href_keine_attribut_injektion_im_dom(self, page):
        ergebnis = page.evaluate(
            """() => {
                const payload = 'https://x.com/"><img src=x onerror=alert(1)>';
                const q = {
                    id:'xss1', time:Date.now(), lat:10, lon:20, place:'Ort',
                    mag:4.2, magKnown:true, depth:10, depthKnown:true, tsu:0,
                    net:'us', url:payload, alert:'', swarm:-1
                };
                const html = quakePopupHTML(q);
                const div = document.createElement('div');
                div.innerHTML = html;
                const link = div.querySelector('a.btn.primary');
                return {
                    imgs: div.querySelectorAll('img').length,
                    onerror: div.querySelectorAll('[onerror]').length,
                    scripts: div.querySelectorAll('script').length,
                    hrefAttr: link ? link.getAttribute('href') : null
                };
            }"""
        )
        assert ergebnis["imgs"] == 0, ergebnis
        assert ergebnis["onerror"] == 0, ergebnis
        assert ergebnis["scripts"] == 0, ergebnis
        assert ergebnis["hrefAttr"] is not None, ergebnis
        assert '"' not in ergebnis["hrefAttr"], ergebnis

    def test_popup_href_keine_event_attribut_injektion_im_dom(self, page):
        ergebnis = page.evaluate(
            """() => {
                const payload = 'https://example.org/" onmouseover="alert(1)';
                const q = {
                    id:'xss2', time:Date.now(), lat:10, lon:20, place:'Ort',
                    mag:4.2, magKnown:true, depth:10, depthKnown:true, tsu:0,
                    net:'us', url:payload, alert:'', swarm:-1
                };
                const div = document.createElement('div');
                div.innerHTML = quakePopupHTML(q);
                return {
                    imgs: div.querySelectorAll('img').length,
                    onmouseover: div.querySelectorAll('[onmouseover]').length
                };
            }"""
        )
        assert ergebnis["imgs"] == 0, ergebnis
        assert ergebnis["onmouseover"] == 0, ergebnis


class TestS2VulkanPlattenEscaping:
    """S2: Vulkan- und Plattenfelder werden im DOM escaped dargestellt."""

    @staticmethod
    def _vulkan(name, **extra):
        v = {
            "num": 1, "name": name, "country": "Oesterreich", "cc": "AT",
            "type": "Stratovulkan", "status": "aktiv", "ys": 10, "lastY": 2020,
            "lat": 48.1, "lon": 16.2, "elev": 500, "setting": "Subduktion",
            "cont": "Europa", "st": "H"
        }
        v.update(extra)
        return v

    def test_vulkanliste_escapet_namen_und_zeigt_kein_img(self, page):
        payload = "<img src=x onerror=alert(1)>"
        page.evaluate(
            """(v) => {
                state.volcanoFilter = {search:'', status:'all'};
                state.volcanoes = [v];
                renderVolcanoList();
            }""",
            self._vulkan(payload, country="<b>Land</b>", type="<i>Typ</i>"),
        )
        ergebnis = page.evaluate(
            """() => {
                const box = document.querySelector('#volcanoList');
                const titel = box.querySelector('.lc-t');
                return {
                    imgs: box.querySelectorAll('img').length,
                    b: box.querySelectorAll('b').length,
                    i: box.querySelectorAll('i').length,
                    text: box.textContent,
                    titelText: titel ? titel.textContent : null
                };
            }"""
        )
        assert ergebnis["imgs"] == 0, ergebnis
        assert ergebnis["b"] == 0, ergebnis
        assert ergebnis["i"] == 0, ergebnis
        assert payload in ergebnis["text"], ergebnis
        assert "<b>Land</b>" in ergebnis["text"], ergebnis
        assert "<i>Typ</i>" in ergebnis["text"], ergebnis
        assert payload in ergebnis["titelText"], ergebnis

    def test_vulkanliste_flaggen_emoji_bleibt_erhalten(self, page):
        page.evaluate(
            """(v) => {
                state.volcanoFilter = {search:'', status:'all'};
                state.volcanoes = [v];
                renderVolcanoList();
            }""",
            self._vulkan("Kick 'em Jenny"),
        )
        ergebnis = page.evaluate(
            """() => {
                const titel = document.querySelector('#volcanoList .lc-t');
                return {
                    text: titel ? titel.textContent : null,
                    flagge: flagEmoji('AT')
                };
            }"""
        )
        assert ergebnis["flagge"] == "\U0001F1E6\U0001F1F9", ergebnis
        assert "\U0001F1E6\U0001F1F9" in ergebnis["text"], ergebnis
        assert "Kick 'em Jenny" in ergebnis["text"], ergebnis
        assert "&#39;" not in ergebnis["text"], ergebnis

    def test_vulkan_popup_escapet_alle_felder(self, page):
        payload = "<img src=x onerror=alert(1)>"
        ergebnis = page.evaluate(
            """(v) => {
                const html = volcanoPopupHTML(v);
                const div = document.createElement('div');
                div.innerHTML = html;
                return {
                    imgs: div.querySelectorAll('img').length,
                    svgs: div.querySelectorAll('svg').length,
                    b: div.querySelectorAll('b').length,
                    i: div.querySelectorAll('i').length,
                    onerror: div.querySelectorAll('[onerror]').length,
                    onload: div.querySelectorAll('[onload]').length,
                    text: div.textContent
                };
            }""",
            self._vulkan(
                payload,
                country="<b>Land</b>",
                type="<i>Typ</i>",
                setting="<svg onload=alert(1)>/Sub",
            ),
        )
        assert ergebnis["imgs"] == 0, ergebnis
        assert ergebnis["svgs"] == 0, ergebnis
        assert ergebnis["b"] == 0, ergebnis
        assert ergebnis["i"] == 0, ergebnis
        assert ergebnis["onerror"] == 0, ergebnis
        assert ergebnis["onload"] == 0, ergebnis
        assert payload in ergebnis["text"], ergebnis

    def test_plattenliste_escapet_name_und_code(self, page):
        name_payload = "<img src=x onerror=alert(1)>"
        code_payload = '"><svg onload=alert(1)>'
        ergebnis = page.evaluate(
            """(arg) => {
                EMBED.plates = {features: [{
                    properties: {name: arg.name, code: arg.code},
                    geometry: {type:'Polygon', coordinates: [[[0,0],[1,0],[1,1],[0,0]]]}
                }]};
                renderPlateList();
                const box = document.querySelector('#plateList');
                const card = box.querySelector('.listcard');
                return {
                    imgs: box.querySelectorAll('img').length,
                    svgs: box.querySelectorAll('svg').length,
                    onerror: box.querySelectorAll('[onerror]').length,
                    onload: box.querySelectorAll('[onload]').length,
                    text: box.textContent,
                    titelText: box.querySelector('.lc-t') ? box.querySelector('.lc-t').textContent : null,
                    codeAttr: card ? card.dataset.plate : null
                };
            }""",
            {"name": name_payload, "code": code_payload},
        )
        assert ergebnis["imgs"] == 0, ergebnis
        assert ergebnis["svgs"] == 0, ergebnis
        assert ergebnis["onerror"] == 0, ergebnis
        assert ergebnis["onload"] == 0, ergebnis
        assert name_payload in ergebnis["text"], ergebnis
        assert code_payload in ergebnis["text"], ergebnis
        assert ergebnis["titelText"] == name_payload, ergebnis
        assert ergebnis["codeAttr"] == code_payload, ergebnis


class TestZ1TimelineKpis:
    """Z1: KPIs und Chips folgen bei aktivem Zeitraffer dem Timeline-Cursor."""

    def test_timeline_aktiv_kpi_und_chip_zaehlen_alten_stand(self, page):
        ergebnis = page.evaluate(
            """() => {
                const now = Date.now();
                const cursor = now - 3*86400e3 + 3600e3;
                const oldQ = {
                    id:'alt', time: now - 3*86400e3, lat:10, lon:20, place:'Alt',
                    mag:6.5, magKnown:true, depth:20, depthKnown:true, tsu:0,
                    net:'us', url:'https://e', alert:'', swarm:-1
                };
                const newQ = {
                    id:'neu', time: now - 3600e3, lat:11, lon:21, place:'Neu',
                    mag:7.1, magKnown:true, depth:10, depthKnown:true, tsu:0,
                    net:'us', url:'https://e', alert:'', swarm:-1
                };
                const newQ2 = {
                    id:'neu2', time: now - 7200e3, lat:12, lon:22, place:'Neu2',
                    mag:7.3, magKnown:true, depth:12, depthKnown:true, tsu:0,
                    net:'us', url:'https://e', alert:'', swarm:-1
                };
                state.offline = false;
                state.snapshotRef = null;
                state.refNow = now;
                state.timeline = {active:true, playing:false, cursor:cursor, speedH:12};
                state.filters = {minMag:0, hours:24, dMin:0, dMax:9999, search:'', sort:'time-desc'};
                state.swarms = [];
                state.quakes = [oldQ, newQ, newQ2];
                applyFilters();
                renderKPIs();
                updateChips();
                return {
                    kpi24: document.querySelector('#kpi24h').textContent,
                    chip24: document.querySelector('#chip24h').textContent,
                    kpiMax: document.querySelector('#kpiMax').textContent,
                    chipMax: document.querySelector('#chipMax').textContent,
                    filtered: state.filtered.map(q => q.id)
                };
            }"""
        )
        assert ergebnis["filtered"] == ["alt"], ergebnis
        assert ergebnis["kpi24"] == ergebnis["chip24"], ergebnis
        assert ergebnis["kpi24"] == "1", ergebnis
        assert ergebnis["kpiMax"] == ergebnis["chipMax"], ergebnis
        assert ergebnis["kpiMax"] == "M 6,5", ergebnis

    def test_timeline_aktiv_obere_grenze_schliesst_zukunft_aus(self, page):
        ergebnis = page.evaluate(
            """() => {
                const now = Date.now();
                const cursor = now - 3*86400e3 + 3600e3;
                state.offline = false;
                state.snapshotRef = null;
                state.refNow = now;
                state.timeline = {active:true, playing:false, cursor:cursor, speedH:12};
                state.filters = {minMag:0, hours:24, dMin:0, dMax:9999, search:'', sort:'time-desc'};
                state.swarms = [];
                state.quakes = [
                    {id:'alt', time: now - 3*86400e3, lat:10, lon:20, place:'Alt',
                     mag:5.0, magKnown:true, depth:20, depthKnown:true, tsu:0,
                     net:'us', url:'https://e', alert:'', swarm:-1},
                    {id:'nach', time: cursor + 3600e3, lat:11, lon:21, place:'Nach',
                     mag:7.8, magKnown:true, depth:10, depthKnown:true, tsu:0,
                     net:'us', url:'https://e', alert:'', swarm:-1}
                ];
                renderKPIs();
                updateChips();
                return {
                    kpi24: document.querySelector('#kpi24h').textContent,
                    chip24: document.querySelector('#chip24h').textContent,
                    kpiMax: document.querySelector('#kpiMax').textContent,
                    chipMax: document.querySelector('#chipMax').textContent
                };
            }"""
        )
        assert ergebnis["kpi24"] == "1" == ergebnis["chip24"], ergebnis
        assert ergebnis["kpiMax"] == "M 5,0" == ergebnis["chipMax"], ergebnis

    def test_timeline_inaktiv_verhalten_wie_bisher_ab_ref_now(self, page):
        ergebnis = page.evaluate(
            """() => {
                const now = Date.now();
                state.offline = false;
                state.snapshotRef = null;
                state.refNow = now;
                state.timeline = {active:false, playing:false, cursor:now, speedH:12};
                state.filters = {minMag:0, hours:24, dMin:0, dMax:9999, search:'', sort:'time-desc'};
                state.swarms = [];
                state.quakes = [
                    {id:'alt', time: now - 3*86400e3, lat:10, lon:20, place:'Alt',
                     mag:6.5, magKnown:true, depth:20, depthKnown:true, tsu:0,
                     net:'us', url:'https://e', alert:'', swarm:-1},
                    {id:'neu', time: now - 3600e3, lat:11, lon:21, place:'Neu',
                     mag:7.1, magKnown:true, depth:10, depthKnown:true, tsu:0,
                     net:'us', url:'https://e', alert:'', swarm:-1}
                ];
                renderKPIs();
                updateChips();
                return {
                    kpi24: document.querySelector('#kpi24h').textContent,
                    chip24: document.querySelector('#chip24h').textContent,
                    kpiMax: document.querySelector('#kpiMax').textContent,
                    chipMax: document.querySelector('#chipMax').textContent
                };
            }"""
        )
        assert ergebnis["kpi24"] == "1" == ergebnis["chip24"], ergebnis
        assert ergebnis["kpiMax"] == "M 7,1" == ergebnis["chipMax"], ergebnis
