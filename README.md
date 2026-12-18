# Sendungsverfolgung für Importe

Webanwendung mit **Python, Flask und SQLite** zur Verfolgung von Containersendungen von ausländischen Lieferanten (z. B. mit MSC oder Maersk). Das Projekt orientiert sich an Abläufen aus dem Import- und Handelsalltag.

## Funktionen
- Dashboard mit Anzahl der Sendungen pro Status, überfälligen Sendungen, Ankünften der nächsten 14 Tage und durchschnittlicher Verspätung
- Lieferanten anlegen (mit Anzahl der Sendungen)
- Sendungen anlegen mit Prüfung der Eingaben (Datum, Pflichtfelder, eindeutige Referenz)
- Suche (Referenz oder Lieferant) und Filter nach Status
- Status ändern (Bestellt, Unterwegs, Im Hafen, Geliefert); beim Status "Geliefert" wird das Ankunftsdatum automatisch gespeichert
- Verspätung wird automatisch berechnet
- Sendung löschen

## Starten
```bash
pip install flask
python app.py
```
Danach im Browser öffnen: http://127.0.0.1:5000

Die Datenbank `sendungen.db` wird beim ersten Start automatisch erstellt.

## Projektstruktur
- `app.py`: Datenbank und Flask-Routen
- `templates/`: HTML-Seiten (Jinja2)

## Datenbankmodell
- `lieferanten` (id, name, land)
- `sendungen` (id, referenz, lieferant_id, reederei, hafen, abfahrt, erwartet, angekommen, status)

## Was ich dabei gelernt habe
- SQL mit JOIN, GROUP BY, Aggregatfunktionen (COUNT, AVG) und Datumsberechnung
- Fremdschlüssel, UNIQUE-Regeln und Fehlerbehandlung (IntegrityError)
- Flask: Routen mit Parametern, GET und POST, Redirects, Flash-Meldungen
- Eingaben auf dem Server prüfen
- Berechnete Werte (Verspätung) in SQL und Python

## Mögliche Erweiterungen
- Sendungen bearbeiten
- Login und Benutzerrollen
- Export als CSV
- Automatische Tests mit pytest
