"""Browser-Verhaltenstests fuer seismowatch - nutzen den echten App-Code aus index.html."""

import re as _re

import pytest

pytestmark = pytest.mark.browser


class TestEscapeHtmlBehavior:
    def test_escape_html_img_onerror(self, page):
        """escapeHtml erzeugt im DOM kein <img>-Element und Text bleibt lesbar."""
        ergebnis = page.evaluate(
            """() => {
                const out = document.createElement('div');
                out.innerHTML = escapeHtml('<img src=x onerror=alert(1)>');
                document.body.appendChild(out);
                return {html: out.innerHTML, text: out.textContent, imgs: out.querySelectorAll('img').length};
            }"""
        )
        assert ergebnis["imgs"] == 0, f"<img>-Element gefunden: {ergebnis['html']!r}"
        found = _re.findall(r'<img\s', ergebnis["html"].lower())
        assert len(found) == 0, f"Found {len(found)} <img> element(s): {ergebnis['html']!r}"
        assert "onerror=alert(1)" in ergebnis["text"], f"Text fehlt: {ergebnis['text']!r}"

    def test_escape_html_numbers_preserved(self, page):
        """escapeHtml erhaelt Zahlen ohne Entity-Kodierung."""
        ergebnis = page.evaluate(
            """() => {
                const out = document.createElement('div');
                out.innerHTML = escapeHtml('2.5');
                return {html: out.innerHTML, txt: out.textContent};
            }"""
        )
        assert "2.5" in ergebnis["txt"], f"Expected '2.5' in textContent, got {ergebnis['txt']!r}"
        assert "&amp;2.5" not in ergebnis["html"] and "&lt;2.5" not in ergebnis["html"], f"Number was entity-encoded: {ergebnis['html']!r}"


class TestSafeUrlBehavior:
    def test_safe_url_blocks_javascript(self, page):
        assert page.evaluate("safeUrl('javascript:alert(1)')") == "#"

    def test_safe_url_preserves_http(self, page):
        assert page.evaluate("safeUrl('https://example.org/x')") == "https://example.org/x"

    def test_safe_url_blocks_data_script(self, page):
        assert page.evaluate("safeUrl('data:text/html,%3Cscript%3E')") == "#"


class TestToastBehavior:
    def test_toast_container_specific(self, page):
        toasts = page.query_selector("#toasts")
        assert toasts is not None, "#toasts container not found"
        assert toasts.get_attribute("role") == "status"
        assert toasts.get_attribute("aria-live") == "polite"
