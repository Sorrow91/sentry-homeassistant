<p align="center"><img src="custom_components/sentry_alarm/brand/icon@2x.png" alt="" width="110"></p>

# Sentry Alarm

Alarmanlage für Home Assistant, komplett in der Oberfläche eingerichtet. Sie läuft allein oder zusammen mit Sentry, einem selbst gebauten Anzeigegerät mit LED-Ring und rundem Display für die Wand.

![Übersicht, Modi und Sensoren](images/pages.png)

## Was sie kann

- **Vier Modi:** Abwesend, Zuhause, Nacht und Urlaub, jeder mit eigenen Zeiten und Sensoren
- **Eigene Modi:** bis zu vier weitere mit Namen, Symbol und eigener Ringfarbe, etwa für den Hund oder die Putzhilfe. Jeder bekommt einen Knopf für Automationen. Home Assistant und Apple Home zeigen ihn als Abwesend, Zuhause oder Nacht, je nachdem, welchem er ähnelt
- **Sensoren:** Fenster, Türen, Bewegung und Manipulation. Rauch, Wasser und Gas auch bei ausgeschaltetem Alarm
- **Weniger Fehlalarme:** Ein Bewegungsmelder ist ein Hinweis, zwei sind ein Alarm. Pause, solange der Saugroboter fährt
- **Bei Alarm:** Sirene, Licht und ein Kamerabild aufs Handy
- **Licht je Modus:** alles aus bis auf ausgewählte Lichter. Sie gehen bei Dunkelheit an, auf Wunsch abwechselnd, damit das Zuhause im Urlaub bewohnt wirkt
- **Mitteilungen** auch bei leerer Batterie oder stummem Sensor
- **Codes** je Person, auf Wunsch mit Ablaufdatum
- **Türschloss:** beim Auf- und Abschließen aus- und einschalten
- **Karte** mit Ziffernfeld fürs Dashboard

![Die Karte: aus, Modus wählen, an, Code eingeben](images/card.png)

## Einbauen

Nötig ist Home Assistant ab 2026.12.

### Mit dem Marketplace

[![Im Marketplace öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Sorrow91&repository=sentry-homeassistant&category=integration)

1. Auf den Knopf tippen. Oder unter „Einstellungen“, „Marketplace“ auf „Über Link hinzufügen“ tippen und `https://github.com/Sorrow91/sentry-homeassistant` eintragen. Beim ersten Mal fragt Home Assistant nach einer Verbindung zu GitHub.
2. Sentry Alarm installieren und Home Assistant neu starten.

Neue Versionen stehen unter „Einstellungen“, „Updates“.

### Von Hand

Den Ordner `custom_components/sentry_alarm` nach `config/custom_components/` kopieren und Home Assistant neu starten. Für ein Update den Ordner ersetzen. Wer später zum Marketplace wechselt, installiert Sentry Alarm dort einmal, die Einstellungen bleiben.

## Einrichten

1. Unter „Einstellungen“, „Geräte & Dienste“ auf „Integration hinzufügen“ tippen und „Sentry Alarm“ wählen. Ein Sentry-Gerät im selben WLAN findet Home Assistant dort von selbst: „Hinzufügen“ und am Display „Verbinden“ antippen.
2. Sensoren auswählen.
3. Alles Weitere steht in der Seitenleiste unter „Sentry“. Die Karte fürs Dashboard heißt „Sentry Alarm“.

## Codes schützen

Sobald eine Person ohne Ablaufdatum angelegt ist, lassen sich Einstellungen und Codes in Home Assistant nur noch mit einem solchen Code ändern. Der Zugang bleibt fünf Minuten offen, nur für die eigene Anmeldung. Änderungen an Personen kommen als Mitteilung aufs Handy.

Code vergessen: Auf der Einstellungsseite des Geräts einen neuen vergeben. Ohne Gerät Home Assistant anhalten, die Datei `config/.storage/sentry_alarm.einstellungen` löschen und Sentry Alarm neu einstellen.

Das schützt nicht vor jemandem, der Home Assistant verwaltet und die Integration entfernt oder ihre Dateien ändert. Dafür Home Assistant selbst mit einem starken Passwort und Zwei-Faktor-Anmeldung sichern.

## Gut zu wissen

Läuft Home Assistant nicht, überwacht die Alarmanlage nichts. Ein Sentry-Gerät kann dafür den Notbetrieb nutzen.

## Entwickeln

`pytest` startet für jeden Test ein echtes Home Assistant. `www/pages.js` läuft auch auf der Einstellungsseite des Geräts, dort heißt die Kopie `alarm_pages.js`.

## Lizenz

Sentry Alarm steht unter der GPLv3, der Text liegt in [`LICENSE`](LICENSE). Teile der Alarmlogik orientieren sich an [Alarmo](https://github.com/nielsfaber/alarmo), siehe [NOTICE](NOTICE).
