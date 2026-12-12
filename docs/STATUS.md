# Stand des Lüftassistenten

Diese Seite sagt in einfachen Worten, wie weit das Projekt ist. Sie wird nach jeder Etappe aktualisiert. Was genau gebaut werden soll, steht in [`konzept.md`](konzept.md).

Stand: Etappe 3a (Lüftlogik, Kern) ist gebaut und in Prüfung. Das Konzept wurde vereinfacht (siehe unten).

## Erledigt

- **Etappe 1 – Grundgerüst** (zusammengeführt): Das Haus wird einmal eingerichtet, jeder Raum ist ein eigener Unter-Eintrag. Räume lassen sich in der Oberfläche anlegen, ändern und löschen. Die Zielwerte kommen aus dem Raumtyp und sind änderbar. Jeder Raum hat ein Gerät mit dem Schalter „Lüften“ und dem Sensor „Fenster offen“.
- **Etappe 2 – Entitäten** (zusammengeführt): Sensoren „Status“, „Fertig um“, „Restzeit“, „Empfohlene Dauer“ und der Knopf „Fenster ist zu“ für Räume ohne Fensterkontakt.
- **Etappe 3a – Lüftlogik, Kern** (in Prüfung):
  - Der Schalter „Lüften“ steuert jetzt einen echten Ablauf: Warten aufs Fenster (2 Minuten), Lüften, Warten aufs Schließen, 30 Minuten Nachbeobachtung, fertig. Das gilt mit und ohne Fensterkontakt.
  - Das Lüften endet nach den Regeln des Konzepts: erste Minute abwarten, zu kalt, alle Werte im Zielbereich, Frischluft-Lüften (nach der empfohlenen Dauer, wenn schon am Anfang alles gut war) und die Maximaldauer.
  - Die Feuchte-Grenze ist um die Rückfeuchte des Raums verschärft (Bad 0,3, Küche 0,1). Feuchte zählt nur, solange Lüften sie senken kann, die Obergrenze der Temperatur nur, wenn es draußen kühler ist.
  - Die Restzeit ist ein einfacher Countdown und danach unbekannt. Der Status-Sensor zeigt als Attribute, worauf noch gewartet wird, den Endgrund und Hinweise.
  - Mindestdauer und der Anpassungs-Schalter sind entfernt. Alte gespeicherte Werte werden ignoriert. Die Faustregel gilt mindestens 1 Minute, höchstens die Maximaldauer.
  - Ein laufender Vorgang übersteht Neustart und Neuladen. Das gilt auch für das Ändern eines Raums: Änderungen an den Einstellungen wirken sofort, ohne den Vorgang zu stören. Umbenennen, Raum anlegen oder löschen und Fensterkontakte hinzufügen oder entfernen laden die Entitäten neu, der Vorgang kommt aus dem Speicher zurück.
  - Am Ende jedes Vorgangs entsteht ein Protokolleintrag (Konzept 9.1) im Speicher der Integration, mit Versionsnummer und Migrationsfunktion.

## Neues Konzept

Die Grundversion ist bewusst einfach gehalten, im Mittelpunkt steht, dass jeder Raum seine eigenen Werte lernt. Mindestdauer und der Schalter „Lüftdauer an Außentemperatur anpassen“ entfallen. Die Restzeit ist ein einfacher Countdown. Das Lernmodell hat nur zwei Werte je Raum. Alle Verfeinerungen stehen in der Merkliste (Kapitel 16 im Konzept) und werden erst bei Bedarf gebaut. Begründung: [Entscheidung vom 12.12.](development/decisions/20261212-simple-basic-version-learning-per-room.md).

## Offen

- **Etappe 3b – Meldungen:** Empfänger (Person des Benutzers, sonst alle), Countdown-Meldung, Ende-Meldung mit Aktion, Alarme, Fensterwächter, Reparaturhinweis bei einem Fensterkontakt, der länger als eine Stunde nicht verfügbar ist.
- **Etappe 3c – Werkzeug und Beta:** Entwicklungs-Konfiguration mit zwei simulierten Räumen, `script/simulate` mit festen Szenarien (Winter mit hoher Feuchte, Frischluft bei 0 °C, Frost, Bad mit Rückfeuchte, Sommer mit feuchter Außenluft) und eine Beta-Version.
- **Etappe 4 – Protokoll** (Ereignis, Import, Export und Ansicht), **Etappe 5 – Lernmodell** (zwei Werte je Raum), **Etappe 6 – Ausbau nach Merkliste** (einzeln, nur bei Bedarf), **Etappe 7 – Abschluss** (Release, Kurzanleitung zur Installation, Hinweis im README).
- README und die Anleitungen unter `docs/user/` beschreiben noch die Vorlage. Das folgt in Etappe 7.

## Installieren und aktualisieren

Das Repository ist privat. Der Marketplace liest nur öffentliche Repositories, deshalb gilt für jede Installation und jedes Update:

1. Repository auf GitHub öffentlich stellen (Settings → General → Danger Zone → Change visibility).
2. In Home Assistant im Marketplace oben rechts das Menü öffnen, „Benutzerdefinierte Repositories“ (Add from link) wählen, die Adresse `https://github.com/HiAnonym/ha-lueften-helfer` eintragen und als Typ „Integration“ wählen. Danach „Lüftassistent“ herunterladen. Bei einem Update: den Eintrag öffnen und die neue Version herunterladen. Für Beta-Versionen im Eintrag den Schalter „Pre-release“ einschalten, denn Betas sind GitHub-Pre-Releases.
3. Home Assistant neu starten.
4. Repository wieder privat stellen (gleiche Stelle wie in Schritt 1).

Das Release-ZIP und die Beta-Veröffentlichung entstehen erst in Etappe 3c. Bis dahin gibt es nichts zu installieren.

## Zeitraffer-Skript

`script/simulate` entsteht in Etappe 3c. Es spielt simulierte Sensorkurven mit vorgespulter Zeit ab und druckt eine Zeitleiste mit Status, Restzeit und Meldungen. Der genaue Aufruf und die Optionen werden hier eingetragen, sobald das Skript existiert.

## Bekannte Probleme

- Es gibt noch keine Meldungen. Das Lüften endet und wechselt den Status, aber niemand wird benachrichtigt. Das kommt in Etappe 3b.
- Ein Raum ohne Fensterkontakt wartet bis zur Bestätigung („Fenster ist zu“ oder Schalter aus). Ohne Meldung merkt man das nur am Status, bis 3b da ist.
- Meldet ein Raum nach dem Start keinen einzigen Messwert (alle Sensoren fehlen oder sind nicht verfügbar), gilt er nach einer Minute als „fertig“. Das folgt dem Konzept (fehlende Werte werden übersprungen).
- Anlegen oder Löschen eines Raums lädt die Integration neu. Laufende Vorgänge anderer Räume kommen aus dem Speicher zurück und werden als „fortgesetzt“ markiert.
- Das Konzept nennt für Test T16 einen Endwert von etwa 53 % Feuchte. Nach der Formel aus 10.3 ergibt sich bei den Werten von T1 etwa 57 %. Der Test prüft die Formel, nicht den Richtwert.
- Es gibt noch keine Prüfung in einem laufenden Home Assistant mit echten Sensoren. Alles ist bisher nur mit automatischen Tests geprüft.

## Nächster Schritt

Freigabe von Etappe 3a abwarten, dann Etappe 3b (Meldungen).
