# SeismoWatch - Interaktives Erdbeben-Monitoring (2D/3D)

## Was ist das

Ein statisches Single-File-Dashboard fuer globale Erdbebentätigkeit in Echtzeit.
MapLibre GL JS und die Kanten-Umrisse (Natural Earth 110m) sind inline
eingebettet, damit die Seite **ohne Internet** laeuft.

- Live: http://192.168.11.119:8086/
- Ablage: CT 11119 `/home/silord/WebServer/earthquake-world/`
- Dienst: `earthquake-world.service` (python3 -m http.server 8086, User silord)
- Daten-Cron: `*/10 * * * *` als silord -> `fetch_usgs.py`

## Dateien

| Datei | Zweck |
|---|---|
| `index.html` | Die komplette App (~1,97 MB). CSS, MapLibre, eingebetteter Snapshot (Erdbeben + Vulkane + Kontinentumrisse) und die Anwendungslogik. |
| `fetch_usgs.py` | Holt die drei USGS-Feeds (all_hour, 2.5_week, 4.5_month) und schreibt `data/feeds.json`. Atomic write via `.tmp` + `os.replace`. |
| `data/feeds.json` | Laufender Datenstand (wird alle 10 Min neu geschrieben). |
| `logs/fetch_usgs.log` | Log des Fetchers. |

## Datenfluss

1. Der Cron ruft alle 10 Minuten `fetch_usgs.py` auf.
2. Der Fetch holt die USGS-Feeds und legt sie als `data/feeds.json` ab.
   Faellt der Cron aus, faellt die Seite auf die externe USGS-API bzw. den
   eingebetteten Snapshot zurueck.
3. Der Browser laedt die Seite statisch vom WebServer und fragt die Daten
   ab.

## Lokal testen

```bash
cd /home/silord/projects/seismowatch
python3 -m http.server 8099 --bind 0.0.0.0
# dann http://192.168.11.133:8099/
```

## Aenderungen

Die Datei `index.html` ist **eine** Datei mit eingebettetem CSS und JS.
Aenderungen daran direkt machen und dann deployen:

```bash
# Quelle bearbeiten
# danach auf CT 11119 kopieren und neu laden (http.server braucht keinen Restart,
# aber der Browser braucht einen Cache-Buster)
scp index.html root@192.168.11.119:/tmp/sw_index.html
ssh root@192.168.11.119 'install -o silord -g silord -m 644 /tmp/sw_index.html /home/silord/WebServer/earthquake-world/index.html'
```

## Konventionen

- Kommentare und Texte auf Deutsch, Umlaute als ue/ae/oe wenn moeglich
- Zeiten: Anzeige Europe/Vienna (zoneinfo), gespeichert UTC
- Commit-Stil: Conventional Commits auf Deutsch

## Wichtig

- `data/feeds.json` und `logs/` sind Laufzeitdaten und gehoeren NICHT ins
  Git-Repo (sie aendern sich alle 10 Minuten).
- Der eingebettete Snapshot in `index.html` ist der Offline-Fallback. Er
  wird nur bei einem bewussten Rebuild erneuert.
