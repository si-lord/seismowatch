"""Runde 3: prefers-reduced-motion, Kamera-Dauern, Clockbox-ARIA, Swarm-Marker DOM."""

import os
import re

INDEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")

DURATION_WERTE = [600, 900, 1300, 1400, 1500]

MATCH_MEDIA_REDUCED = """() => {
    window.matchMedia = (q) => ({ matches: q.indexOf('reduce') !== -1, media: q });
}"""

MATCH_MEDIA_FALCH = """() => {
    window.matchMedia = (q) => ({ matches: false, media: q });
}"""


def _index_html_text():
    with open(INDEX, "r", encoding="utf-8") as f:
        return f.read()


def _style_blocks():
    return re.findall(r"<style>(.*?)</style>", _index_html_text(), re.DOTALL)


def _app_css():
    blocks = _style_blocks()
    assert len(blocks) >= 2, "App-CSS (zweiter style-Block) fehlt"
    return blocks[1]


def _app_code():
    html = _index_html_text()
    bloecke = re.findall(r"<script>(.*?)</script>", html, re.DOTALL)
    kandidaten = [b for b in bloecke if "escapeHtml" in b or "mapFeedFeature" in b]
    assert kandidaten, "Anwendungscode-Block nicht gefunden"
    return max(kandidaten, key=len)


def _vorbereiten_swarm_marker(page, swarm):
    """Stellt einen Fake-Map/fake-Maplibregl.Marker bereit und ruft updateSwarmMarkers auf."""
    page.evaluate(
        """(swarm) => {
            window.swarmMarkers = [];
            window.map = { isStyleLoaded: () => true, getSource: () => null };
            window.maplibregl = { Marker: function(o){
                this.element = o.element;
                this.setLngLat = function(ll){ this._ll = ll; return this; };
                this.addTo = function(){ return this; };
                this.remove = function(){};
            }};
            state.layers = {swarms: true};
            state.swarms = [swarm];
        }""",
        swarm,
    )
    page.evaluate("() => { updateSwarmMarkers(); }")


class TestReducedMotionHelper:
    """prefersReducedMotion() und motionDuration(ms) aus index.html."""

    def test_prefers_reduced_motion_false(self, page):
        ergebnis = page.evaluate("prefersReducedMotion()")
        assert ergebnis is False, f"Erwartet false, bekam {ergebnis!r}"

    def test_prefers_reduced_motion_false_ohne_matchmedia(self, page):
        page.evaluate("() => { window.matchMedia = undefined; }")
        ergebnis = page.evaluate("prefersReducedMotion()")
        assert ergebnis is False

    def test_prefers_reduced_motion_true_mit_reduce_stub(self, page):
        page.evaluate(MATCH_MEDIA_REDUCED)
        ergebnis = page.evaluate("prefersReducedMotion()")
        assert ergebnis is True, f"Erwartet true, bekam {ergebnis!r}"

    def test_motion_duration_wert_bei_normaler_einstellung(self, page):
        for v in DURATION_WERTE:
            ergebnis = page.evaluate(f"motionDuration({v})")
            assert ergebnis == v, f"motionDuration({v}) erwartet {v}, bekam {ergebnis!r}"

    def test_motion_duration_null_bei_reduced_motion(self, page):
        page.evaluate(MATCH_MEDIA_REDUCED)
        for v in DURATION_WERTE:
            ergebnis = page.evaluate(f"motionDuration({v})")
            assert ergebnis == 0, f"motionDuration({v}) erwartet 0, bekam {ergebnis!r}"


class TestKameraDauern:
    """Alle Kamera-Dauern muessen durch motionDuration laufen."""

    def test_kamera_dauern_alle_ueber_motion_duration(self):
        code = _app_code()
        rohe = re.findall(r"duration:\s*\d+", code)
        assert rohe == [], f"Rohe Kamera-Dauern ohne motionDuration: {rohe}"
        args = [int(x) for x in re.findall(r"motionDuration\(\s*(\d+)\s*\)", code)]
        assert args, "Keine motionDuration-Aufrufe fuer Kamera-Dauern gefunden"
        erlaubt = set(DURATION_WERTE)
        unerwartet = [v for v in args if v not in erlaubt]
        assert unerwartet == [], f"Unerwartete motionDuration-Werte: {unerwartet}"


class TestReducedMotionCss:
    """App-CSS muss bei prefers-reduced-motion: reduce Animationen ausschalten."""

    def test_app_css_enthaelt_media_block(self):
        css = _app_css()
        m = re.search(
            r"@media \(prefers-reduced-motion:\s*reduce\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}",
            css,
        )
        assert m is not None, "App-CSS braucht @media (prefers-reduced-motion: reduce)"
        block = m.group(1)
        for sel in [
            ".livedot::after",
            ".swarm-pulse-marker .ring",
            ".swarm-pulse-marker .ring.r2",
            ".swarmcard .sc-h .pulse::after",
            ".panel.active",
            ".toast",
        ]:
            assert sel in block, f"{sel} fehlt im media block"
        assert "animation:none" in block, "media block muss animation:none setzen"

    def test_maplibre_css_unveraendert(self):
        blocks = _style_blocks()
        assert blocks, "style-Blocke fehlen"
        import subprocess

        out = subprocess.run(
            ["git", "show", "HEAD:index.html"], capture_output=True, check=True
        )
        head = out.stdout.decode("utf-8")
        head_blocks = re.findall(r"<style>(.*?)</style>", head, re.DOTALL)
        assert len(head_blocks) >= 1, "HEAD hat kein style-Block"
        assert blocks[0] == head_blocks[0], "MapLibre-CSS wurde veraendert"


class TestClockboxAria:
    """Die Clockbox ist ein role=timer ohne aria-live."""

    def test_clockbox_role_timer(self, page):
        cb = page.query_selector(".clockbox")
        assert cb is not None, ".clockbox nicht im Geruest"
        assert cb.get_attribute("role") == "timer"

    def test_clockbox_aria_label(self, page):
        cb = page.query_selector(".clockbox")
        assert cb is not None
        label = cb.get_attribute("aria-label")
        assert label, f"aria-label fehlt oder leer: {label!r}"

    def test_clockbox_kinder_aria_hidden(self, page):
        for sel in ["#clockLocal", "#clockUtc"]:
            el = page.query_selector(sel)
            assert el is not None, f"{sel} nicht im Geruest"
            assert el.get_attribute("aria-hidden") == "true"

    def test_clockbox_keine_aria_live(self, page):
        cb = page.query_selector(".clockbox")
        assert cb is not None
        assert cb.get_attribute("aria-live") is None


class TestSwarmMarkerDom:
    """Swarm-Marker werden per DOM aufgebaut, nicht per innerHTML."""

    def test_marker_struktur_und_label(self, page):
        _vorbereiten_swarm_marker(
            page, {"type": "volcano", "lon": 10, "lat": 20, "rKm": 5, "count": 3, "maxMag": 4.2}
        )
        ergebnis = page.evaluate(
            """() => {
                const el = window.swarmMarkers[0].element;
                const lbl = el ? el.querySelector('span.lbl') : null;
                return {
                    klasse: el ? el.className : null,
                    ring: el ? el.querySelectorAll('span.ring').length : -1,
                    ringr2: el ? el.querySelectorAll('span.ring.r2').length : -1,
                    core: el ? el.querySelectorAll('span.core').length : -1,
                    lbl: lbl ? 1 : 0,
                    kinder: el ? el.children.length : -1,
                    lblText: lbl ? lbl.textContent : null,
                    lblKinder: lbl ? lbl.childElementCount : -1,
                    inj: el ? el.querySelectorAll('img,script,iframe').length : -1
                };
            }"""
        )
        assert ergebnis["klasse"] == "swarm-pulse-marker"
        # Zwei Ring-Elemente (ring + ring r2) wie im Prompt gefordert
        assert ergebnis["ring"] == 2
        assert ergebnis["ringr2"] == 1
        assert ergebnis["core"] == 1
        assert ergebnis["lbl"] == 1
        assert ergebnis["kinder"] == 4
        assert ergebnis["lblText"] == "\U0001F41D 3 Beben \u00b7 M 4,2", (
            f"falsche lblText: {ergebnis['lblText']!r}"
        )
        assert ergebnis["lblKinder"] == 0
        assert ergebnis["inj"] == 0

    def test_marker_label_kein_html(self, page):
        _vorbereiten_swarm_marker(
            page,
            {"type": "volcano", "lon": 10, "lat": 20, "rKm": 5, "count": '<span class="hack"></span>', "maxMag": 4.2},
        )
        ergebnis = page.evaluate(
            """() => {
                const el = window.swarmMarkers[0].element;
                const lbl = el.querySelector('span.lbl');
                return {
                    hack: el.querySelectorAll('span.hack').length,
                    lblKinder: lbl.childElementCount,
                    txt: lbl.textContent
                };
            }"""
        )
        assert ergebnis["hack"] == 0, f"HTML-Injection im Marker: {ergebnis!r}"
        assert ergebnis["lblKinder"] == 0, f"lbl hat Elementkinder: {ergebnis!r}"
        assert '<span class="hack"></span>' in ergebnis["txt"], (
            f"lblText fehlt den Literal: {ergebnis['txt']!r}"
        )
