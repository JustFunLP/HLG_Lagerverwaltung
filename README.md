# HLG Lagerverwaltung

Lokale Lagerverwaltung der Historischen Löschgruppe (HLG). Läuft unter Windows im Browser, ohne Cloud.

## Start
1. Python 3 installieren und dabei „Add Python to PATH“ aktivieren.
2. `Lagerverwaltung_HLG/start_windows.bat` doppelklicken.
3. Der Browser öffnet http://127.0.0.1:8000. Das Konsolenfenster offen lassen.

Ausführlich: [Installationsanleitung](Installationsanleitung_HLG_Lagerverwaltung.pdf) · [Funktionsübersicht](Lagerverwaltung_HLG/README.txt)

## Aufbau
| Pfad | Inhalt |
|---|---|
| `Lagerverwaltung_HLG/backend/app/main.py` | Server (FastAPI) und Datenbankzugriff |
| `Lagerverwaltung_HLG/backend/app/static/` | Oberfläche, Logo, Bilder |
| `Lagerverwaltung_HLG/backend/app/lager.db` | Bestand (SQLite) |
| `Lagerverwaltung_HLG/backend/app/seed_data.json` | Ausgangsbestand aus der Excel 2026 |

## Achtung beim Aktualisieren
`lager.db` enthält den Bestand zum Zeitpunkt des Hochladens. Vor jedem Update die eigene `lager.db` sichern und nicht durch die Datei aus dem Repo ersetzen.
