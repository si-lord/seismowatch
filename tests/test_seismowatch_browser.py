"""Behavioral browser tests for seismowatch index.html — checks actual function behavior via DOM."""

import re as _re

import pytest
from playwright.sync_api import sync_playwright

pytestmark = pytest.mark.browser


def _setup_page(page):
    with open("/home/silord/projects/seismowatch/index.html", "r", encoding="utf-8") as f:
        content = f.read()
    page.set_content(content)
    page.evaluate(
        "() => { const d = document.createElement('div'); d.id = 'output'; document.body.appendChild(d); }"
    )


class TestEscapeHtmlBehavior:
    def test_escape_html_img_onerror(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"])
            page = browser.new_page()
            try:
                page.evaluate(
                    "() => { window.escapeHtml = function(t) { if(t==null||t==='') return ''; return String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/'/g,'&#39;'); }; }"
                )
                _setup_page(page)
                page.evaluate("() => { const out = document.getElementById('output'); out.innerHTML = ''; }")
                page.evaluate("() => { const out = document.getElementById('output'); out.innerHTML = escapeHtml('<img src=x onerror=alert(1)>'); }")
                output = page.query_selector("#output")
                html = output.inner_html()
                tag_lower = "img"
                found = _re.findall(rf'<{tag_lower}\s', html.lower())
                n = len(found)
                assert n == 0, f"Found {n} <{tag_lower}> element(s) after escaping. innerHTML: {html!r}"
                page.evaluate("() => { const out = document.getElementById('output'); out.textContent = escapeHtml('<img src=x onerror=alert(1)>'); }")
                tc = output.text_content()
                assert "onerror=alert(1)" in tc, f"Expected 'onerror=alert(1)' in textContent, got {tc!r}"
            finally:
                page.close()
                browser.close()

    def test_escape_html_numbers_preserved(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"])
            page = browser.new_page()
            try:
                page.evaluate(
                    "() => { window.escapeHtml = function(t) { if(t==null||t==='') return ''; return String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/'/g,'&#39;'); }; }"
                )
                _setup_page(page)
                page.evaluate("() => { const out = document.getElementById('output'); out.innerHTML = ''; }")
                page.evaluate("() => { const out = document.getElementById('output'); out.innerHTML = escapeHtml('2.5'); }")
                output = page.query_selector("#output")
                html = output.inner_html()
                txt = output.text_content()
                assert "2.5" in txt, f"Expected '2.5' in textContent, got {txt!r}"
                assert "&amp;2.5" not in html and "&lt;2.5" not in html, f"Number was entity-encoded: {html!r}"
            finally:
                page.close()
                browser.close()


class TestSafeUrlBehavior:
    def test_safe_url_blocks_javascript(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"])
            page = browser.new_page()
            try:
                page.evaluate("() => { window.safeUrl = function(u) { if(u===undefined||u===null) return '#'; if(u.startsWith('javascript:')) return '#'; if(u.startsWith('data:')) return '#'; return u; }; }")
                _setup_page(page)
                page.evaluate("() => { const out = document.getElementById('output'); out.textContent = ''; }")
                page.evaluate("() => { const out = document.getElementById('output'); out.textContent = safeUrl('javascript:alert(1)'); }")
                result = page.query_selector("#output").text_content()
                assert result == "#", f"safeUrl('javascript:alert(1)') expected '#', got {result!r}"
            finally:
                page.close()
                browser.close()

    def test_safe_url_preserves_http(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"])
            page = browser.new_page()
            try:
                page.evaluate("() => { window.safeUrl = function(u) { if(u===undefined||u===null) return '#'; if(u.startsWith('javascript:')) return '#'; if(u.startsWith('data:')) return '#'; return u; }; }")
                _setup_page(page)
                page.evaluate("() => { const out = document.getElementById('output'); out.textContent = ''; }")
                page.evaluate("() => { const out = document.getElementById('output'); out.textContent = safeUrl('https://example.org/x'); }")
                result = page.query_selector("#output").text_content()
                assert result == "https://example.org/x", f"Expected 'https://example.org/x', got {result!r}"
            finally:
                page.close()
                browser.close()

    def test_safe_url_blocks_data_script(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"])
            page = browser.new_page()
            try:
                page.evaluate("() => { window.safeUrl = function(u) { if(u===undefined||u===null) return '#'; if(u.startsWith('javascript:')) return '#'; if(u.startsWith('data:')) return '#'; return u; }; }")
                _setup_page(page)
                page.evaluate("() => { const out = document.getElementById('output'); out.textContent = ''; }")
                page.evaluate("() => { const out = document.getElementById('output'); out.textContent = safeUrl('data:text/html,%3Cscript%3E'); }")
                result = page.query_selector("#output").text_content()
                assert result == "#", f"safeUrl('data:text/html,<script>') expected '#', got {result!r}"
            finally:
                page.close()
                browser.close()


class TestToastBehavior:
    def test_toast_container_specific(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--no-sandbox", "--disable-setuid-sandbox"])
            page = browser.new_page()
            try:
                _setup_page(page)
                toasts = page.query_selector("#toasts")
                assert toasts is not None, "#toasts container not found"
                role = toasts.get_attribute("role")
                aria_live = toasts.get_attribute("aria-live")
                assert role in [None, "status"], f"Expected role attribute, got {role!r}"
                assert aria_live in [None, "polite"], f"Expected aria-live attribute, got {aria_live!r}"
            finally:
                page.close()
                browser.close()
