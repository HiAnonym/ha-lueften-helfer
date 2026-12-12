# Stand des Lüftassistenten

Diese Seite sagt in einfachen Worten, wie weit das Projekt ist. Sie wird nach jeder Etappe aktualisiert. Was genau gebaut werden soll, steht in [`konzept.md`](konzept.md).

Stand: nach Etappe 2 (Entitäten).

## Erledigt

- **Etappe 1 – Grundgerüst** (zusammengeführt): Das Haus wird einmal eingerichtet, jeder Raum ist ein eigener Unter-Eintrag. Räume lassen sich in der Oberfläche anlegen, ändern und löschen. Die Zielwerte kommen aus dem Raumtyp und sind änderbar. Jeder Raum hat ein Gerät mit dem Schalter „Lüften“ und dem Sensor „Fenster offen“.
- **Etappe 2 – Entitäten** (in Prüfung): Jeder Raum hat jetzt zusätzlich die Sensoren „Status“, „Fertig um“, „Restzeit“ und „Empfohlene Dauer“. Räume ohne Fensterkontakt haben den Knopf „Fenster ist zu“.
  - Die empfohlene Dauer folgt der Faustregel: 5 Minuten plus 1 Minute je Grad Außentemperatur. Fehlt die Außentemperatur oder ist die Anpassung aus, gilt die Maximaldauer. Die Mindest- und Maximaldauer des Raums begrenzen den Wert.
  - Beim Lüften zählt die Restzeit von der empfohlenen Dauer herunter. Gemessene Luftwerte fließen noch nicht ein.

## Offen

- **Etappe 3 – Lüftlogik:** Zustandsautomat, Restzeit-Schätzung aus den Messwerten, Benachrichtigungen, Fensterwächter, Wiederaufnahme nach Neustart.
- **Etappe 4 – Protokoll,** **Etappe 5 – Lernmodell,** **Etappe 6 – Feinschliff,** **Etappe 7 – Veröffentlichung.**
- Vorgemerkt für Etappe 3:
  - Ein laufender Lüftvorgang darf weder beim Ändern eines Raums noch beim Neuladen verloren gehen. Der Zustand wird aus dem Speicher wiederhergestellt. Eine Raumänderung soll möglichst nur diesen Raum betreffen.
  - Ist ein Fensterkontakt länger als eine Stunde nicht verfügbar, erscheint ein Reparaturhinweis, weil er sonst ein offenes Fenster verdecken kann.
  - Eine Entwicklungs-Konfiguration mit zwei simulierten Räumen und einem Zeitraffer-Skript.
- Nach Etappe 3: eine Beta-Version über den Marketplace, damit sie im echten Home Assistant getestet werden kann.
- README und die Anleitungen unter `docs/user/` beschreiben noch die Vorlage. Das folgt in Etappe 7.

## Bekannte Probleme

- Der Schalter „Lüften“ ist noch ohne Automatik: Er startet nur die Anzeige. Es gibt keine Meldung, keinen automatischen Abschluss und keinen Neustart-Schutz. Auch nach Ablauf der empfohlenen Dauer geht er nicht von selbst aus.
- Wird bei einem Raum mit Fensterkontakt das Fenster mitten im Lüften geschlossen, springt der Status auf „Wartet auf Fenster“ zurück, statt das Lüften zu beenden. Das Ende beim frühen Schließen kommt mit dem Zustandsautomaten in Etappe 3.
- Jede Änderung an einem Raum lädt die ganze Integration neu und setzt dabei einen laufenden Lüftvorgang zurück. Das wird in Etappe 3 behoben.
- Es gibt noch keine Prüfung in einem laufenden Home Assistant mit echten Sensoren. Alles ist bisher nur mit automatischen Tests geprüft.
- Die Faustregel erhöht die Dauer auf die Mindestdauer des Raums, wenn die Regel weniger ergäbe. Das Konzept nennt das für die Faustregel nicht ausdrücklich. Es steht aber so im Lernmodell (Kapitel 10.3).

## Nächster Schritt

Freigabe von Etappe 2 abwarten, dann Etappe 3 mit einem Plan beginnen. Die Lüftlogik ist die größte Etappe, deshalb zeige ich erst den Plan.
