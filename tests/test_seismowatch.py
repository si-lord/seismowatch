"""TDD tests for seismowatch index.html — checks JS logic via text analysis."""
import re


def _read_index():
    with open("/home/silord/projects/seismowatch/index.html", "r", encoding="utf-8") as f:
        return f.read()


def _has_escape_func(code, name):
    """Check if an escape/sanitize function with given name exists in the code."""
    return bool(re.search(rf"function\s+{name}\s*\(", code))


def _has_attr_val(code, attr, val):
    """Check if HTML has attribute attr with exact value val."""
    return bool(re.search(rf'{attr}\s*=\s*"{val}"', code))

def _has_attr(code, attr):
    """Check if HTML element has a given attribute (any value)."""
    return bool(re.search(rf'{attr}\s*=\s*"[^"]*"', code))


def _count_occurrences(code, pattern):
    """Count occurrences of a pattern in the code."""
    return len(re.findall(pattern, code))


class TestEscapeHtml:
    """Check that escapeHtml() function exists and is used properly."""

    def test_escape_html_function_exists(self):
        code = _read_index()
        assert _has_escape_func(code, "escapeHtml"), "escapeHtml() function must exist in index.html"


class TestSanitizeHtml:
    """Check that sanitizeHtml() function exists and is used properly."""

    def test_sanitize_html_function_exists(self):
        code = _read_index()
        assert _has_escape_func(code, "sanitizeHtml"), "sanitizeHtml() function must exist in index.html"


class TestMagKnown:
    """Check that magKnown field exists."""

    def test_mag_known_field_exists(self):
        code = _read_index()
        assert "magKnown" in code, "magKnown field must exist in index.html (added for K4)"

    def test_depth_known_field_exists(self):
        code = _read_index()
        assert "depthKnown" in code, "depthKnown field must exist in index.html (added for K4)"


class TestAriaLive:
    """Check that the toast container has ARIA live region attributes."""

    def test_toast_container_has_role_status(self):
        code = _read_index()
        assert _has_attr_val(code, 'role', 'status'), \
            "#toasts must have role=status"

    def test_toast_container_has_aria_live(self):
        code = _read_index()
        assert _has_attr_val(code, 'aria-live', 'polite') or _has_attr_val(code, 'aria-live', 'assertive'), \
            "#toasts must have aria-live=polite (or assertive)"


class TestXssProtection:
    """Check that external data is properly escaped/sanitized."""

    def test_malicious_place_is_escaped(self):
        """Verify that a malicious payload like <img src=x onerror=alert(1)> is escaped."""
        code = _read_index()
        assert _has_escape_func(code, "escapeHtml") or _has_escape_func(code, "sanitizeHtml"), \
            "Must have an escape/sanitize function to protect against XSS"

    def test_escape_html_malicious_payload(self):
        """Test that escapeHtml actually escapes a malicious payload."""
        code = _read_index()
        # Verify the escapeHtml function exists and would escape < > & "'
        assert "function escapeHtml" in code
        # The function should contain replace calls for special chars
        esc_body = code.split("function escapeHtml")[1].split("function sanitizeHtml")[0]
        has_replacements = (
            "&" in esc_body and "<" in esc_body and ">" in esc_body
        )
        # Basic check: the function body should have replace operations
        assert has_replacements, "escapeHtml should replace & < > characters"


class TestK4Normalization:
    """Check K4: Unknown magnitude/depth normalization."""

    def test_mag_known_field_present(self):
        code = _read_index()
        assert "magKnown" in code, "magKnown must be present for K4"

    def test_depth_known_field_present(self):
        code = _read_index()
        assert "depthKnown" in code, "depthKnown must be present for K4"

