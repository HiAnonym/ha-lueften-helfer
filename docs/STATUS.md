# Stand des Lüftassistenten

Diese Seite sagt in einfachen Worten, wie weit das Projekt ist. Sie wird nach jeder Etappe aktualisiert. Was genau gebaut werden soll, steht in [`konzept.md`](konzept.md).

Stand: Etappe 3a (Lüftlogik, Kern), 3b (Meldungen), 3c (Werkzeug) und 4a (Protokoll nach außen) sind zusammengeführt, Etappe 4b (Import und Export) ist in Prüfung, die Beta `0.2.0-beta.1` ist veröffentlicht. Die kleinen Korrekturen nach einer Gesamtdurchsicht von `main` sind ebenfalls zusammengeführt (siehe unten). Das Konzept wurde vereinfacht.

## Erledigt

- **Etappe 1 – Grundgerüst** (zusammengeführt): Das Haus wird einmal eingerichtet, jeder Raum ist ein eigener Unter-Eintrag. Räume lassen sich in der Oberfläche anlegen, ändern und löschen. Die Zielwerte kommen aus dem Raumtyp und sind änderbar. Jeder Raum hat ein Gerät mit dem Schalter „Lüften“ und dem Sensor „Fenster offen“.
- **Etappe 2 – Entitäten** (zusammengeführt): Sensoren „Status“, „Fertig um“, „Restzeit“, „Empfohlene Dauer“ und der Knopf „Fenster ist zu“ für Räume ohne Fensterkontakt.
- **Etappe 3a – Lüftlogik, Kern** (zusammengeführt):
  - Der Schalter „Lüften“ steuert jetzt einen echten Ablauf: Warten aufs Fenster (2 Minuten), Lüften, Warten aufs Schließen, 30 Minuten Nachbeobachtung, fertig. Das gilt mit und ohne Fensterkontakt.
  - Das Lüften endet nach den Regeln des Konzepts: erste Minute abwarten, zu kalt, alle Werte im Zielbereich, Frischluft-Lüften (nach der empfohlenen Dauer, wenn schon am Anfang alles gut war) und die Maximaldauer.
  - Die Feuchte-Grenze ist um die Rückfeuchte des Raums verschärft (Bad 0,3, Küche 0,1). Feuchte zählt nur, solange Lüften sie senken kann, die Obergrenze der Temperatur nur, wenn es draußen kühler ist.
  - Die Restzeit ist ein einfacher Countdown und danach unbekannt. Der Status-Sensor zeigt als Attribute, worauf noch gewartet wird, den Endgrund und Hinweise.
  - Mindestdauer und der Anpassungs-Schalter sind entfernt. Alte gespeicherte Werte werden ignoriert. Die Faustregel gilt mindestens 1 Minute, höchstens die Maximaldauer.
  - Ein laufender Vorgang übersteht Neustart und Neuladen. Das gilt auch für das Ändern eines Raums: Änderungen an den Einstellungen wirken sofort, ohne den Vorgang zu stören. Umbenennen, Raum anlegen oder löschen und Fensterkontakte hinzufügen oder entfernen laden die Entitäten neu, der Vorgang kommt aus dem Speicher zurück.
  - Am Ende jedes Vorgangs entsteht ein Protokolleintrag (Konzept 9.1) im Speicher der Integration, mit Versionsnummer und Migrationsfunktion.

- **Etappe 3b – Meldungen und Fensterwächter** (zusammengeführt):
  - Meldungen gehen an die Person, die den Schalter eingeschaltet hat (über Benutzer, Person, Geräte-Tracker und die Handys aus der Hauseinrichtung). Klappt das nicht, etwa bei einer Automation, gehen sie an alle Handys. Alarme gehen immer an alle. Die Texte sind auf Deutsch und Englisch, je nach Sprache von Home Assistant.
  - Countdown-Meldung beim Lüften (Live-Update mit Stoppuhr, wird aktualisiert und am Ende entfernt), Ende-Meldung mit Messwerten, Außentemperatur und Wärmeverlust, Meldung „kein Fenster geöffnet“. Ohne Fensterkontakt hat die Ende-Meldung die Aktion „Fenster ist zu“, die wie der Knopf wirkt.
  - Fensterwächter: Alarm bei zu lange offenem Fenster (nur wenn es draußen kälter ist als die Heizgrenze), bei Auskühlen (erneut erst, wenn die Temperatur zwischendurch 0,5 K über der Grenze lag) und wenn alle das Zuhause verlassen. Er übernimmt, sobald kein Lüftvorgang mehr läuft; die Öffnungsdauer zählt ab dieser Übernahme. Ohne Kontakt gibt es eine einmalige Erinnerung, wenn das Schließen nicht bestätigt wurde.
  - Reparaturhinweis, wenn ein Fensterkontakt länger als eine Stunde nicht verfügbar ist. „Nicht verfügbar seit“ wird im Speicher gesichert und übersteht einen Neustart.
  - Wird ein Wert, der zu Beginn zu hoch war, während des Lüftens unlesbar, zählt er nicht als im Ziel. Das Lüften endet dann nach der empfohlenen Dauer, und die Meldung sagt nicht „im grünen Bereich“.
  - Der Richtwert für T16 im Konzept ist auf etwa 57 % korrigiert.

- **Etappe 4a – Protokoll nach außen** (zusammengeführt):
  - Jeder Lüftvorgang löst das Ereignis `lueftassistent_protokoll` aus, erscheint im Logbuch („9 min gelüftet – fertig · Feuchte 82 → 64 % · ≈ 0,06 kWh“) und wird als eine Zeile an `/config/lueftassistent/protokoll.jsonl` angehängt. Die Kopie lässt sich in den Haus-Einstellungen abschalten, ein Schreibfehler wird nur als Warnung ins Protokoll von Home Assistant geschrieben.
  - Neue Entitäten je Raum: „Wärmeverlust letzter Vorgang“, „Wärmeverlust gesamt“ (läuft weiter, auch wenn alte Einträge herausfallen), „Lüftvorgänge“ (Anzahl, Diagnose), „Letzter Lüftvorgang“ (mit den Kerndaten als Attribute) und der Kalender „Lüftvorgänge“.
  - Die Diagnose enthält die letzten 50 Einträge je Raum (Personennamen geschwärzt) und eine Übersicht der archivierten Räume.
  - Wird ein Raum gelöscht, bleibt sein Protokoll im Speicher erhalten (Archiv); nur der Laufzustand wird entfernt. Der Export nimmt das Archiv mit.

- **Etappe 4b – Import und Export** (in Prüfung):
  - Die Haus-Einstellungen haben jetzt ein Menü: „Haus-Einstellungen“ und „Protokoll importieren“. Der Import liest eine JSONL-Datei (Vorschlag `/config/lueftassistent/protokoll.jsonl`, die lesbare Kopie der Integration), überspringt Zeilen ohne JSON wie die Kopfzeilen der File-Integration und lässt jeden Raumnamen aus der Datei einem Raum zuordnen, als gelöschten Raum aufbewahren oder verwerfen. Vorgänge, die ein Raum schon hat (gleicher Start), werden nicht doppelt eingetragen. Einträge des alten Blueprints (Version 1) bekommen `quelle: blueprint` und die Raum-ID.
  - Neue Aktion `lueftassistent.export` (nur für Administratoren): Raum, Zeitraum und Format `csv` oder `jsonl` sind wählbar, die Datei liegt in `/config/lueftassistent/export/`, die Antwort nennt Pfad und Anzahl. Die CSV hat Semikolon, Dezimalkomma und UTF-8 mit BOM, damit Excel sie direkt richtig öffnet. Gelöschte Räume sind dabei.
  - Neuer Knopf „Protokoll exportieren“ am Haus-Gerät: erstellt die CSV und zeigt eine Benachrichtigung mit Download-Link, der 15 Minuten gilt und eine Anmeldung voraussetzt.
  - Die Integration hängt jetzt von `http` ab (für den Download).

- **Etappe 5 – Lernmodell** (Pull Request offen, noch nicht zusammengeführt):
  - Jeder Raum lernt nach jedem Protokolleintrag zwei Werte (Konzept 10): den Luftaustausch k und die Rückfeuchte r. Sie werden im Speicher des Raums gesichert und überstehen Neustarts. Räume mit vorhandenem Protokoll rechnen sie einmal daraus nach.
  - Das Feuchte-Ziel nutzt das gelernte r (vorher den Startwert des Raumtyps, solange nichts gelernt ist). Die empfohlene Dauer kommt ab 3 gültigen Vorgängen aus k, davor gilt die Faustregel.
  - Neue Entitäten je Raum: Sensor „Luftwechselrate (gelernt)“ (Diagnose, erwartete Rate bei den aktuellen Temperaturen, k als Attribut), Sensor „Rückfeuchte-Anteil (gelernt)“ (Diagnose) und der Knopf „Lernwerte zurücksetzen“. Die Diagnose enthält die Lernwerte.
  - Der Reset setzt k auf „unbekannt“ und r auf den Startwert zurück und merkt sich den Zeitpunkt. Das Protokoll bleibt. Eine spätere Neuberechnung (`RoomCoordinator.async_relearn()`) berücksichtigt nur Vorgänge, deren Protokolleintrag nach dem Reset geschrieben wurde.
  - Der Import aus 4b rechnet die Lernwerte des Raums sofort aus dem Protokoll neu, sobald Einträge dazugekommen sind. Importierte Vorgänge lehren den Raum also ohne weiteren Schritt.
  - Neues Szenario `bad5` im Zeitraffer-Skript: fünf Lüftvorgänge im Bad hintereinander mit einer Tabelle, wie sich k, r und die empfohlene Dauer entwickeln.

- **Korrektur – Sichtbarkeit** (zusammengeführt): Die Integration erscheint jetzt unter „Integrationen“ statt nur unter „Helfer“ (`integration_type` ist `hub`). Haus-Einstellungen und „Raum hinzufügen“ sind dort direkt erreichbar. Home Assistant muss nach dem Update neu gestartet werden.

- **Korrekturen nach der Gesamtdurchsicht** (zusammengeführt, für die nächste Beta gesammelt):
  - Der Fensterwächter alarmiert nicht mehr doppelt, wenn ein Fensterkontakt kurz „nicht verfügbar“ ist oder nach einem Neustart spät erscheint. „Fenster offen“ zeigt dann „unbekannt“ statt „zu“.
  - Die README beschreibt den Lüftassistenten statt der Vorlage, und der Marketplace-Link zeigt auf das richtige Repository.
  - Eine Meldung ohne erreichbares Handy steht als Warnung im Log. Ein Handy, das nicht antwortet, hält die anderen nicht mehr auf.
  - Raumnamen sind eindeutig (ohne Rücksicht auf Groß- und Kleinschreibung). Der Benachrichtigungs-Tag hängt an der Raum-ID statt am Namen.
  - Texte mit „1 Minute“ im Singular.
  - Der nie aufgerufene Reparatur-Ablauf ist entfernt, die Diagnose ist getestet.
  - Nach einem Neustart beendet ein laufendes Lüften nicht mehr sofort, nur weil die Sensoren noch nicht wieder Werte liefern. Nicht lesbare Werte zählen erst, wenn sie nach dem Start 3 Minuten lang ausbleiben.
  - Der Fensterwächter zählt die Öffnungsdauer ab der Übernahme nach dem Lüften, auch wenn das Fenster schon vor dem Antippen offen war. Vorher kam der Alarm „Fenster noch offen“ kurz nach der Ende-Meldung.

- **Korrekturen nach der Gold-Durchsicht** (in Prüfung):
  - Kann beim Export die Datei nicht geschrieben werden (Platte voll, Ordner schreibgeschützt), zeigen Aktion und Knopf jetzt eine verständliche, übersetzte Meldung statt eines allgemeinen Fehlers.
  - Die Raum-Geräte hängen am Haus-Gerät („erreicht über“). Das Haus-Gerät wird beim Start vor den Räumen angelegt.
  - Der Optionen-Ablauf (Haus-Einstellungen und Protokoll-Import) ist zu 100 % durch Tests abgedeckt.
  - Im CSV-Export stehen Start und Ende jetzt in Ortszeit ohne Mikrosekunden (`2026-12-13 13:45:45`), damit Excel sie als Datum erkennt. Das JSONL bleibt unverändert.
  - Bewusst so gelassen: Das Haus bekommt keinen Reconfigure-Schritt, weil alle Haus-Einstellungen Optionen sind und über „Konfigurieren“ jederzeit änderbar sind (es gibt keine Verbindungsdaten). Keine Entität ist standardmäßig deaktiviert, weil die gelernten Werte und „Lüftvorgänge“ zentral genutzt werden. Beides gehört später in die `quality_scale.yaml`.

- **Reparaturhinweise für fehlende Sensoren und Handys** (in Prüfung): Gibt es einen eingetragenen Raum- oder Außensensor seit über einer Stunde nicht mehr (gelöscht oder umbenannt), oder hat ein eingetragenes Handy seit über einer Stunde keinen Benachrichtigungsdienst, erscheint ein Reparaturhinweis, der sagt, wo man es behebt. „Nicht verfügbar“ zählt nicht. Die Wartezeit übersteht einen Neustart, der Hinweis verschwindet von selbst. Für Wetter, Zone und Thermostat gibt es keinen Hinweis.

- **Countdown-Meldung verbessert** (in Prüfung): Der Fortschrittsbalken bewegt sich jetzt, weil die Meldung während des Lüftens einmal pro Minute still aktualisiert wird. Eine weggewischte Meldung kommt sofort wieder, solange gelüftet wird. Nach Ablauf der geschätzten Zeit gibt es keinen negativen Timer mehr, der Balken steht auf voll und der Text sagt „Dauert noch“.

- **Strengeres Lernen des Luftaustauschs** (in Prüfung): Ein Vorgang lehrt k nur noch, wenn er mindestens 3 Minuten dauerte, die Rate höchstens 25 pro Stunde war und die absolute Feuchte um mindestens 0,5 g/m³ fiel. Auswertung echter Protokolle: Kurze Vorgänge ergaben deutlich höhere k-Werte als lange, und einzelne Ausreißer verschoben die empfohlene Dauer. Die Rückfeuchte lernt weiter auch aus kurzen Vorgängen. Die gelernten Werte tragen jetzt die Version der Lernregeln und werden beim nächsten Start einmal aus dem Protokoll neu berechnet; das Protokoll bleibt unverändert. Zurücknehmen: den zweiten Commit dieses PR zurückrollen (`git revert`), dann rechnet jeder Raum beim nächsten Start wieder mit den alten Regeln.

- **Korrektur – Raum-Einrichtung mit Bereichsvorschlägen** (in Prüfung): Ein Raum besteht jetzt aus genau einem Bereich und heißt wie dieser (optional abweichender Name). Die Einrichtung hat vier Seiten: Bereich, Raumtyp (aus dem Bereichsnamen vorgeschlagen), Sensoren (aus dem Bereich vorausgefüllt, inklusive aller Fensterkontakte) und Zielwerte. Das Gerät heißt „Lüftung“ statt wie der Raum, damit die Entitäts-IDs nicht doppelt werden (`sensor.badezimmer_lueftung_status`). Bestehende Entitäts-IDs ändern sich erst, wenn sie neu erzeugt werden.

- **Konzept ohne Haus-Details** (in Prüfung): Die Entitäts-IDs in den Vorschlägen von Kapitel 3.1 und die Beschreibung der Umgebung in Kapitel 15 sind neutral formuliert (Außensensor, Zigbee-Sensoren, Thermostat-Integration), damit das Repository öffentlich werden kann. Nur Dokumentation; die Vorschlagswerte im Code (`const.py`) und die Tests sind unverändert.

- **Neutrale Vorschlags-IDs im Code** (in Prüfung): Die Vorschläge im Haus-Formular (`sensor.outdoor_temperature` und weitere), die Tests und die Entwicklungs-Konfiguration nutzen dieselben neutralen Entitäts-IDs wie das Konzept. Die Vorschläge greifen weiter nur, wenn die Entität existiert. In einer bestehenden Entwicklungsinstanz behalten die Vorlagen-Sensoren ihre alten IDs; dort einmal die Entitäts-IDs im Register umbenennen oder die Instanz zurücksetzen.

- **Etappe 7 – Dokumentation** (in Prüfung): Die README ist gründlich auf Englisch überarbeitet, damit sie für eine spätere Veröffentlichung taugt: ohne Reste der Vorlage (nur noch der Hinweis „Based on ha-integration-blueprint“), mit Warnhinweis oben, Zweck, Voraussetzungen, Installation über den Marketplace, Einrichtung, Entitäten, Meldungen, Protokoll und Export, Grenzen, Datenschutz und Entfernen. Die Anleitungen unter `docs/user/` sind neu auf Deutsch geschrieben, abweichend von der Regel für amerikanisches Englisch, weil nur die Familie sie liest: Installation, Haus und Räume einrichten, Entitäten, Bedienung, Fehlersuche, Entfernen, alle Einstellungen und Beispiele (Doppeltipp-Kachel, Skript „Alle Räume lüften“, drei Automationen). Die Entitäts-IDs in den Beispielen sind neutrale Beispiele und nicht gegen eine laufende Instanz geprüft. Auf den Stand vom 23.12. gebracht: Reparaturhinweise für fehlende Sensoren und Handys, der neue Countdown, übersetzte Exportfehler und Ortszeit im CSV, das Haus-Gerät mit den Räumen darunter, Installation ohne Umschalten der Sichtbarkeit, neutrale Beispiel-IDs aus dem Konzept.

- **Neutraler Pfadvorschlag beim Import** (in Prüfung): Der Import-Dialog schlägt jetzt die lesbare Kopie der Integration vor (`/config/lueftassistent/protokoll.jsonl`) statt eines Pfads aus der eigenen Installation. Jeder andere Pfad lässt sich wie bisher eintragen.

- **Öffnungen ohne Start aufzeichnen** (PR 52, gemergt am 30.12.): Öffnet jemand ein Fenster mit Kontakt, ohne das Lüften zu starten, wird das jetzt auch protokolliert, mit Werten vorher, nachher und nach der Nachbeobachtung (Konzept 8.1). Unter 1 Minute ist es eine Kurzöffnung und zählt nicht als Lüften. Diese Einträge liegen getrennt von den gestarteten Vorgängen: eigener Sensor „Lüftvorgänge ohne Start“, im Export am Feld `art` erkennbar. Die bisherigen Anzeigen ändern sich nicht. Wer erst das Fenster öffnet und innerhalb von 30 Sekunden das Lüften startet, bekommt einen Vorgang, der beim Öffnen beginnt. Aufzeichnung, Mindestzeit und Pufferzeit stehen in den Haus-Einstellungen. Nach dem Update ist die Aufzeichnung an.

- **Aus Öffnungen ohne Start lernen** (in Prüfung, baut auf den strengeren Lernregeln aus PR 57 auf): Jeder Raum mit Fensterkontakt rechnet den Luftaustausch k jetzt immer doppelt, nur aus gestarteten Vorgängen und zusätzlich mit den Öffnungen ohne Start (Konzept 10.1 bis 10.3). Der neue Schalter „Aus Öffnungen ohne Start lernen“ je Raum wählt, welcher Wert die empfohlene Dauer bestimmt; er ist nach dem Update an, und Umschalten verliert nichts. Beide Werte stehen als Attribute am Sensor „Luftwechselrate (gelernt)“. Eine Öffnung zählt halb und lehrt nur, wenn sie 3 Minuten bis Maximaldauer gedauert hat und die Feuchte messbar gesunken ist. Kurzöffnungen lehren nie, die Rückfeuchte lernt nur aus gestarteten Vorgängen. Die Regelversion steigt auf 3, deshalb rechnen alle Räume beim nächsten Start einmal aus dem Protokoll neu; schon aufgezeichnete Öffnungen zählen dabei mit. Das Protokoll selbst bleibt unverändert. In einem laufenden Home Assistant mit echten Sensoren noch nicht ausprobiert.

## Neues Konzept

Die Grundversion ist bewusst einfach gehalten, im Mittelpunkt steht, dass jeder Raum seine eigenen Werte lernt. Mindestdauer und der Schalter „Lüftdauer an Außentemperatur anpassen“ entfallen. Die Restzeit ist ein einfacher Countdown. Das Lernmodell hat nur zwei Werte je Raum. Alle Verfeinerungen stehen in der Merkliste (Kapitel 16 im Konzept) und werden erst bei Bedarf gebaut. Begründung: [Entscheidung vom 12.12.](development/decisions/20261212-simple-basic-version-learning-per-room.md).

## Offen

- **Etappe 6 – Ausbau nach Merkliste** (einzeln, nur bei Bedarf), **Etappe 7 – Abschluss** (Release; die Dokumentation ist in Prüfung, siehe unten).

## Installieren und aktualisieren

Das Repository ist öffentlich, die Installation und jedes Update laufen direkt über den Marketplace:

1. In Home Assistant im Marketplace oben rechts das Menü öffnen, „Benutzerdefinierte Repositories“ (Add from link) wählen, die Adresse `https://github.com/HiAnonym/ha-lueften-helfer` eintragen und als Typ „Integration“ wählen. Den Eintrag „Lüftassistent“ öffnen.
   - **Solange es nur Beta-Versionen gibt, muss im Eintrag „Pre-release“ eingeschaltet sein, bevor du etwas herunterlädst.** Betas sind GitHub-Pre-Releases. Ohne den Schalter bietet der Marketplace den letzten Commit an, und die Installation scheitert.
   - Als Version muss ein Release wie `v0.3.1-beta.1` stehen, **kein Commit** (kein Hash wie `54a7f57`). Steht dort ein Commit, ist „Pre-release“ aus: einschalten und die Version neu wählen.
   - Bei einem Update: den Eintrag öffnen, „Pre-release“ prüfen und die neue Version herunterladen.
2. Home Assistant neu starten.

Die neueste Beta ist `0.3.1-beta.1`, als Pre-Release mit dem ZIP `lueftassistent.zip`.

## Zeitraffer-Skript

`script/simulate` spielt feste Szenarien mit simulierten Sensorkurven ab und druckt eine Zeitleiste auf Deutsch: Zeit, Status, Restzeit, Temperatur, Feuchte und was passiert. Die Zeit läuft nur in der Testumgebung schneller (30-Sekunden-Schritte, eingefrorene Uhr), der Produktivcode ist unverändert. Meldungen an die Handys erscheinen in der Zeitleiste, sobald ein Benachrichtigungsdienst aufgerufen wird.

```bash
script/simulate            # alle Szenarien
script/simulate t16        # eines
script/simulate --list     # die Namen
```

Die Szenarien: `t1` (Winter mit hoher Feuchte), `t14` (Frischluft bei 0 °C), `frost` (−5 °C, endet mit „zu kalt“), `t16` (Bad mit Rückfeuchte), `t3` (Sommer mit feuchter Außenluft). Dazu die Serie `bad5`: fünf Lüftvorgänge im Bad hintereinander, am Ende eine Tabelle mit n pro Stunde, k, r und der empfohlenen Dauer je Vorgang. Sie liegen als Daten in `tests/simulation/scenarios.py` und laufen auch bei `script/test` mit, jeweils mit der erwarteten Endursache.

## Entwicklungs-Konfiguration mit zwei simulierten Räumen

Für den Test in der laufenden Entwicklungsinstanz (`script/develop`):

1. `config/packages/lueftassistent_dev.yaml` legt Regler (`input_number`, `input_boolean`) und darüber Vorlagen-Sensoren mit Geräteklasse und Einheit an, für zwei Räume und die Außenwerte. Die Außensensoren heißen wie die Vorschläge im Haus-Formular.
2. `script/seed-dev-rooms` registriert ein simuliertes Handy, legt das Haus und die Räume „Sim Bad“ (mit Fensterkontakt) und „Sim Büro“ (ohne) über die Formulare der Integration an. Es ist wiederholbar.
3. Danach lassen sich Temperatur, Feuchte, Außenwerte und das Fenster im Dashboard mit den Reglern verstellen.

`config/configuration.yaml` bekommt dafür nur eine Zeile (`packages`).

## Bekannte Probleme

- Ein Raum ohne Fensterkontakt wartet bis zur Bestätigung („Fenster ist zu“ oder Schalter aus). Die Ende-Meldung hat dafür die Aktion „Fenster ist zu“, zusätzlich gibt es eine Erinnerung nach der maximalen Öffnungsdauer.
- Kein Handy in der Hauseinrichtung oder kein passender Benachrichtigungsdienst der Companion-App: Dann gehen keine Meldungen raus und im Log steht eine Warnung. Das Lüften selbst läuft unverändert weiter.
- Meldet ein Raum nach dem Start keinen einzigen Messwert (alle Sensoren fehlen oder sind nicht verfügbar), gilt er nach einer Minute als „fertig“. Das folgt dem Konzept (fehlende Werte werden übersprungen).
- Anlegen oder Löschen eines Raums lädt die Integration neu. Laufende Vorgänge anderer Räume kommen aus dem Speicher zurück und werden als „fortgesetzt“ markiert.
- Es gibt noch keine Prüfung in einem laufenden Home Assistant mit echten Sensoren. Alles ist bisher nur mit automatischen Tests geprüft.

## Nächster Schritt

Test in der Entwicklungsinstanz mit den zwei Räumen, dann Etappe 4b (Import und Export). Eine weitere Beta wird erst veröffentlicht, wenn alle gesammelten Korrekturen drin sind und es ausdrücklich freigegeben ist; der Release-Pull-Request bleibt bis dahin offen.

- **Entwurf – Modelle und Ziele** (Pull Request offen, nur Konzept): Kapitel 17 trennt das Modell (sagt den Luftwechsel voraus) vom Ziel (trocken, ausgewogen, sparsam) und beschreibt drei Modellkandidaten mit automatischer Auswahl je Raum. Dazu ein eigenständiges Skript `script/auswertung/modelle_vergleichen.py`, das die Modelle auf einem JSONL-Export vergleicht. Die Integration ist unverändert.
