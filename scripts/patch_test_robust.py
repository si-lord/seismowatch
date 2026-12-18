#!/usr/bin/env python3
"""Idempotenter Patch: Test-Robustheit in tests/test_round4.py.

Grund: bei zurueckgenommenem Fix brach der Test mit KeyError ab statt mit
einer Assertion - nach Skill-Regel zaehlt das NICHT als Treffer ("der Test
ist dann kaputt, nicht die Fix"). Die Flags werden jetzt mit .get() gelesen,
sodass ein fehlendes Feld als AssertionError endet.
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIEL = os.path.join(REPO, "tests", "test_round4.py")

ERSETZUNGEN = [
    (
        '        assert q["mag"] == 5.4, q\n'
        '        assert q["depth"] == 34.1, q\n'
        '        assert q["magKnown"] is True, q\n'
        '        assert q["depthKnown"] is True, q\n',
        '        assert q["mag"] == 5.4, q\n'
        '        assert q["depth"] == 34.1, q\n'
        '        assert q.get("magKnown") is True, q\n'
        '        assert q.get("depthKnown") is True, q\n',
    ),
    (
        '        assert by_id["a"]["magKnown"] is False and by_id["a"]["mag"] == 0, by_id["a"]\n'
        '        assert by_id["b"]["magKnown"] is False and by_id["b"]["mag"] == 0, by_id["b"]\n'
        '        assert by_id["c"]["depthKnown"] is False and by_id["c"]["depth"] == 0, by_id["c"]\n'
        '        assert by_id["d"]["depthKnown"] is False and by_id["d"]["depth"] == 0, by_id["d"]\n'
        '        assert by_id["e"]["magKnown"] is False and by_id["e"]["depthKnown"] is False, by_id["e"]\n'
        '        assert by_id["a"]["depthKnown"] is True, by_id["a"]\n',
        '        assert by_id["a"].get("magKnown") is False and by_id["a"]["mag"] == 0, by_id["a"]\n'
        '        assert by_id["b"].get("magKnown") is False and by_id["b"]["mag"] == 0, by_id["b"]\n'
        '        assert by_id["c"].get("depthKnown") is False and by_id["c"]["depth"] == 0, by_id["c"]\n'
        '        assert by_id["d"].get("depthKnown") is False and by_id["d"]["depth"] == 0, by_id["d"]\n'
        '        assert by_id["e"].get("magKnown") is False and by_id["e"].get("depthKnown") is False, by_id["e"]\n'
        '        assert by_id["a"].get("depthKnown") is True, by_id["a"]\n',
    ),
]


def main() -> int:
    with open(ZIEL, "r", encoding="utf-8") as f:
        text = f.read()
    for alt, neu in ERSETZUNGEN:
        anz = text.count(alt)
        if anz != 1:
            print(f"ABBRUCH: Muster kommt {anz}x vor (nicht eindeutig): {alt[:60]!r}")
            return 1
        text = text.replace(alt, neu)
    with open(ZIEL, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"OK: {len(ERSETZUNGEN)} Ersetzungen geschrieben -> {ZIEL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
