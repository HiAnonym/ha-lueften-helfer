# Erste Schritte mit dem Lüftassistenten

Diese Anleitung ist auf Deutsch, weil nur ich und meine Familie sie lesen. Sie führt durch Installation, Einrichtung, Bedienung, Fehlersuche und Entfernen. Alle Einstellungen im Einzelnen stehen in [`CONFIGURATION.md`](CONFIGURATION.md), Beispiele für Dashboard, Skript und Automationen in [`EXAMPLES.md`](EXAMPLES.md).

## Voraussetzungen

- Home Assistant 2026.12.0 oder neuer. Der Marketplace ist dort eingebaut.
- Die Home Assistant Companion App auf den Handys, die Meldungen bekommen sollen.
- Je Raum ein Temperatur- und ein Feuchtesensor. VOC-, Feinstaub- und CO₂-Sensoren, Fensterkontakte und ein Thermostat sind optional.
- Optional ein Außentemperatur- und ein Außenfeuchtesensor sowie eine Wetter-Entität. Ohne Außenwerte lüftet der Assistent immer bis zur Maximaldauer.
- Bereiche in Home Assistant, am besten mit zugeordneten Geräten. Ein Raum besteht aus genau einem Bereich, und die Sensoren werden daraus vorgeschlagen.

## Installation über den Marketplace

1. In Home Assistant **Einstellungen** > **Marketplace** öffnen, oben rechts das Menü wählen und **Benutzerdefinierte Repositories** wählen.
2. Die Adresse `https://github.com/HiAnonym/ha-lueften-helfer` eintragen und als Typ **Integration** wählen. Statt von Hand lässt sich auch dieser Link nutzen: [Repository im Marketplace öffnen](https://my.home-assistant.io/redirect/marketplace_repository/?owner=HiAnonym&repository=ha-lueften-helfer&category=integration).
3. Den Eintrag **Lüftassistent** öffnen und **Pre-release** einschalten, bevor du etwas herunterlädst.
4. Prüfen, dass als Version ein Release wie `v0.3.1-beta.1` steht und kein Commit mit einem Hash wie `54a7f57`.
5. **Herunterladen** wählen und Home Assistant neu starten.

> [!IMPORTANT]
> Solange es nur Beta-Versionen gibt, ist der Schalter **Pre-release** Pflicht. Betas sind GitHub-Pre-Releases. Ohne den Schalter bietet der Marketplace den letzten Commit an, und die Installation scheitert. Steht dort ein Commit, schalte **Pre-release** ein und wähle die Version neu.

Für ein Update gilt dasselbe: den Eintrag öffnen, **Pre-release** prüfen, die neue Version herunterladen und neu starten.

### Von Hand installieren

1. `lueftassistent.zip` aus dem [neuesten Release](https://github.com/HiAnonym/ha-lueften-helfer/releases) laden.
2. Den Inhalt in einen neuen Ordner `custom_components/lueftassistent/` im Konfigurationsordner von Home Assistant entpacken. Die Dateien liegen direkt im Stamm des Archivs.
3. Home Assistant neu starten.

## Das Haus einrichten

Das Haus wird einmal eingerichtet. Danach kommt jeder Raum als eigener Unter-Eintrag dazu.

1. **Einstellungen** > **Geräte & Dienste** > **Integration hinzufügen** wählen und nach „Lüftassistent“ suchen. Oder diesen Link nutzen: [Integration einrichten](https://my.home-assistant.io/redirect/config_flow_start/?domain=lueftassistent).
2. Die Angaben für das Haus machen:

   | Feld                                     | Pflicht | Was es bedeutet                                                                                                                      |
   | ---------------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------ |
   | **Außentemperatur**                      | nein    | Sensor für die Temperatur draußen                                                                                                    |
   | **Absolute Außenfeuchte (g/m³)**         | nein    | Sensor für die absolute Luftfeuchte draußen                                                                                          |
   | **Relative Außenfeuchte**                | nein    | Ersatz, wenn es keinen absoluten Sensor gibt. Die absolute Feuchte wird dann aus Temperatur und relativer Feuchte berechnet.         |
   | **Wetter**                               | nein    | Wetter-Entität für Wind, Böen, Windrichtung, Bewölkung und Zustand. Wird bisher nur im Protokoll festgehalten.                       |
   | **Zone**                                 | ja      | Die Zone, die als „zu Hause“ gilt. Verlassen alle Personen sie, warnt der Assistent vor offenen Fenstern.                            |
   | **Handys**                               | ja      | Geräte der Integration Mobile App, die Meldungen bekommen                                                                            |
   | **Heizgrenze (°C)**                      | ja      | Unterhalb dieser Außentemperatur ist ein offenes Fenster ein Problem. Voreinstellung 15 °C.                                          |
   | **Lesbare Kopie des Protokolls anlegen** | ja      | Hängt jeden Vorgang als Zeile an `lueftassistent/protokoll.jsonl` im Konfigurationsordner an. Ein Schreibfehler bleibt eine Warnung. |

   Vorschläge sind nur vorbelegt, wenn die Entität existiert.

3. Mit **Absenden** abschließen.

Das Haus später ändern: **Einstellungen** > **Geräte & Dienste** > **Lüftassistent** > **Konfigurieren** > **Haus-Einstellungen**.

## Einen Raum einrichten

1. **Einstellungen** > **Geräte & Dienste** > **Lüftassistent** öffnen und **Raum hinzufügen** wählen.
2. Der Dialog hat vier Seiten:
   1. **Bereich** wählen. Ein Raum besteht aus genau einem Bereich und heißt wie dieser. Jeder Bereich kann nur einmal ein Raum sein.
   2. **Raumtyp** prüfen. Er wird aus dem Bereichsnamen vorgeschlagen („Bad“ ergibt Bad, „Küche“ ergibt Küche, alles andere Sonstiges). Der Typ füllt die Zielwerte vor. Wer will, gibt einen abweichenden **Namen** an; er gilt in Meldungen, Protokoll und Reparaturhinweisen.
   3. **Sensoren** prüfen. Sie sind aus dem Bereich vorausgefüllt: Ein Sensor gehört dazu, wenn er selbst oder sein Gerät im Bereich liegt. Temperatur und Feuchte sind Pflicht. Alle Fensterkontakte des Bereichs (Geräteklasse Fenster, Tür oder Öffnung) werden vorgeschlagen. Ohne Fensterkontakt arbeitet der Raum im Betrieb ohne Kontakt (siehe unten). Mit dem **Raumvolumen (m³)** wird der Wärmeverlust berechnet; bei 0 entfällt er.
   4. **Zielwerte** prüfen und anpassen. Die Voreinstellungen stehen in [`CONFIGURATION.md`](CONFIGURATION.md).
3. Mit **Absenden** abschließen. Das Gerät „Lüftung“ des Raums erscheint mit allen Entitäten.

Einen Raum ändern oder löschen: in der Liste der Räume neben dem Raum das Menü öffnen und **Raum bearbeiten** oder **Löschen** wählen. Anlegen oder Löschen eines Raums lädt die Integration neu; Vorgänge in anderen Räumen laufen danach weiter.

## Was jede Entität bedeutet

Jeder Raum hat ein Gerät namens „Lüftung“. Der Bereich steht in der Entitäts-ID davor, etwa `sensor.bad_lueftung_status`. Die genauen IDs zeigt **Einstellungen** > **Geräte & Dienste** > **Entitäten**.

| Entität                             | Art               | Bedeutung                                                                                                                                                                                                             |
| ----------------------------------- | ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Lüften**                          | Schalter          | An heißt: Ein Lüftvorgang läuft. Aus dem Dashboard per Doppeltipp bedienen. Ohne Fensterkontakt gilt er zugleich als Fensterstatus und bleibt an, bis du das Schließen bestätigst.                                    |
| **Status**                          | Sensor            | Ruhe, Wartet auf Fenster, Lüftet, Wartet aufs Schließen oder Nachbeobachtung. Attribute: **Wartet noch auf** (welche Werte noch zu hoch sind), **Endgrund**, **Hinweise**, **Frischluft-Lüften**.                     |
| **Fertig um**                       | Sensor            | Voraussichtliches Ende des Lüftens. Leer, wenn nicht gelüftet wird oder das Ende unbekannt ist.                                                                                                                       |
| **Restzeit**                        | Sensor            | Dasselbe in Minuten, ein einfacher Countdown. Läuft die empfohlene Dauer ab, bevor die Werte gut sind, ist sie unbekannt.                                                                                             |
| **Empfohlene Dauer**                | Sensor            | Wie lange es bei dem Wetter jetzt dauern dürfte. Auch in Ruhe verfügbar.                                                                                                                                              |
| **Fenster offen**                   | Binärsensor       | An, wenn mindestens ein Fensterkontakt offen ist. Ohne Kontakt: der Zustand des Schalters. „Unbekannt“, wenn ein Kontakt nicht verfügbar ist.                                                                         |
| **Fenster ist zu**                  | Knopf             | Nur in Räumen ohne Fensterkontakt. Bestätigt, dass das Fenster zu ist.                                                                                                                                                |
| **Wärmeverlust letzter Vorgang**    | Sensor (kWh)      | Geschätzter Verlust der Luftwärme beim letzten Vorgang. Nur mit Raumvolumen.                                                                                                                                          |
| **Wärmeverlust gesamt**             | Sensor (kWh)      | Summe aller Vorgänge. Läuft weiter, auch wenn alte Protokolleinträge herausfallen.                                                                                                                                    |
| **Lüftvorgänge**                    | Sensor            | Anzahl der protokollierten Vorgänge (Diagnose)                                                                                                                                                                        |
| **Lüftvorgänge ohne Start**         | Sensor            | Nur in Räumen mit Fensterkontakt. Anzahl der Öffnungen, bei denen niemand das Lüften gestartet hat (Diagnose). Kurzöffnungen und die Daten der letzten Öffnung stehen in den Attributen.                              |
| **Letzter Lüftvorgang**             | Sensor            | Zeitpunkt des letzten Vorgangs, die Kerndaten stehen in den Attributen                                                                                                                                                |
| **Lüftvorgänge**                    | Kalender          | Jeder Vorgang als Termin von Start bis Ende, die Kerndaten in der Beschreibung                                                                                                                                        |
| **Luftwechselrate (gelernt)**       | Sensor (Diagnose) | Erwartete Rate bei den aktuellen Temperaturen. Das gelernte k steht als Attribut, mit Fensterkontakt auch getrennt für gestartete Vorgänge und mit Öffnungen ohne Start.                                              |
| **Rückfeuchte-Anteil (gelernt)**    | Sensor (Diagnose) | Anteil der beim Lüften entfernten Feuchte, der nach dem Schließen zurückkommt (im Bad durch nasse Fliesen und Handtücher).                                                                                            |
| **Aus Öffnungen ohne Start lernen** | Schalter          | Nur in Räumen mit Fensterkontakt. An heißt: Auch Öffnungen, bei denen niemand das Lüften gestartet hat, bestimmen die empfohlene Dauer mit. Mehr dazu in [`CONFIGURATION.md`](CONFIGURATION.md#öffnungen-ohne-start). |
| **Lernwerte zurücksetzen**          | Knopf             | Setzt die gelernten Werte auf die Startwerte zurück. Das Protokoll bleibt.                                                                                                                                            |

Dazu kommt ein Gerät für das Haus, benannt wie der Eintrag. Die Raum-Geräte hängen daran („Verbunden über“). Am Haus-Gerät gibt es den Knopf **Protokoll exportieren**.

## Bedienung für die Familie

1. **Lüften starten:** Im Dashboard den Schalter **Lüften** des Raums einschalten, bei der Beispielkarte per Doppeltipp auf das Fenster-Symbol ([`EXAMPLES.md`](EXAMPLES.md)).
2. **Fenster öffnen.** Hat der Raum einen Fensterkontakt, wartet der Assistent bis zu 2 Minuten darauf. Wird kein Fenster geöffnet, bricht er mit einer Meldung ab. Das zählt nicht ins Protokoll.
3. **Lüften lassen.** Aufs Handy kommt ein Countdown mit Stoppuhr und Fortschrittsbalken, der sich einmal pro Minute still aktualisiert. Wischst du ihn weg, kommt er sofort wieder, solange gelüftet wird. Ist die geschätzte Zeit um und die Luft noch nicht gut, steht der Balken auf voll und der Text sagt „Dauert noch“. Am Ende verschwindet der Countdown. Der Assistent beendet das Lüften, sobald:
   - alle Werte im Zielbereich sind („Lüften fertig“, Fenster kann zu),
   - der Raum zu kalt wird („Fenster schließen“),
   - die Maximaldauer erreicht ist („Lüftdauer erreicht“),
   - bei Frischluft-Lüften die empfohlene Dauer um ist. Das gilt, wenn die Werte schon beim Start gut waren. Es geht dann nur darum, die Raumluft einmal auszutauschen.
4. **Fenster schließen.** Mit Fensterkontakt erkennt der Assistent das selbst. Ohne Kontakt tippst du in der Meldung auf **Fenster ist zu**, drückst den Knopf **Fenster ist zu** oder schaltest den Schalter aus.
5. **Nachbeobachtung.** Danach beobachtet der Assistent 30 Minuten lang, wie die Feuchte wieder steigt. Das ist die Grundlage fürs Lernen. Öffnest du das Fenster währenddessen wieder, endet die Beobachtung früher.

Das Lüften abbrechen: den Schalter ausschalten. Mit Fensterkontakt und noch offenem Fenster übernimmt der Fensterwächter.

**Wer bekommt die Meldungen?** Wer den Schalter einschaltet, bekommt die Meldungen auf seine Handys. Klappt die Zuordnung nicht, etwa weil eine Automation gestartet hat, bekommen sie alle Handys aus der Hauseinrichtung. Alarme gehen immer an alle.

### Der Fensterwächter

Solange nicht gelüftet wird, bewacht der Assistent die Fenster mit Kontakt und warnt alle Handys:

- Ein Fenster ist länger als die maximale Öffnungsdauer offen und es ist draußen kälter als die Heizgrenze (oder es gibt keinen Außenwert).
- Der Raum kühlt unter die Alarm-Mindesttemperatur aus, während das Fenster offen ist.
- Alle haben die Zone verlassen, aber ein Fenster ist noch offen.
- Ohne Kontakt gibt es einmal eine Erinnerung, wenn das Schließen nach dem Lüften nicht bestätigt wurde.

Der Wächter übernimmt, sobald kein Lüftvorgang mehr läuft. Die Öffnungsdauer zählt ab dieser Übernahme.

### Betrieb ohne Fensterkontakt

Ohne Kontakt ist der Schalter der Fensterstatus. Ein Doppeltipp während des Lüftens bedeutet „Fenster ist zu“. Weil der Zustand des Fensters unbekannt ist, gibt es im Ruhezustand keinen Kälte-Alarm.

### Der Assistent lernt

Jeder Raum lernt aus seinen Vorgängen zwei Werte: wie schnell sich die Luft austauscht und wie viel Feuchte nach dem Schließen zurückkommt. In Räumen mit Fensterkontakt lehren auch Öffnungen ohne Start den Luftaustausch, wenn der Schalter **Aus Öffnungen ohne Start lernen** an ist. Bis es drei gültige Vorgänge gibt, gilt die Faustregel „5 Minuten plus 1 Minute je Grad Außentemperatur“, mindestens 1 Minute, höchstens die Maximaldauer. Ohne Außentemperatur gilt die Maximaldauer. Danach rechnet der Assistent mit den gelernten Werten. Vorgänge, die unterbrochen oder nach einem Neustart fortgesetzt wurden, zählen nicht oder nur eingeschränkt.

## Fehlersuche

### Der Marketplace bietet nur einen Commit an

**Pre-release** ist aus. Schalte es im Eintrag ein und wähle die Version neu.

### Keine Meldungen auf dem Handy

- Das Handy muss unter **Handys** in den Haus-Einstellungen stehen und die Companion App einen Benachrichtigungsdienst anbieten. Sonst steht eine Warnung im Protokoll von Home Assistant, und das Lüften läuft trotzdem.
- Starte einen Test aus dem Dashboard und prüfe, ob der Dienst `notify.mobile_app_<Handy>` funktioniert (**Entwicklerwerkzeuge** > **Aktionen**).

### Es passiert nichts nach dem Einschalten

Mit Fensterkontakt wartet der Assistent 2 Minuten auf ein geöffnetes Fenster und bricht dann ab. Öffne das Fenster, oder prüfe, ob der Kontakt „Fenster offen“ anzeigt.

### Die gelernten Werte bleiben leer

Ein Vorgang zählt nur, wenn er nicht nach einem Neustart fortgesetzt wurde, der Luftaustausch messbar war und der Unterschied zwischen innen und außen mindestens 2 K betrug. Für die Rückfeuchte muss außerdem die Nachbeobachtung mindestens 20 Minuten ungestört gelaufen sein. Öffnungen ohne Start zählen nur für den Luftaustausch und nur unter den Bedingungen aus [`CONFIGURATION.md`](CONFIGURATION.md#öffnungen-ohne-start). Bis 3 gültige Vorgänge da sind, gilt die Faustregel.

### „Fenster offen“ zeigt „unbekannt“

Ein Fensterkontakt ist nicht verfügbar, zum Beispiel wegen einer leeren Batterie. Nach über einer Stunde erscheint ein Reparaturhinweis „Fensterkontakt nicht verfügbar“. Er verschwindet von selbst, sobald der Kontakt wieder da ist.

### Ein Reparaturhinweis meldet einen fehlenden Sensor oder ein Handy

Gibt es einen eingetragenen Raum- oder Außensensor seit über einer Stunde gar nicht mehr (gelöscht oder umbenannt), oder hat ein eingetragenes Handy seit über einer Stunde keinen Benachrichtigungsdienst, erscheint unter **Einstellungen** > **System** > **Reparaturen** ein Hinweis. Wähle im Raum (**Raum bearbeiten**) oder in den Haus-Einstellungen (**Konfigurieren**) den richtigen Sensor, oder prüfe die Companion App auf dem Handy. Der Hinweis verschwindet von selbst.

### Das Lüften endet nach etwa einer Minute, ohne dass es gut ist

Meldet ein Raum keinen einzigen Messwert (alle Sensoren fehlen oder sind nicht verfügbar), gilt er nach einer Minute als fertig. Prüfe Temperatur- und Feuchtesensor des Raums.

### Das Lüften dauert immer bis zur Maximaldauer

Ohne Außentemperatur kennt der Assistent keine Faustregel und nimmt die Maximaldauer. Trage in den Haus-Einstellungen einen Außensensor ein.

### Die Entitäts-IDs sind doppelt oder komisch

Das Gerät heißt „Lüftung“ und Home Assistant setzt den Bereich vor die ID. Räume aus einer älteren Version behalten ihre alten IDs, bis du sie in den Entitätseinstellungen neu erzeugen lässt.

### Diagnose und Protokoll ansehen

- **Diagnose:** **Einstellungen** > **Geräte & Dienste** > **Lüftassistent** > Menü mit den drei Punkten > **Diagnose herunterladen**. Sie enthält die Einstellungen, die Lernwerte, die letzten 50 Einträge und die letzten 50 Öffnungen ohne Start.
- **Ausführliches Protokoll von Home Assistant:** In `configuration.yaml` einfügen und neu laden:

  ```yaml
  logger:
    default: info
    logs:
      custom_components.lueftassistent: debug
  ```

- **Logbuch:** Jeder Lüftvorgang steht dort, etwa „Bad: 9 min gelüftet – fertig · Feuchte 82 → 64 % · ≈ 0,06 kWh“.

## Protokoll sichern, exportieren, importieren

- Das Protokoll liegt im Speicher der Integration unter `/config/.storage` und ist damit Teil jeder Home-Assistant-Sicherung. Je Raum bleiben höchstens 1000 Einträge, dazu in einer eigenen Liste je 500 Öffnungen ohne Start und Kurzöffnungen.
- Die Aktion `lueftassistent.export` schreibt das Protokoll als Datei nach `/config/lueftassistent/export/`. Die Aktion ist nur für Administratoren. Raum, Zeitraum und Format (`csv` oder `jsonl`) sind wählbar. Die CSV öffnet sich in Excel mit richtigen Umlauten, Zahlen und Zeiten (Ortszeit ohne Mikrosekunden). Kann die Datei nicht geschrieben werden, etwa weil die Platte voll ist, zeigt Home Assistant eine verständliche Fehlermeldung.
- Der Knopf **Protokoll exportieren** am Gerät des Hauses erstellt die CSV und zeigt eine Benachrichtigung mit Download-Link. Der Link gilt 15 Minuten und verlangt eine Anmeldung.
- Import: **Konfigurieren** > **Protokoll importieren**, Pfad der JSONL-Datei angeben (vorgeschlagen ist die lesbare Kopie `/config/lueftassistent/protokoll.jsonl`) und die Raumnamen den Räumen zuordnen. Das geht mit einem Export dieser Integration und mit dem Protokoll des alten Blueprints. Doppelte Vorgänge werden übersprungen, die Lernwerte des Raums werden sofort neu berechnet.

## Entfernen

1. **Einstellungen** > **Geräte & Dienste** > **Lüftassistent** öffnen.
2. Einzelne Räume über das Menü neben dem Raum löschen, oder den ganzen Eintrag über das Menü mit den drei Punkten > **Löschen**.
3. Wenn die Integration ganz verschwinden soll: im Marketplace den Eintrag **Lüftassistent** öffnen, **Entfernen** wählen und Home Assistant neu starten. Von Hand installiert: den Ordner `custom_components/lueftassistent/` löschen und neu starten.
4. Auf Wunsch den Ordner `lueftassistent/` im Konfigurationsordner löschen. Er enthält die lesbare Protokollkopie und die Exporte. Die Integration löscht ihn nicht selbst.

Was mit den Daten passiert:

- **Raum löschen:** Gerät, Entitäten und Lernwerte des Raums verschwinden. Sein Protokoll bleibt als gelöschter Raum erhalten und steht weiter im Export.
- **Integration löschen:** Das gespeicherte Protokoll bleibt im Speicher von Home Assistant. Wird die Integration später neu eingerichtet, erscheinen die alten Räume im Export als gelöschte Räume.
