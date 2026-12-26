# HLG Lagerverwaltung

Lagerverwaltung der Historischen Löschgruppe (HLG) als Windows-Programm. Bestand und Bilder bleiben auf dem eigenen PC.

## Installieren
1. Unter [Releases](../../releases/latest) die Datei `HLG_Lager_setup.exe` herunterladen und starten.
2. Der mitgelieferte Excel-Bestand 2026 wird automatisch eingerichtet. Ist auf dem PC schon ein Bestand vorhanden, bleibt dieser erhalten.

Python wird nicht benötigt.

## Updates
Das Programm sucht beim Start und danach alle 30 Minuten nach einer neuen Version und zeigt unten rechts einen Hinweis. „Jetzt aktualisieren“ lädt das Update, installiert es und startet das Programm neu.

Das Symbol oben rechts zeigt den Stand: grüner Haken = aktuell, roter Pfeil = neue Version, grauer Kreis = unbekannt (z. B. offline). Ein Klick prüft sofort.

## Bestand und Sicherung
Alles liegt unter `%LOCALAPPDATA%\HLG Lagerverwaltung`, getrennt vom Programm. Updates und Deinstallation fassen den Ordner nicht an. Vor dem ersten Start einer neuen Version wird die Datenbank nach `sicherungen` kopiert. Für eine vollständige Sicherung das Programm schließen und den ganzen Ordner kopieren.

## Aufbau
| Pfad | Inhalt |
|---|---|
| `Lagerverwaltung_HLG/backend/app/main.py` | Server (FastAPI) und Datenbankzugriff |
| `Lagerverwaltung_HLG/backend/app/static/` | Oberfläche, Logo, Bilder |
| `Lagerverwaltung_HLG/backend/app/lager.db` | Bestand (SQLite) |
| `Lagerverwaltung_HLG/backend/app/seed_data.json` | Ausgangsbestand aus der Excel 2026 |
| `installer/` | Startprogramm, Setup und automatischer Windows-Test |

## Neue Version veröffentlichen
1. Nummer und Hinweistext in `Lagerverwaltung_HLG/backend/app/version.py` anpassen und nach `main` hochladen.
2. GitHub baut und testet automatisch. Danach liegen die Setups unter Releases, die Update-Datei samt `version.json` zusätzlich im Zweig `ausgabe`.
3. `HLG_Lager_Update_x.y.z.exe` und `version.json` aus dem Zweig `ausgabe` ins öffentliche Repo `HLG_Lager_Updates` übernehmen. Erst dann sehen installierte Programme das Update.

Nach Änderungen an `style.css` einmal `python installer/dark_css.py` ausführen, das erzeugt die dunklen Farben neu.

Niemals `HLG_Lager_setup.exe` ins öffentliche Repo legen, sie enthält den Bestand.

## Bisheriger Start im Browser
`Lagerverwaltung_HLG/start_windows.bat` funktioniert weiterhin (mit Python, ohne Update-Funktion). Dazu gehört die [bisherige Anleitung](Installationsanleitung_HLG_Lagerverwaltung.pdf).
