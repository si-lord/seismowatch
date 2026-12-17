#!/usr/bin/env python3
"""Holt die USGS-Erdbeben-Feeds und legt sie als lokale JSON fuer SeismoWatch ab.

Zweck: Der Browser braucht kein Internet, um Erdbeben zu sehen - der Server
(CT 11119) holt die Daten alle 10 Minuten und liefert sie unter /data/feeds.json
aus. Faellt der Cron aus, fällt die Seite auf die externe USGS-API bzw. den
eingebetteten Snapshot zurueck.
"""
import json
import os
import sys
import time
import urllib.request
from datetime import UTC, datetime

BASE = "/home/silord/WebServer/earthquake-world/data"
FEEDS = [
    "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_hour.geojson",
    "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_week.geojson",
    "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_month.geojson",
]
UA = "SeismoWatch/1.0 (Hermes-Dev CT 11119)"


def main() -> int:
    os.makedirs(BASE, exist_ok=True)
    feats, seen = [], set()
    for url in FEEDS:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                gj = json.load(r)
        except urllib.error.URLError as e:
            print(f"FEHLER {url}: {e}", file=sys.stderr)
            return 1
        for f in gj.get("features") or []:
            fid = f.get("id")
            if fid and fid not in seen:
                seen.add(fid)
                feats.append(f)
    out = {
        "generated": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "generated_epoch_ms": int(time.time() * 1000),
        "type": "FeatureCollection",
        "features": feats,
    }
    tmp = os.path.join(BASE, ".feeds.json.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(out, fh, separators=(",", ":"))
    os.replace(tmp, os.path.join(BASE, "feeds.json"))
    print(f"OK {len(feats)} Beben ({out['generated']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
