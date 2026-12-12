# Stand des Lüftassistenten

Diese Seite sagt in einfachen Worten, wie weit das Projekt ist. Sie wird nach jeder Etappe aktualisiert. Was genau gebaut werden soll, steht in [`konzept.md`](konzept.md).

Stand: nach Etappe 2 (Entitäten). Das Konzept wurde vereinfacht (siehe unten).

## Erledigt

- **Etappe 1 – Grundgerüst** (zusammengeführt): Das Haus wird einmal eingerichtet, jeder Raum ist ein eigener Unter-Eintrag. Räume lassen sich in der Oberfläche anlegen, ändern und löschen. Die Zielwerte kommen aus dem Raumtyp und sind änderbar. Jeder Raum hat ein Gerät mit dem Schalter „Lüften“ und dem Sensor „Fenster offen“.
- **Etappe 2 – Entitäten** (zusammengeführt): Jeder Raum hat jetzt zusätzlich die Sensoren „Status“, „Fertig um“, „Restzeit“ und „Empfohlene Dauer“. Räume ohne Fensterkontakt haben den Knopf „Fenster ist zu“.
  - Die empfohlene Dauer folgt der Faustregel: 5 Minuten plus 1 Minute je Grad Außentemperatur. Fehlt die Außentemperatur oder ist die Anpassung aus, gilt die Maximaldauer. Die Mindest- und Maximaldauer des Raums begrenzen den Wert.
  - Beim Lüften zählt die Restzeit von der empfohlenen Dauer herunter. Gemessene Luftwerte fließen noch nicht ein.

## Neues Konzept

Die Grundversion ist bewusst einfach gehalten, im Mittelpunkt steht, dass jeder Raum seine eigenen Werte lernt. Mindestdauer und der Schalter „Lüftdauer an Außentemperatur anpassen“ entfallen. Die Restzeit ist ein einfacher Countdown. Das Lernmodell hat nur zwei Werte je Raum. Alle Verfeinerungen stehen in der Merkliste (Kapitel 16 im Konzept) und werden erst bei Bedarf gebaut. Begründung: [Entscheidung vom 12.12.](development/decisions/20261212-simple-basic-version-learning-per-room.md).

## Offen

- **Etappe 3 – Lüftlogik:** Zustandsautomat, einfacher Countdown, Benachrichtigungen, Fensterwächter, Wiederaufnahme nach Neustart, Feuchte-Ziel mit Rückfeuchte-Startwert. Mindestdauer und Anpassungs-Schalter werden entfernt.
- **Etappe 4 – Protokoll** (mit Export und Ansicht), **Etappe 5 – Lernmodell** (zwei Werte je Raum), **Etappe 6 – Ausbau nach Merkliste** (einzeln, nur bei Bedarf), **Etappe 7 – Abschluss** (Release, Kurzanleitung zur Installation, Hinweis im README).
- Vorgemerkt für Etappe 3:
  - Ein laufender Lüftvorgang darf weder beim Ändern eines Raums noch beim Neuladen verloren gehen. Der Zustand wird aus dem Speicher wiederhergestellt. Eine Raumänderung soll möglichst nur diesen Raum betreffen.
  - Ist ein Fensterkontakt länger als eine Stunde nicht verfügbar, erscheint ein Reparaturhinweis, weil er sonst ein offenes Fenster verdecken kann.
  - Eine Entwicklungs-Konfiguration mit zwei simulierten Räumen und einem Zeitraffer-Skript.
- Nach Etappe 3: eine Beta-Version, damit sie im echten Home Assistant getestet werden kann. Die Beta wird als GitHub-Pre-Release veröffentlicht und lässt sich über den Marketplace installieren (Anleitung unten). Das Repository bleibt privat und kommt nicht in den Standard-Katalog.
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

- Der Schalter „Lüften“ ist noch ohne Automatik: Er startet nur die Anzeige. Es gibt keine Meldung, keinen automatischen Abschluss und keinen Neustart-Schutz. Auch nach Ablauf der empfohlenen Dauer geht er nicht von selbst aus.
- Wird bei einem Raum mit Fensterkontakt das Fenster mitten im Lüften geschlossen, springt der Status auf „Wartet auf Fenster“ zurück, statt das Lüften zu beenden. Das Ende beim frühen Schließen kommt mit dem Zustandsautomaten in Etappe 3.
- Jede Änderung an einem Raum lädt die ganze Integration neu und setzt dabei einen laufenden Lüftvorgang zurück. Das wird in Etappe 3 behoben.
- Es gibt noch keine Prüfung in einem laufenden Home Assistant mit echten Sensoren. Alles ist bisher nur mit automatischen Tests geprüft.
- Im Code gibt es noch die Mindestdauer und den Anpassungs-Schalter. Das neue Konzept streicht beide; das wird in Etappe 3 umgebaut.

## Nächster Schritt

Freigabe von Etappe 2 abwarten, dann Etappe 3 mit einem Plan beginnen. Die Lüftlogik ist die größte Etappe, deshalb zeige ich erst den Plan.
