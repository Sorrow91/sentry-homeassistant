# Sentry Alarm

Alarmanlage für Home Assistant. Sie läuft allein oder zusammen mit dem Anzeigegerät [Sentry](https://github.com/Sorrow91/sentry).

**Stand:** Version 1.9.1, geprüft in einem Test-Home-Assistant und mit dem simulierten Gerät.

## Was sie kann

- Vier Modi: Abwesend, Zuhause, Nacht und Urlaub, jeder mit eigenen Zeiten und Sensoren. Geräte lassen sich direkt im Modus hinzufügen, die Liste der Sensoren zeigt bei jedem seine Modi
- Hersteller, Modell, Version und Adresse bei jedem Sensor, jeder Kamera und jedem Saugroboter, soweit Home Assistant sie kennt
- Fenster, Türen, Bewegung, Rauch, Wasser, Gas und Manipulation überwachen. Rauch, Wasser und Gas auch bei ausgeschaltetem Alarm
- Bei Bosch Smart Home auch die einzelnen Rauchmelder aufnehmen. Dann steht bei Rauch der Raum da, das Hauptsystem gehört weiter dazu
- Meldet ein Bewegungsmelder, ist das ein Hinweis, bei zweien ein Alarm, auf Wunsch schon beim ersten. Melder lassen sich zusammenfassen, dann zählen sie als einer. Pause, solange der Saugroboter fährt
- Bei Alarm Sirene und Licht einschalten und ein Kamerabild aufs Handy schicken. Antippen öffnet das Bild, die letzten 30 bleiben gespeichert
- Live-Bild der Kameras als Vorschau, erst nach dem Antippen
- Mitteilungen über die Home-Assistant-App, auch bei leerer Batterie oder stummem Sensor
- Eigener Code je Person, auf Wunsch mit Ablaufdatum
- Einstellungen und Codes in Home Assistant nur mit eigenem Code ändern
- Mit dem Türschloss ein- und ausschalten, am Gerät zeigen, ob abgeschlossen ist
- Runde Karte mit Ziffernfeld fürs Dashboard

## Einbauen

Nötig ist Home Assistant ab 2026.12.

1. Den Ordner `custom_components/sentry_alarm` nach `config/custom_components/` in Home Assistant kopieren und Home Assistant neu starten.
2. Mit Gerät: Home Assistant findet Sentry unter „Einstellungen“, „Geräte & Dienste“. „Hinzufügen“ antippen, am Display „Verbinden“ antippen, Sensoren auswählen.
   Ohne Gerät: dort „Integration hinzufügen“ und „Sentry Alarm“ wählen. Ein Gerät lässt sich später dazunehmen.
3. In der Seitenleiste unter „Sentry“ steht alles Weitere. Kameras und Saugroboter kommen dort unter „Geräte“ dazu.

Die Karte fürs Dashboard heißt „Sentry Alarm“. Für ein Update den Ordner ersetzen und neu starten. Ob es eine neue Version gibt und ob sie zur Firmware passt, zeigt Sentry auf seiner Einstellungsseite unter „Softwareupdate“.

## Codes schützen

Sobald eine Person ohne Ablaufdatum angelegt ist, lassen sich Einstellungen und Codes in Home Assistant nur noch mit einem solchen Code ändern. Der Zugang bleibt fünf Minuten offen, nur für die eigene Anmeldung. Änderungen an Personen kommen als Mitteilung aufs Handy.

Code vergessen: Auf der Einstellungsseite des Geräts einen neuen vergeben. Ohne Gerät Home Assistant anhalten, die Datei `config/.storage/sentry_alarm.einstellungen` löschen und Sentry Alarm neu einstellen.

Das schützt nicht vor jemandem, der Home Assistant verwaltet und die Integration entfernt oder ihre Dateien ändert. Dafür Home Assistant selbst mit einem starken Passwort und Zwei-Faktor-Anmeldung sichern.

## Gut zu wissen

Läuft Home Assistant nicht, überwacht die Alarmanlage nichts. Ein Sentry-Gerät kann dafür den Notbetrieb nutzen.

## Entwickeln

`pytest` startet für jeden Test ein echtes Home Assistant. `www/pages.js` läuft auch auf der Einstellungsseite des Geräts, dort heißt die Kopie `alarm_pages.js`.

Teile der Alarmlogik orientieren sich an Alarmo, siehe [NOTICE](NOTICE).
