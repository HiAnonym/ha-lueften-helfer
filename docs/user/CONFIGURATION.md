# Einstellungen des Lüftassistenten

Diese Seite listet alle Einstellungen, die Voreinstellungen je Raumtyp, die Aktion zum Exportieren und die Datenaktualisierung. Installation und Einrichtung stehen in [`GETTING_STARTED.md`](GETTING_STARTED.md).

## Haus

Einmal je Installation. Ändern: **Einstellungen** > **Geräte & Dienste** > **Lüftassistent** > **Konfigurieren** > **Haus-Einstellungen**.

| Feld                                     | Pflicht | Voreinstellung | Beschreibung                                                                                           |
| ---------------------------------------- | ------- | -------------- | ------------------------------------------------------------------------------------------------------ |
| **Außentemperatur**                      | nein    | –              | Sensor für die Temperatur draußen                                                                      |
| **Absolute Außenfeuchte (g/m³)**         | nein    | –              | Sensor für die absolute Luftfeuchte draußen                                                            |
| **Relative Außenfeuchte**                | nein    | –              | Ersatz, wenn die absolute Feuchte fehlt. Sie wird dann aus Temperatur und relativer Feuchte berechnet. |
| **Wetter**                               | nein    | –              | Wetter-Entität für Wind, Böen, Windrichtung, Bewölkung und Zustand                                     |
| **Zone**                                 | ja      | –              | Die Zone, die als zu Hause gilt                                                                        |
| **Handys**                               | ja      | –              | Geräte der Integration Mobile App, die Meldungen bekommen. Mindestens eines.                           |
| **Heizgrenze (°C)**                      | ja      | 15 °C          | Unterhalb dieser Außentemperatur ist ein offenes Fenster ein Problem                                   |
| **Lesbare Kopie des Protokolls anlegen** | ja      | an             | Hängt jeden Vorgang an `lueftassistent/protokoll.jsonl` im Konfigurationsordner an                     |
| **Öffnungen ohne Start aufzeichnen**     | ja      | an             | Protokolliert, wenn ein Fenster mit Kontakt geöffnet wird und niemand das Lüften gestartet hat         |
| **Mindestöffnungszeit**                  | ja      | 1 min          | Eine kürzere Öffnung ist eine Kurzöffnung und zählt nicht als Lüften                                   |
| **Pufferzeit vor dem Start**             | ja      | 30 s           | Startest du innerhalb dieser Zeit nach dem Öffnen, beginnt der Vorgang beim Öffnen                     |

Fehlen die Außenwerte, lüftet der Assistent bis zur Maximaldauer, und die Hinweise „Außenluft zu feucht“ und „draußen wärmer“ entfallen.

### Öffnungen ohne Start

In Räumen mit Fensterkontakt zeichnet der Assistent auch Öffnungen auf, bei denen niemand das Lüften gestartet hat. Sie stehen getrennt von den gestarteten Vorgängen im Sensor **Lüftvorgänge ohne Start** und verändern weder Kalender noch Wärmeverlust. In der lesbaren Kopie und im Export erkennst du sie am Feld `art`: `gestartet`, `beobachtet` (ohne Start) oder `kurz` (unter der Mindestöffnungszeit). Meldungen gibt es dafür keine, der Fensterwächter warnt wie bisher.

Der Raum kann auch aus diesen Öffnungen lernen, wie schnell sich seine Luft austauscht. Er rechnet dafür immer doppelt: einmal nur mit den gestarteten Vorgängen, einmal zusätzlich mit den Öffnungen ohne Start. Der Schalter **Aus Öffnungen ohne Start lernen** am Raum-Gerät legt fest, welcher Wert die empfohlene Dauer bestimmt. Du kannst jederzeit umschalten, beide Werte lernen weiter. Nach dem Einrichten ist er an. Ist **Öffnungen ohne Start aufzeichnen** abgeschaltet, kommen keine neuen Öffnungen zum Lernen dazu, schon aufgezeichnete zählen weiter.

Eine Öffnung zählt halb so viel wie ein gestarteter Vorgang. Sie lehrt nur, wenn sie mindestens 3 Minuten und höchstens die Maximaldauer des Raums gedauert hat und die Feuchte dabei messbar gesunken ist. Kurzöffnungen lehren nie. Schalte das Lernen für einen Raum aus, wenn das Fenster dort oft nur gekippt ist: Der Kontakt erkennt keinen Unterschied, und gekippt tauscht sich die Luft viel langsamer aus.

## Raum

Jeder Raum ist ein Unter-Eintrag. Anlegen und Bearbeiten sind in [`GETTING_STARTED.md`](GETTING_STARTED.md#einen-raum-einrichten) beschrieben.

| Feld                                  | Pflicht | Beschreibung                                                                                                     |
| ------------------------------------- | ------- | ---------------------------------------------------------------------------------------------------------------- |
| **Bereich**                           | ja      | Genau ein Bereich je Raum, jeder Bereich nur einmal                                                              |
| **Raumtyp**                           | ja      | Belegt die Zielwerte vor                                                                                         |
| **Name**                              | nein    | Voreinstellung: Name des Bereichs. Muss unter den Räumen eindeutig sein (Groß- und Kleinschreibung zählt nicht). |
| **Fensterkontakte**                   | nein    | Kein oder mehrere Binärsensoren. „Offen“ heißt: mindestens einer ist offen.                                      |
| **Temperatur**, **Feuchte**           | ja      | Sensoren des Raums                                                                                               |
| **VOC**, **PM2.5**, **PM10**, **CO₂** | nein    | Ohne Sensor ohne Wirkung                                                                                         |
| **Thermostat**                        | nein    | Wird bisher nur im Protokoll festgehalten                                                                        |
| **Raumvolumen (m³)**                  | nein    | Für den Wärmeverlust. Bei 0 oder leer entfällt die Berechnung.                                                   |

### Zielwerte

| Feld                             | Bedeutung                                                                                                                                                        |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Untere Temperaturgrenze (°C)** | Wird der Raum kälter, endet das Lüften („zu kalt“)                                                                                                               |
| **Obere Temperaturgrenze (°C)**  | Zählt nur, solange es draußen kühler ist als drinnen. Muss über der unteren Grenze liegen.                                                                       |
| **Maximale Feuchte (%)**         | Zählt nur, solange Lüften die Feuchte noch senken kann (innen absolut feuchter als außen plus 0,5 g/m³). Die Grenze ist um die Rückfeuchte des Raums verschärft. |
| **Maximales CO₂ (ppm)**          | Ohne CO₂-Sensor ohne Wirkung                                                                                                                                     |
| **Maximales VOC**                | Einheit wie der Sensor sie meldet (Sensirion-Index)                                                                                                              |
| **Maximales PM2.5 (µg/m³)**      | Ohne Sensor ohne Wirkung                                                                                                                                         |
| **Maximales PM10 (µg/m³)**       | Ohne Sensor ohne Wirkung                                                                                                                                         |
| **Maximaldauer (min)**           | Obergrenze für das Lüften und für die empfohlene Dauer                                                                                                           |
| **Maximale Öffnungsdauer (min)** | Länger offene Fenster lösen bei Kälte draußen einen Alarm aus                                                                                                    |
| **Alarm-Mindesttemperatur (°C)** | Ein offenes Fenster unter dieser Raumtemperatur löst Alarm aus                                                                                                   |
| **Nachbeobachtung (min)**        | Wie lange der Raum nach dem Schließen beobachtet wird. Voreinstellung 30 Minuten.                                                                                |
| **Countdown-Benachrichtigung**   | Zeigt die Restzeit als Countdown mit Fortschrittsbalken auf dem Handy, still einmal pro Minute aktualisiert. Voreinstellung an.                                  |

### Voreinstellungen je Raumtyp

| Raumtyp       | Untere Grenze | Obere Grenze | Feuchte max | CO₂ max  | Alarm-Mindesttemp. | Max. Öffnung | Rückfeuchte (Start) |
| ------------- | ------------- | ------------ | ----------- | -------- | ------------------ | ------------ | ------------------- |
| Wohnzimmer    | 19 °C         | 24 °C        | 55 %        | 800 ppm  | 17 °C              | 15 min       | 0                   |
| Schlafzimmer  | 16 °C         | 20 °C        | 55 %        | 700 ppm  | 15 °C              | 15 min       | 0                   |
| Kinderzimmer  | 19 °C         | 23 °C        | 55 %        | 700 ppm  | 17 °C              | 10 min       | 0                   |
| Arbeitszimmer | 19 °C         | 24 °C        | 55 %        | 800 ppm  | 17 °C              | 15 min       | 0                   |
| Küche         | 17 °C         | 25 °C        | 60 %        | 1000 ppm | 16 °C              | 20 min       | 0,1                 |
| Bad           | 20 °C         | 26 °C        | 65 %        | 1000 ppm | 18 °C              | 15 min       | 0,3                 |
| Sonstiges     | 19 °C         | 24 °C        | 55 %        | 800 ppm  | 16 °C              | 15 min       | 0                   |

Für alle Raumtypen gelten VOC max 150, PM2.5 max 15 µg/m³, PM10 max 45 µg/m³ und eine Maximaldauer von 30 Minuten.

Der Rückfeuchte-Startwert ist keine Einstellung. Er ist der Ausgangspunkt fürs Lernen: der Anteil der beim Lüften entfernten Feuchte, der nach dem Schließen zurückkommt.

## Wie die Daten aktualisiert werden

Die Integration fragt nichts im Netz ab. Sie liest die Zustände der Sensoren in Home Assistant und wertet sie bei jeder Änderung aus, spätestens alle 30 Sekunden während eines Lüftvorgangs. Ein laufender Vorgang übersteht einen Neustart und das Neuladen der Integration, ebenso die Nachbeobachtung, das Protokoll und die Lernwerte. Änderungen an den Zielwerten wirken sofort, ohne einen laufenden Vorgang zu stören.

## Aktionen

### `lueftassistent.export`

Schreibt das Protokoll als Datei nach `/config/lueftassistent/export/`. Nur für Administratoren. Die Antwort nennt Pfad und Anzahl der Einträge. Kann die Datei nicht geschrieben werden, bricht die Aktion mit einer übersetzten Fehlermeldung ab.

| Feld       | Pflicht | Beschreibung                                                                                                                                                  |
| ---------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Raum**   | nein    | Nur dieser Raum, mit Namen. Leer für alle Räume, auch gelöschte.                                                                                              |
| **Von**    | nein    | Nur Vorgänge, die zu oder nach diesem Zeitpunkt begannen                                                                                                      |
| **Bis**    | nein    | Nur Vorgänge, die zu oder vor diesem Zeitpunkt begannen                                                                                                       |
| **Format** | nein    | `csv` (Voreinstellung; Semikolon, Dezimalkomma, UTF-8 mit BOM, Zeiten in Ortszeit ohne Mikrosekunden, für Excel) oder `jsonl` (lässt sich wieder importieren) |

```yaml
action: lueftassistent.export
data:
  room: Bad
  format: csv
```

## Ereignis

Jeder Lüftvorgang löst das Ereignis `lueftassistent_protokoll` aus. Es enthält den Protokolleintrag, zum Beispiel `raum`, `grund` (`done`, `cold`, `timeout` oder `closed`) und `dauer_s`. Ein Beispiel steht in [`EXAMPLES.md`](EXAMPLES.md).

## Reparaturhinweise

Unter **Einstellungen** > **System** > **Reparaturen** erscheinen diese Hinweise. Alle verschwinden von selbst, sobald die Ursache behoben ist, und die Wartezeit von einer Stunde übersteht einen Neustart.

| Hinweis                                         | Wann                                                                                                     | Was tun                                                               |
| ----------------------------------------------- | -------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| **Fensterkontakt nicht verfügbar**              | Ein Fensterkontakt ist seit über einer Stunde nicht verfügbar                                            | Batterie, Funkverbindung oder Einrichtung des Kontakts prüfen         |
| **Sensor eines Raums fehlt**                    | Ein Raumsensor (Temperatur, Feuchte, VOC, PM2.5, PM10, CO₂) existiert seit über einer Stunde nicht mehr  | Im Raum (**Raum bearbeiten**) den richtigen Sensor wählen             |
| **Außensensor fehlt**                           | Ein Außensensor (Temperatur, absolute oder relative Feuchte) existiert seit über einer Stunde nicht mehr | In den Haus-Einstellungen den richtigen Sensor wählen                 |
| **Handy kann nicht mehr benachrichtigt werden** | Ein eingetragenes Handy hat seit über einer Stunde kein Gerät oder keinen Benachrichtigungsdienst        | Companion App prüfen oder das Handy aus den Haus-Einstellungen nehmen |

„Nicht verfügbar“ allein zählt bei Sensoren und Handys nicht, nur „gibt es nicht mehr“ (gelöscht oder umbenannt). Für Wetter, Zone und Thermostat gibt es keine Hinweise.

## Entitäten im Detail

Die Entitäten und ihre Bedeutung stehen in [`GETTING_STARTED.md`](GETTING_STARTED.md#was-jede-entität-bedeutet). Entitäten, die du nicht brauchst, lassen sich unter **Einstellungen** > **Geräte & Dienste** > **Entitäten** deaktivieren.

## Bekannte Einschränkungen

- Ein Raum ohne Fensterkontakt wartet bis zur Bestätigung („Fenster ist zu“ oder Schalter aus). Nach der maximalen Öffnungsdauer gibt es dafür einmal eine Erinnerung, nach 6 Stunden ohne Bestätigung endet der Vorgang ohne Protokoll.
- Mit Fensterkontakt endet das Warten aufs Schließen nach 4 Stunden ohne Protokoll.
- Ohne Handy in der Hauseinrichtung oder ohne passenden Benachrichtigungsdienst gehen keine Meldungen raus. Das Lüften läuft trotzdem.
- Der Wärmeverlust ist nur die Luftwärme und im Bad zu niedrig, weil nasse Flächen nachdampfen.
- Die Heizung wird nicht gesteuert. Das Thermostat erscheint nur im Protokoll.
- Es gibt nur eine Hauseinrichtung je Home Assistant. Ein Raum ist genau ein Bereich, jeder Bereich nur ein Raum.
- Meldungen erreichen nur Handys mit der Companion App (Dienste `notify.mobile_app_*`), die in der Hauseinrichtung ausgewählt sind.
- Die gelernte Dauer braucht 3 gültige Vorgänge je Raum (mit eingeschaltetem Lernen zählen auch Öffnungen ohne Start), bis dahin gilt die Faustregel.
- Die Protokollkopie und die Exporte liegen im Konfigurationsordner.
- Es gibt keine Steuerung von Fenstern oder Lüftern.
