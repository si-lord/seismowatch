"""Behavioral TDD tests for seismowatch index.html - prueft den echten App-Code."""

import re
from pathlib import Path

INDEX = Path(__file__).resolve().parent.parent / "index.html"


class TestEscapeHtmlBehavior:
    """Test escapeHtml() actual behavior via the real app."""

    def test_escape_html_img_onerror_escaped(self, page):
        """escapeHtml escapes <img src=x onerror=alert(1)> - no raw img in result."""
        result = page.evaluate("escapeHtml('<img src=x onerror=alert(1)>')")
        assert "<img" not in result.lower(), f"Found raw <img> after escaping: {result!r}"
        assert "&lt;img" in result, f"Expected escaped '<' as &lt;: {result!r}"
        assert "onerror=alert(1)" in result

    def test_escape_html_numbers_preserved(self, page):
        """escapeHtml preserves numbers without entity-encoding."""
        result = page.evaluate("escapeHtml('2.5')")
        assert "2.5" in result, f"Expected '2.5' in result, got {result!r}"
        assert "&amp;2.5" not in result and "&lt;2.5" not in result, f"Number was entity-encoded: {result!r}"

    def test_escape_html_ampersand_escaped(self, page):
        """escapeHtml escapes & as &amp;."""
        result = page.evaluate("escapeHtml('A & B')")
        assert result == "A &amp; B", f"Expected 'A &amp; B', got {result!r}"

    def test_escape_html_double_quote_escaped(self, page):
        """escapeHtml escapes double quotes as &quot;."""
        result = page.evaluate("escapeHtml('a\"b')")
        assert "&quot;" in result, f"Expected &quot; in result, got {result!r}"
        assert '"' not in result, f"Raw double quote remained in result: {result!r}"

    def test_escape_html_all_five_special_chars(self, page):
        """escapeHtml escaped alle fuenf Sonderzeichen einzeln in ihre Entities."""
        zuordnung = [
            ("&", "&amp;"),
            ("<", "&lt;"),
            (">", "&gt;"),
            ('"', "&quot;"),
            ("'", "&#39;"),
        ]
        for zeichen, entity in zuordnung:
            ergebnis = page.evaluate("(z) => escapeHtml(z)", zeichen)
            assert entity in ergebnis, (
                f"Zeichen {zeichen!r} wurde nicht als {entity} escaped: {ergebnis!r}"
            )
        gesamt = page.evaluate("(wert) => escapeHtml(wert)", '&<>"\'')
        assert gesamt == "&amp;&lt;&gt;&quot;&#39;", (
            f"Erwartete alle fuenf Entities in Reihenfolge, got: {gesamt!r}"
        )

    def test_escape_html_no_attribute_breakout_in_div(self, page):
        """escapeHtml in einem Attributwert erzeugt kein onerror-Attribut im div."""
        payload = 'x" onerror="alert(1)'
        ergebnis = page.evaluate(
            """(payload) => {
                const wrapper = document.createElement('div');
                wrapper.innerHTML = '<div data-wert="' + escapeHtml(payload) + '"></div>';
                const kind = wrapper.firstElementChild;
                return {
                    html: wrapper.innerHTML,
                    onerrorAttr: kind ? kind.hasAttribute('onerror') : null,
                    onerrorElemente: wrapper.querySelectorAll('[onerror]').length,
                    wert: kind ? kind.getAttribute('data-wert') : null
                };
            }""",
            payload,
        )
        assert ergebnis["onerrorAttr"] is False, (
            f"onerror-Attribut wurde erzeugt: {ergebnis['html']!r}"
        )
        assert ergebnis["onerrorElemente"] == 0, (
            f"onerror-Element gefunden: {ergebnis['html']!r}"
        )
        assert ergebnis["wert"] == payload, (
            f"Attributwert veraendert: {ergebnis['wert']!r}"
        )


class TestSanitizeHtmlBehavior:
    """Test sanitizeHtml() actual behavior via the real app."""

    def test_sanitize_html_removes_img_onerror_not_first_child(self, page):
        """sanitizeHtml entfernt <img> auch hinter einem erlaubten ersten Kind (R2)."""
        result = page.evaluate(
            "sanitizeHtml('<b>ok</b><img src=x onerror=alert(1)>')"
        )
        assert "<img" not in result.lower(), f"IMG should be removed, got: {result!r}"
        assert result == "<b>ok</b>", f"Expected '<b>ok</b>', got: {result!r}"

    def test_sanitize_html_nested_script_no_error(self, page):
        """sanitizeHtml mit verschachteltem <script> entfernt Tag samt Inhalt."""
        result = page.evaluate(
            "sanitizeHtml('<b>bold <script>alert(1)</script>rest</b>')"
        )
        assert result == "<b>bold rest</b>", f"Expected '<b>bold rest</b>', got: {result!r}"

    def test_sanitize_html_hallo_img_removed(self, page):
        """sanitizeHtml('Hallo <img...> Welt') entfernt das img."""
        result = page.evaluate(
            "sanitizeHtml('Hallo <img src=x onerror=alert(1)> Welt')"
        )
        assert result == "Hallo  Welt", f"Expected 'Hallo  Welt', got: {result!r}"

    def test_sanitize_html_keeps_allowed_markup(self, page):
        """sanitizeHtml behaelt erlaubte Tags und Text."""
        result = page.evaluate(
            "sanitizeHtml('<b>fett</b> und <span class=\"x\">hi</span>')"
        )
        assert "<b>fett</b>" in result, f"Expected <b>fett</b> to remain, got: {result!r}"
        assert '<span class="x">hi</span>' in result, f"Expected span to remain, got: {result!r}"

    def test_sanitize_html_keeps_b_exact(self, page):
        """sanitizeHtml('<b>fett</b>') bleibt unveraendert."""
        result = page.evaluate("sanitizeHtml('<b>fett</b>')")
        assert result == "<b>fett</b>", f"Expected '<b>fett</b>', got: {result!r}"

    def test_sanitize_html_strips_disallowed_attributes(self, page):
        """sanitizeHtml entfernt nicht erlaubte Attribute wie onclick."""
        result = page.evaluate("sanitizeHtml('<b onclick=\"x\">hi</b>')")
        assert result == "<b>hi</b>", f"Expected '<b>hi</b>', got: {result!r}"

    def test_sanitize_html_removes_script_completely(self, page):
        """sanitizeHtml('<script>...') liefert leeren String."""
        result = page.evaluate("sanitizeHtml('<script>alert(1)</script>')")
        assert result == "", f"Expected empty string, got: {result!r}"

    def test_sanitize_html_empty_and_span_class(self, page):
        """sanitizeHtml('') ist leer, <span class='a'> bleibt erhalten."""
        ergebnisse = page.evaluate(
            "() => [sanitizeHtml(''), sanitizeHtml('<span class=\"a\">t</span>')]"
        )
        assert ergebnisse[0] == "", f"Expected '', got {ergebnisse[0]!r}"
        assert ergebnisse[1] == '<span class="a">t</span>', f"Expected span, got {ergebnisse[1]!r}"


class TestSafeUrlBehavior:
    """Test safeUrl() actual behavior via the real app."""

    def test_safe_url_blocks_javascript(self, page):
        """safeUrl('javascript:alert(1)') -> '#'."""
        result = page.evaluate("safeUrl('javascript:alert(1)')")
        assert result == "#", f"safeUrl('javascript:alert(1)') expected '#', got {result!r}"

    def test_safe_url_preserves_http(self, page):
        """safeUrl('https://example.org/x') -> unchanged."""
        result = page.evaluate("safeUrl('https://example.org/x')")
        assert result == "https://example.org/x", f"Expected 'https://example.org/x', got {result!r}"

    def test_safe_url_blocks_data(self, page):
        """safeUrl('data:text/html,...') -> '#'."""
        result = page.evaluate("safeUrl('data:text/html,%3Cscript%3E')")
        assert result == "#", f"safeUrl('data:text/html,<script>') expected '#', got {result!r}"


class TestMagClassBehavior:
    """Test magClass() actual behavior via the real app."""

    def test_mag_class_0_false_same_as_6_false(self, page):
        """magClass(0, false) und magClass(6, false) -> neutrale Klasse 3."""
        r1 = page.evaluate("magClass(0, false)")
        r2 = page.evaluate("magClass(6, false)")
        assert r1 == 3, f"Expected magClass(0,false)=3, got {r1!r}"
        assert r2 == 3, f"Expected magClass(6,false)=3, got {r2!r}"

    def test_mag_class_6_true_is_5(self, page):
        """magClass(6, true) -> Klasse 5 (M6)."""
        r3 = page.evaluate("magClass(6, true)")
        assert r3 == 5, f"Expected magClass(6,true)=5, got {r3!r}"


class TestEnergyTNTBehavior:
    """Test energyTNT() actual behavior via the real app."""

    def test_energy_tnt_unknown_is_zero(self, page):
        """energyTNT(0, false) und energyTNT(6, false) sind 0."""
        werte = page.evaluate("() => [energyTNT(0, false), energyTNT(6, false)]")
        assert werte == [0, 0], f"Expected [0, 0], got {werte!r}"

    def test_energy_tnt_known_m6_positive(self, page):
        """energyTNT(6, true) ist > 0."""
        result = page.evaluate("energyTNT(6, true)")
        m = re.search(r'(\d+\.?\d*)', str(result))
        assert m, f"Keine Zahl in energyTNT(6,true): {result!r}"
        assert float(m.group(1)) > 0, f"Expected >0, got {result!r}"


class TestRelTimeBehavior:
    """Test relTime() actual behavior via the real app, auch A3/Fallback."""

    def test_rel_time_intl_unavailable_fallback(self, page_ohne_rtf):
        """relTime() nutzt die Fallback-Texte, wenn Intl.RelativeTimeFormat fehlt."""
        werte = page_ohne_rtf.evaluate(
            """() => [300000, 5*3600e3, 5*86400e3, 60*86400e3].map(ms => {
                try { return relTime(Date.now() - ms); }
                catch(e) { return 'FEHLER: ' + e; }
            })"""
        )
        assert len(werte) == 4
        for wert, einheit in zip(werte, ["Min.", "Std.", "T.", "Mon."]):
            assert wert.startswith("vor "), f"Kein Fallback-Text: {wert!r}"
            assert einheit in wert, f"Erwartete Einheit {einheit!r} in {wert!r}"

    def test_rel_time_invalid_inputs_do_not_throw(self, page):
        """relTime() wirft bei undefined/null/NaN/Infinity/Text nicht."""
        werte = page.evaluate(
            """() => [undefined, null, NaN, Infinity, -Infinity, 'abc', {}].map(v => {
                try { const r = relTime(v); return {ok: typeof r === 'string', wert: String(r)}; }
                catch(e) { return {ok: false, wert: String(e)}; }
            })"""
        )
        for i, eintrag in enumerate(werte):
            assert eintrag["ok"], f"Eingabe #{i} warf Fehler: {eintrag['wert']}"


class TestAriaLive:
    """Test ARIA-Attribute an Toast-Container und Buttons aus index.html."""

    def test_toast_container_role_status(self, page):
        """#toasts hat role='status'."""
        toasts = page.query_selector("#toasts")
        assert toasts is not None, "#toasts container not found"
        assert toasts.get_attribute("role") == "status"

    def test_toast_container_aria_live_polite(self, page):
        """#toasts hat aria-live='polite'."""
        toasts = page.query_selector("#toasts")
        assert toasts is not None, "#toasts container not found"
        aria_live = toasts.get_attribute("aria-live")
        assert aria_live == "polite", f"Expected aria-live='polite', got {aria_live!r}"

    def test_btn2d_aria_pressed(self, page):
        """#btn2d hat initial aria-pressed und setProjection aktualisiert es."""
        btn = page.query_selector("#btn2d")
        assert btn is not None, "#btn2d not found"
        wert = btn.get_attribute("aria-pressed")
        assert wert in ("true", "false"), f"Expected aria-pressed true/false, got {wert!r}"
        quelltext = INDEX.read_text(encoding="utf-8")
        assert "$('#btn2d').setAttribute('aria-pressed'" in quelltext


class TestToastBehavior:
    """Test toast() actual behavior via the real app."""

    def test_toast_uses_sanitize_html(self, page):
        """toast() entfernt img/script aus der Nachricht, behaelt erlaubtes <b>."""
        ergebnis = page.evaluate(
            """() => {
                toast('<b>ok</b><img src=x onerror=alert(1)><script>alert(2)</script>', '', 100000);
                const el = document.querySelector('#toasts .toast');
                return {
                    html: el ? el.innerHTML : '',
                    text: el ? el.textContent : '',
                    gefaehrlich: el ? el.querySelectorAll('img,script').length : -1
                };
            }"""
        )
        assert ergebnis["gefaehrlich"] == 0, f"Gefaehrliche Elemente im Toast: {ergebnis}"
        assert "<img" not in ergebnis["html"].lower(), f"IMG im Toast: {ergebnis['html']!r}"
        assert "<script" not in ergebnis["html"].lower(), f"SCRIPT im Toast: {ergebnis['html']!r}"
        assert "<b>ok</b>" in ergebnis["html"], f"Erlaubtes <b> fehlt: {ergebnis['html']!r}"
        assert "ok" in ergebnis["text"]


class TestXssProtection:
    """Test XSS-Schutz via echte Render-Funktionen."""

    def test_malicious_place_escaped(self, page):
        """renderList escaped einen schaedlichen place im Tabellen-HTML."""
        payload = "<img src=x onerror=alert(1)>"
        ergebnis = page.evaluate(
            """(payload) => {
                state.filters = {minMag:0,hours:24,dMin:0,dMax:9999,search:'',sort:'time-desc'};
                state.swarms = [];
                state.selectedQuakeId = null;
                state.filtered = [{
                    id:'q1', time:Date.now()-60000, lat:10, lon:20, place:payload,
                    mag:5.2, magKnown:true, depth:10, depthKnown:true,
                    tsu:0, net:'us', url:'https://example.org', alert:'', swarm:-1
                }];
                renderList();
                const tbody = document.querySelector('#quakeTableBody');
                return {
                    html: tbody.innerHTML,
                    text: tbody.textContent,
                    imgCount: tbody.querySelectorAll('img').length
                };
            }""",
            payload,
        )
        assert ergebnis["imgCount"] == 0, f"<img>-Element wurde erzeugt: {ergebnis['html']!r}"
        assert "<img" not in ergebnis["html"].lower(), f"Rohes <img> im HTML: {ergebnis['html']!r}"
        assert payload in ergebnis["text"], f"Payload nicht als Text sichtbar: {ergebnis['text']!r}"


class TestQuakePopupHTMLBehavior:
    """Test quakePopupHTML() actual behavior via the real app."""

    def test_quake_popup_no_crash_unknown_magnitude(self, page):
        """quakePopupHTML ohne Magnitude wirft nicht und zeigt 'unbekannt'."""
        result = page.evaluate(
            """() => quakePopupHTML({
                id:'x', time:Date.now(), lat:12.5, lon:44.2, place:'p',
                depth:10, depthKnown:true, tsu:0, net:'n',
                url:'https://example.org', alert:'', swarm:-1
            })"""
        )
        assert isinstance(result, str), f"Kein HTML-String: {result!r}"
        assert "unbekannt" in result, f"Expected 'unbekannt' in popup, got: {result!r}"

    def test_quake_popup_string_coordinates_no_typeerror(self, page):
        """quakePopupHTML vertraegt String-Koordinaten ohne TypeError."""
        result = page.evaluate(
            """() => quakePopupHTML({
                id:'x', time:Date.now(), lat:'12.5', lon:'44.2', place:'p',
                mag:5, magKnown:true, depth:10, depthKnown:true,
                tsu:0, net:'n', url:'https://example.org', alert:'', swarm:-1
            })"""
        )
        assert "12.500" in result, f"Erwartete Breite 12.500, got: {result[:300]!r}"
        assert "44.200" in result, f"Erwartete Laenge 44.200, got: {result[:300]!r}"

    def test_quake_popup_blocks_javascript_url(self, page):
        """quakePopupHTML nutzt safeUrl und blockiert javascript:-URLs."""
        result = page.evaluate(
            """() => quakePopupHTML({
                id:'x', time:Date.now(), lat:12.5, lon:44.2, place:'p',
                mag:5, magKnown:true, depth:10, depthKnown:true, tsu:0, net:'n',
                url:'javascript:alert(1)', alert:'', swarm:-1
            })"""
        )
        assert "javascript:" not in result.lower(), f"javascript:-URL im Popup: {result!r}"
        assert 'href="#"' in result, f"Erwartete sichere href='#': {result!r}"

    def test_quake_popup_escapes_external_fields(self, page):
        """quakePopupHTML escaped place, net, id und alert."""
        payload = "<img src=x onerror=alert(1)>"
        result = page.evaluate(
            """(payload) => quakePopupHTML({
                id:payload, time:Date.now(), lat:12.5, lon:44.2, place:payload,
                mag:5, magKnown:true, depth:10, depthKnown:true, tsu:0,
                net:payload, url:'https://example.org', alert:'"><img src=x>', swarm:-1
            })""",
            payload,
        )
        assert "<img" not in result.lower(), f"Rohes <img> im Popup: {result!r}"
        assert "&lt;img" in result.lower(), f"Escapeter Payload fehlt: {result!r}"


class TestMapFeedFeatureBehavior:
    """Test mapFeedFeature() Normalisierung und Known-Flags."""

    def test_mag_known_undefined_and_nonnumeric(self, page):
        """magKnown ist false fuer fehlend/null/NaN-Text, true fuer echte Zahl."""
        ergebnis = page.evaluate(
            """() => {
                const basis = (props) => mapFeedFeature({
                    id:'x', properties: Object.assign({time:1, place:'p'}, props),
                    geometry:{type:'Point', coordinates:[10,20]}
                });
                return {
                    fehlt: basis({}).magKnown,
                    undef: basis({mag:undefined}).magKnown,
                    null_: basis({mag:null}).magKnown,
                    text: basis({mag:'abc'}).magKnown,
                    zahl: basis({mag:4.5}).magKnown
                };
            }"""
        )
        assert ergebnis["fehlt"] is False, f"fehlende mag muss unbekannt sein: {ergebnis}"
        assert ergebnis["undef"] is False, f"undefined mag muss unbekannt sein: {ergebnis}"
        assert ergebnis["null_"] is False, f"null mag muss unbekannt sein: {ergebnis}"
        assert ergebnis["text"] is False, f"Text-Mag muss unbekannt sein: {ergebnis}"
        assert ergebnis["zahl"] is True, f"Zahl-Mag muss bekannt sein: {ergebnis}"

    def test_depth_known_in_code(self, page):
        """depthKnown ist false fuer fehlend/null/NaN-Text, true fuer echte Zahl."""
        ergebnis = page.evaluate(
            """() => {
                const basis = (coords) => mapFeedFeature({
                    id:'x', properties:{time:1, place:'p', mag:3},
                    geometry:{type:'Point', coordinates:coords}
                });
                return {
                    fehlt: basis([10,20]).depthKnown,
                    null_: basis([10,20,null]).depthKnown,
                    text: basis([10,20,'abc']).depthKnown,
                    zahl: basis([10,20,12.3]).depthKnown
                };
            }"""
        )
        assert ergebnis["fehlt"] is False, f"fehlende Tiefe muss unbekannt sein: {ergebnis}"
        assert ergebnis["null_"] is False, f"null-Tiefe muss unbekannt sein: {ergebnis}"
        assert ergebnis["text"] is False, f"Text-Tiefe muss unbekannt sein: {ergebnis}"
        assert ergebnis["zahl"] is True, f"Zahl-Tiefe muss bekannt sein: {ergebnis}"


class TestSwarmPlaceEscaped:
    """Test that swarm place is escaped (R6)."""

    def test_swarm_place_escaped(self, page):
        """renderSwarms escaped einen schaedlichen place im Schwarm-Listeneintrag."""
        payload = "<img src=x onerror=alert(1)>"
        ergebnis = page.evaluate(
            """(payload) => {
                state.quakes = [];
                state.swarmsSkippedDiam = 0;
                state.swarms = [{
                    id:'sw1', lat:10, lon:20, rKm:10, count:3,
                    maxMag:3.1, minMag:2.0,
                    t0:Date.now()-3600000, t1:Date.now(),
                    place:payload, energy:10, type:'schwarm', memberIds:[]
                }];
                renderSwarms();
                const box = document.querySelector('#swarmList');
                return {
                    html: box.innerHTML,
                    text: box.textContent,
                    imgCount: box.querySelectorAll('img').length
                };
            }""",
            payload,
        )
        assert ergebnis["imgCount"] == 0, f"<img>-Element im Schwarm: {ergebnis['html']!r}"
        assert "<img" not in ergebnis["html"].lower(), f"Rohes <img> im Schwarm-HTML: {ergebnis['html']!r}"
        assert payload in ergebnis["text"], f"Payload nicht als Text sichtbar: {ergebnis['text']!r}"
