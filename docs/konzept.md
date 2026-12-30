# Lüftassistent – Spezifikation

Stand: Dezember 2026.
Dieses Dokument ist vollständig und maßgeblich. Die Integration löst einen bisherigen Automations-Blueprint ab. Liegt er als `docs/lueftueberwachung.yaml` im Repository, dient er nur zum Nachschlagen des bisherigen Verhaltens. Bei Abweichungen gilt dieses Dokument.

## 1. Ziel

Pro Raum:

- Lüften per Doppeltipp im Dashboard starten (Schalter-Entität).
- Luftwerte überwachen, die Restzeit schätzen und melden, wenn das Fenster zu kann.
- Außerhalb des Lüftens Fenster überwachen und bei Problemen alle warnen.
- Jeden Lüftvorgang protokollieren und daraus lernen, wie lange in diesem Raum gelüftet werden muss: einmal lüften soll reichen (kein Nachlüften), bei möglichst wenig Wärmeverlust.

## 2. Grundsätze

- **Lernen statt starrer Regeln, aber einfach anfangen.** Jeder Raum lernt seine eigenen Werte. Raumtyp und Faustregel liefern nur Startwerte, bis genug eigene Daten da sind. Die Grundversion bleibt bewusst einfach; Verfeinerungen stehen in der Merkliste (Kapitel 16). Das Protokoll sammelt trotzdem von Anfang an alle Daten, damit spätere Ausbaustufen rückwirkend daraus lernen können.
- **Optional heißt optional.** Außer Raumtemperatur und Raumfeuchte darf jeder Sensor fehlen oder `unavailable`/`unknown` sein. Fehlende Werte landen als `None` im Protokoll, die Logik fällt auf die nächstbeste Regel zurück. Niemals Exceptions, Fehlerzustand oder abgebrochene Abläufe deswegen.
- Nur lokale Berechnung: Die Integration liest vorhandene Entitäten und stellt eigene bereit. Keine Cloud, kein eigener Gerätezugriff.
- Einrichtung und Änderungen komplett über die Oberfläche (Config Flow und Options Flow), kein YAML.
- Der Zustand übersteht Neustarts und das Neuladen der Integration: laufendes Lüften, Warten aufs Schließen, Nachbeobachtung, Protokoll und Lernwerte.
- Code und Kommentare auf Englisch, Oberflächentexte über `translations/` auf Deutsch und Englisch.

## 3. Konfiguration

### 3.1 Haus (einmal)

| Feld                                         | Pflicht | Vorschlag                                                                                                               |
| -------------------------------------------- | ------- | ----------------------------------------------------------------------------------------------------------------------- |
| Außentemperatur                              | nein    | `sensor.outdoor_temperature`                                                                                            |
| Absolute Außenfeuchte (g/m³)                 | nein    | `sensor.outdoor_absolute_humidity`                                                                                      |
| Relative Außenfeuchte                        | nein    | `sensor.outdoor_humidity` – Ersatz: Fehlt die absolute Feuchte, wird sie aus Temperatur und relativer Feuchte berechnet |
| Wetter-Entität                               | nein    | `weather.home` – liefert Wind, Böen, Windrichtung, Bewölkung, Zustand                                                   |
| Zone                                         | ja      | `zone.home`                                                                                                             |
| Handys (Geräte der Integration `mobile_app`) | ja      | –                                                                                                                       |
| Heizgrenze                                   | ja      | 15 °C                                                                                                                   |
| Öffnungen ohne Start aufzeichnen (8.1)       | ja      | an                                                                                                                      |
| Mindestöffnungszeit (8.1)                    | ja      | 1 min                                                                                                                   |
| Pufferzeit vor dem Start (8.1)               | ja      | 30 s                                                                                                                    |

Vorschläge nur vorbelegen, wenn die Entität existiert.

Architektur: bevorzugt ein Haupteintrag (Haus) mit einem Unter-Eintrag je Raum (Config Subentries). Ist das unpraktisch, ein Eintrag je Raum mit gemeinsamen Einstellungen. Die Wahl im Plan begründen.

### 3.2 Raum

| Feld                                        | Pflicht | Bemerkung                                                                                                                              |
| ------------------------------------------- | ------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| Bereich (Area)                              | ja      | Ein Raum besteht aus genau einem Bereich; jeder Bereich kann nur einmal Raum sein. Er ordnet den Raum der Etage zu                     |
| Raumtyp                                     | ja      | wird aus dem Bereichsnamen vorgeschlagen („Bad“ → Bad, „Küche“ → Küche, sonst Sonstiges), belegt die Zielwerte vor (3.3)               |
| Name                                        | nein    | Standard: Name des Bereichs. Kann abweichen, muss unter den Räumen eindeutig sein. Gilt in Meldungen, Protokoll und Reparaturhinweisen |
| Fensterkontakte                             | nein    | 0 … n `binary_sensor`; „offen“ = mindestens einer offen. 0 = Betrieb ohne Kontakt (5.4)                                                |
| Temperatur, Feuchte                         | ja      |                                                                                                                                        |
| VOC, PM2.5, PM10, CO₂                       | nein    |                                                                                                                                        |
| Thermostat (`climate`)                      | nein    | nur Protokoll; Heizungspause siehe Merkliste                                                                                           |
| Raumvolumen m³                              | nein    | 0 = keine Wärmeverlust-Berechnung                                                                                                      |
| Zielwerte                                   | ja      | aus Vorlage, änderbar                                                                                                                  |
| Maximaldauer                                | ja      | aus Vorlage                                                                                                                            |
| Max. Öffnungsdauer, Alarm-Mindesttemperatur | ja      | aus Vorlage                                                                                                                            |
| Nachbeobachtung                             | ja      | 30 min                                                                                                                                 |
| Countdown-Benachrichtigung                  | ja      | an                                                                                                                                     |

**Ablauf der Einrichtung** (Unter-Eintrag, vier Seiten):

1. Bereich wählen.
2. Raumtyp (vorgeschlagen aus dem Bereichsnamen) und optional ein abweichender Name.
3. Sensoren, vorausgefüllt aus dem Bereich: ein Sensor gehört dazu, wenn er selbst oder sein Gerät dem Bereich zugeordnet ist. Eigene Entitäten der Integration, deaktivierte und versteckte Entitäten zählen nicht. Temperatur und Feuchte kommen bevorzugt von einem Gerät, das beides misst, sonst je der erste passende Sensor. Fensterkontakte sind alle `binary_sensor` mit der Geräteklasse `window`, `door` oder `opening`. VOC, PM2.5, PM10, CO₂ und Thermostat (`climate`) werden übernommen, falls vorhanden. Alles bleibt änderbar. Beim Bearbeiten eines Raums gelten die gespeicherten Werte.
4. Zielwerte (aus dem Raumtyp, änderbar) und Verhalten.

Eine Mindestdauer und einen Schalter „Lüftdauer an Außentemperatur anpassen“ gibt es nicht. Die Dauer ergibt sich aus Faustregel bzw. Gelerntem (5.7, 10). Bereits gespeicherte Werte dieser beiden Felder werden ignoriert, keine Migration.

### 3.3 Raumtyp-Vorlagen

| Raumtyp       | T-Untergrenze | T-Obergrenze | Feuchte max | CO₂ max  | Alarm-Mindesttemp. | Max. Öffnung | Rückfeuchte-Startwert |
| ------------- | ------------- | ------------ | ----------- | -------- | ------------------ | ------------ | --------------------- |
| Wohnzimmer    | 19 °C         | 24 °C        | 55 %        | 800 ppm  | 17 °C              | 15 min       | 0                     |
| Schlafzimmer  | 16 °C         | 20 °C        | 55 %        | 700 ppm  | 15 °C              | 15 min       | 0                     |
| Kinderzimmer  | 19 °C         | 23 °C        | 55 %        | 700 ppm  | 17 °C              | 10 min       | 0                     |
| Arbeitszimmer | 19 °C         | 24 °C        | 55 %        | 800 ppm  | 17 °C              | 15 min       | 0                     |
| Küche         | 17 °C         | 25 °C        | 60 %        | 1000 ppm | 16 °C              | 20 min       | 0,1                   |
| Bad           | 20 °C         | 26 °C        | 65 %        | 1000 ppm | 18 °C              | 15 min       | 0,3                   |
| Sonstiges     | 19 °C         | 24 °C        | 55 %        | 800 ppm  | 16 °C              | 15 min       | 0                     |

Für alle: VOC max 150 (Sensirion-Index; Einheit wie der Sensor), PM2.5 max 15 µg/m³, PM10 max 45 µg/m³, Maximaldauer 30 min.

Der Rückfeuchte-Startwert ist keine Einstellung, sondern der Ausgangspunkt fürs Lernen (10.2): der Anteil der beim Lüften entfernten Feuchte, der nach dem Schließen zurückkommt (Bad: nasse Fliesen und Handtücher).

## 4. Entitäten je Raum (ein Gerät je Raum)

Das Gerät eines Raums heißt neutral „Lüftung“ (en: „Ventilation“), nicht wie der Raum. Home Assistant setzt seit 2026.6 den Bereich vor neue Entitäts-IDs; mit dem Raumnamen als Gerätenamen entstünde `sensor.badezimmer_badezimmer_status`, so entsteht `sensor.badezimmer_lueftung_status`. Im Englischen heißt der Schalter „Airing“, damit die ID nicht doppelt klingt.

| Entität                         | Plattform                          | Bedeutung                                                                                                                                   |
| ------------------------------- | ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| Lüften                          | `switch`                           | An = Lüftvorgang läuft. Ohne Kontakt zusätzlich „Fenster gilt als offen“, bis das Schließen bestätigt ist. Ziel des Doppeltipps (`toggle`). |
| Status                          | `sensor` (enum)                    | `idle`, `waiting_for_open`, `airing`, `waiting_for_close`, `observing`                                                                      |
| Fertig um                       | `sensor` (timestamp)               | voraussichtliches Ende, `None` wenn nicht gelüftet wird                                                                                     |
| Restzeit                        | `sensor` (min)                     | dasselbe als Minuten                                                                                                                        |
| Empfohlene Dauer                | `sensor` (min)                     | aktuelle Empfehlung für das Wetter jetzt, auch im Ruhezustand                                                                               |
| Fenster offen                   | `binary_sensor` (window)           | Kontakte ODER-verknüpft bzw. Zustand ohne Kontakt                                                                                           |
| Wärmeverlust letzter Vorgang    | `sensor` (kWh)                     |                                                                                                                                             |
| Wärmeverlust gesamt             | `sensor` (kWh, `total_increasing`) |                                                                                                                                             |
| Luftwechselrate (gelernt)       | `sensor` (1/h, diagnostic)         | erwartete Rate bei den aktuellen Temperaturen; der gelernte Faktor k als Attribut, mit Kontakt auch beide Fassungen (10.2)                  |
| Rückfeuchte-Anteil (gelernt)    | `sensor` (%, diagnostic)           |                                                                                                                                             |
| Lüftvorgänge ohne Start         | `sensor` (diagnostic)              | nur mit Kontakt angelegt; Anzahl der beobachteten Öffnungen (8.1), die Kurzöffnungen und die Kerndaten der letzten als Attribute            |
| Lüftvorgänge                    | `sensor` (diagnostic)              | Anzahl protokollierter Vorgänge                                                                                                             |
| Fenster ist zu                  | `button`                           | nur ohne Kontakt angelegt; bestätigt das Schließen                                                                                          |
| Aus Öffnungen ohne Start lernen | `switch` (config)                  | nur mit Kontakt angelegt; Standard an; wählt die Fassung von k (10.3)                                                                       |
| Lernwerte zurücksetzen          | `button` (config)                  |                                                                                                                                             |

## 5. Ablauf (Zustandsautomat)

### 5.1 Start

Lüften wird eingeschaltet. Merken, welcher Benutzer das war (`context.user_id`).

- Mit Kontakt und noch kein Fenster offen: `waiting_for_open`. Wird innerhalb von 2 min kein Fenster geöffnet: Abbruch, Schalter aus, Meldung „kein Fenster geöffnet“. Kein Protokoll.
- Sonst: `airing`. Startzeit, Momentaufnahme `werte_start` und Umgebung (9.1) festhalten.

### 5.2 Lüften (`airing`)

Bewertung bei jeder Zustandsänderung relevanter Sensoren, spätestens alle 30 s. Endbedingungen in dieser Reihenfolge:

1. Schalter aus: Mit Kontakt und Fenster noch offen = Abbruch ohne Protokoll, Wächter übernimmt. Sonst wie 2.
2. Mit Kontakt: alle Fenster zu → Grund `closed` (früh geschlossen). Keine Meldung, direkt Nachbeobachtung.
3. In der ersten Minute: weiter (Sensoren melden verzögert).
4. Raumtemperatur < T-Untergrenze → `cold`.
5. War zu Beginn mindestens ein Wert außerhalb des Zielbereichs: alle Werte im Zielbereich → `done`.
6. War zu Beginn kein Wert außerhalb des Zielbereichs (Frischluft-Lüften): empfohlene Dauer erreicht → `done`.
7. Maximaldauer erreicht → `timeout`.

„Im Zielbereich“:

- Jeder vorhandene Wert ≤ Grenzwert. Fehlende oder nicht verfügbare Sensoren werden übersprungen.
- Feuchte zählt nur, solange Lüften sie noch senken kann: absolute Innenfeuchte > absolute Außenfeuchte + 0,5 g/m³. Ohne Außenwert zählt sie immer.
- Die Feuchte-Grenze ist von Anfang an um die Rückfeuchte des Raums korrigiert (10.3): Im Bad wird so lange gelüftet, dass die Feuchte auch nach dem Wiederanstieg unter der Grenze bleibt.
- T-Obergrenze zählt nur, solange es draußen kühler ist als drinnen. Ohne Außenwert zählt sie immer.
- Ein Wert, der zu Beginn außerhalb des Zielbereichs lag und während des Lüftens nicht lesbar wird, zählt nicht als im Ziel. Das Lüften endet dann wie beim Frischluft-Lüften nach der empfohlenen Dauer, sobald kein lesbarer Wert mehr zu hoch ist, sonst mit der Maximaldauer. Die Meldung sagt nicht „im grünen Bereich“.

Bei `done`, `cold` oder `timeout`: Ende-Meldung (7.3). Mit Kontakt Schalter aus (der Lüftmodus endet, der Wächter übernimmt). Ohne Kontakt bleibt der Schalter an. Weiter mit `waiting_for_close`.

### 5.3 Warten aufs Schließen (`waiting_for_close`)

- Mit Kontakt: bis alle Fenster zu sind, höchstens 4 h. Danach Ende ohne Protokoll. Wird währenddessen ein neuer Lüftvorgang gestartet, endet dieser ohne Protokoll.
- Ohne Kontakt: bis zur Bestätigung (Button, Benachrichtigungs-Aktion oder Schalter aus). Nach der max. Öffnungsdauer ohne Bestätigung und unter der Heizgrenze (oder ohne Außenwert) einmal Alarm an alle mit Aktion „Fenster ist zu“. Nach 6 h ohne Bestätigung: Ende ohne Protokoll, Schalter bleibt an.

### 5.4 Betrieb ohne Fensterkontakt

Der Schalter ist der Fensterstatus. Doppeltipp während `airing` bedeutet „Fenster ist zu“ (Grund `closed`). Kein Kälte-Alarm im Ruhezustand, weil der Fensterzustand unbekannt ist.

### 5.5 Nachbeobachtung (`observing`)

- Beim Schließen: Ende-Zeit und Momentaufnahme `werte_ende`, Heizungszustand.
- Dauer: Nachbeobachtung (30 min). Den ersten Zeitpunkt merken, an dem die Feuchte über der Grenze liegt (`ueber_grenze_nach_s`).
- Wird währenddessen wieder geöffnet oder neu gestartet: früh beenden, `unterbrochen = true`.
- Am Ende: `werte_nach`, abgeleitete Größen (9.3), Protokoll speichern, Lernmodell aktualisieren, `idle`.

### 5.6 Neustart

Zustand mit Zeitstempeln im Store sichern. Nach dem Start fortsetzen; Fristen laufen relativ zu den gespeicherten Zeiten weiter. Protokollfeld `fortgesetzt = true`.

### 5.7 Empfohlene Dauer

- Solange der Raum weniger als 3 gültige Einträge gelernt hat (10.1; Öffnungen ohne Start zählen mit, wenn der Schalter aus 10.3 an ist): Faustregel 5 min + 1 min je °C außen, mindestens 1 min, höchstens die Maximaldauer. Ohne Außentemperatur: Maximaldauer.
- Danach: aus den gelernten Werten des Raums (10.3).

## 6. Restzeit-Schätzung

Einfach gehalten (eine Schätzung aus der Messkurve steht auf der Merkliste):

- „Fertig um“ = Start + empfohlene Dauer (5.7) zu Beginn des Lüftens. Restzeit = „Fertig um“ − jetzt.
- Endet das Lüften früher, weil die Werte gut sind, entfällt die Restzeit einfach.
- Ist die empfohlene Dauer um, die Werte aber noch nicht im Ziel: Restzeit und „Fertig um“ = unbekannt (`None`), der Countdown zeigt „Wartet noch auf: …“ ohne Uhrzeit.

## 7. Benachrichtigungen

### 7.1 Empfänger

- Lüft-Meldungen: an die Person, die den Schalter eingeschaltet hat (`user_id` → `person` → deren `device_trackers` → zugehörige `mobile_app`-Geräte aus der Hauskonfiguration). Klappt das nicht (z. B. Start über eine Automation), an alle.
- Alarme (Kapitel 8): an alle.

### 7.2 Countdown (optional)

Tag `<domain>_<raum>_live`. Daten: `live_update: true`, `chronometer: true`, `when` (Unix-Zeit des Endes, `when_relative: false`), `progress` und `progress_max` in Sekunden, `alert_once: true`, `silent: true`, `push.interruption-level: passive`, Icon `mdi:window-open-variant`. Texte siehe 7.5. Während des Lüftens wird die Meldung einmal pro Minute still mit neuem `progress` aktualisiert (gleicher Tag, `alert_once` bleibt), damit sich der Balken bewegt; öfter nicht, wegen des Push-Limits der Companion-App von 500 Meldungen pro Tag und Gerät. Ist die geschätzte Zeit abgelaufen und das Lüften läuft weiter, gibt es keinen `chronometer` und kein `when` mehr (also keinen negativen Timer), der Balken steht auf voll (`progress` = `progress_max`), und der Text lautet „Dauert noch“; danach wird nur noch bei geänderten offenen Werten aktualisiert. Wischt jemand die Meldung weg (Ereignis `mobile_app_notification_cleared` mit diesem Tag), wird sie sofort neu gesendet, solange der Raum lüftet, an dieselben Handys wie der Countdown. Am Ende mit `clear_notification` entfernen.

### 7.3 Ende-Meldung

Tag `<domain>_<raum>`, `priority: high`, `ttl: 0`.

- Titel: „✅ Bad: Lüften fertig“, „🥶 Bad: Fenster schließen“ (`cold`), „⏱️ Bad: Lüftdauer erreicht“ (`timeout`).
- Text je Grund siehe 7.5, danach gegebenenfalls die Hinweise.
- Zweite Zeile: aktuelle Messwerte mit Einheit, Außentemperatur, Wärmeverlust bisher in kWh (falls berechenbar).
- Ohne Kontakt: Aktion „Fenster ist zu“. Die Aktions-ID muss pro Raum eindeutig sein und wird über das Ereignis `mobile_app_notification_action` ausgewertet.

### 7.4 Alarme

Tag `<domain>_<raum>_alarm`, `priority: high`, `ttl: 0`, `channel: Fensteralarm`, `push.interruption-level: time-sensitive`. Ohne Kontakt mit Aktion „Fenster ist zu“.

### 7.5 Meldungstexte (de)

Platzhalter in {geschweiften Klammern}. Zahlen im deutschen Format (Dezimalkomma). Englische Texte sinngemäß in `translations/en.json`.

| Anlass                                               | Titel                               | Text                                                                                                                         |
| ---------------------------------------------------- | ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| Countdown beim Start, Werte zu hoch                  | 🪟 {Raum}: Lüften läuft             | Etwa {Minuten} Minuten. Ich melde mich, sobald die Raumluft passt.                                                           |
| Countdown beim Start, Frischluft-Lüften              | 🪟 {Raum}: Lüften läuft             | Frischluft-Lüften, etwa {Minuten} Minuten.                                                                                   |
| Countdown-Update, Werte zu hoch                      | 🪟 {Raum}: Lüften läuft             | Wartet noch auf: {offene Werte}. Fertig ca. {HH:MM} Uhr. (Uhrzeit entfällt, wenn das Ende unbekannt ist)                     |
| Countdown-Update, Frischluft-Lüften                  | 🪟 {Raum}: Lüften läuft             | Frischluft-Lüften. Fertig ca. {HH:MM} Uhr.                                                                                   |
| Countdown nach Ablauf der Schätzung                  | 🪟 {Raum}: Lüften läuft             | Dauert noch. Wartet noch auf: {offene Werte}. (ohne offene Werte nur „Dauert noch.“)                                         |
| Kein Fenster geöffnet (5.1)                          | {Raum}: Lüften abgebrochen          | Innerhalb von 2 Minuten wurde kein Fenster geöffnet.                                                                         |
| `done`                                               | ✅ {Raum}: Lüften fertig            | Die Werte sind wieder im grünen Bereich – das Fenster kann zu.                                                               |
| `done` nach Frischluft-Lüften                        | ✅ {Raum}: Lüften fertig            | Frischluft getankt – das Fenster kann zu.                                                                                    |
| `done`, weil ein zu hoher Wert nicht mehr lesbar war | ✅ {Raum}: Lüften fertig            | Ein Messwert war nicht lesbar. Nach {Minuten} Minuten ist das Lüften beendet – das Fenster kann zu.                          |
| `done`, weil Außenluft zu feucht oder draußen wärmer | ✅ {Raum}: Lüften fertig            | Weiteres Lüften bringt gerade nichts – das Fenster kann zu.                                                                  |
| `cold`                                               | 🥶 {Raum}: Fenster schließen        | Die Temperatur ist unter {T-Untergrenze} °C gefallen – bitte das Fenster schließen.                                          |
| `timeout`                                            | ⏱️ {Raum}: Lüftdauer erreicht       | Nach {Minuten} Minuten noch nicht im Zielbereich: {offene Werte}. Am besten Fenster schließen und später noch einmal lüften. |
| Hinweis Feuchte (angehängt)                          |                                     | Die Außenluft ist zu feucht, um die Luftfeuchte weiter zu senken.                                                            |
| Hinweis Temperatur (angehängt)                       |                                     | Draußen ist es wärmer als drinnen, Lüften kühlt gerade nicht.                                                                |
| Ohne Kontakt (angehängt)                             |                                     | Danach bitte „Fenster ist zu“ tippen.                                                                                        |
| Zweite Zeile der Ende-Meldung                        |                                     | Temperatur 21,1 °C · Luftfeuchte 64 % · außen 2 °C · Wärmeverlust ≈ 0,06 kWh                                                 |
| Ohne Kontakt, nicht bestätigt (5.3)                  | 🪟 {Raum}: Fenster noch offen?      | Nach dem Lüften seit über {Minuten} Minuten nicht als geschlossen bestätigt. Ist es zu, bitte „Fenster ist zu“ tippen.       |
| Zu lange offen (8)                                   | 🪟 {Raum}: Fenster noch offen       | Seit über {Minuten} Minuten offen: {Fensternamen}.                                                                           |
| Kühlt aus (8)                                        | 🥶 {Raum} kühlt aus                 | Nur noch {T_innen} °C (Grenze {Alarm-Mindesttemp.} °C) – noch offen: {Fensternamen}.                                         |
| Alle weg (8)                                         | 🏠 Fenster offen – niemand zu Hause | Alle haben {Zonenname} verlassen, aber im Raum „{Raum}“ ist noch offen: {Fensternamen}.                                      |

{offene Werte} = Bezeichnungen durch Komma getrennt (Luftfeuchte, VOC, PM2.5, PM10, CO₂, Temperatur). {Fensternamen} = Namen der offenen Kontakte; ohne Kontakt „Fenster (nicht als geschlossen bestätigt)“. Aktion und Button heißen „Fenster ist zu“.

## 8. Fensterwächter (wenn kein Lüftvorgang läuft)

- Mit Kontakt, zu lange offen: Fenster länger als die max. Öffnungsdauer offen und außen kälter als die Heizgrenze (oder kein Außenwert) → Alarm an alle. Einmal je Öffnung.
- Mit Kontakt, kühlt aus: Fenster offen und Raumtemperatur < Alarm-Mindesttemperatur → Alarm an alle. Einmal je Öffnung; erneut erst, wenn die Temperatur zwischendurch wieder 0,5 K über der Grenze war.
- Immer, alle weg: Die Zone fällt auf 0 Personen, während ein Fenster offen ist (ohne Kontakt: Schalter an) → Alarm an alle. Läuft mit Kontakt gerade ein Lüftvorgang, endet er ohne Protokoll.
- Der Wächter übernimmt, sobald kein Lüftvorgang mehr läuft: Die Öffnungsdauer zählt ab dieser Übernahme, nicht ab dem Öffnen des Fensters. Sein Zustand (seit wann offen, welche Alarme schon gesendet sind) übersteht einen Neustart.
- Ein Fensterkontakt, der länger als eine Stunde nicht verfügbar ist, erzeugt einen Reparaturhinweis in Home Assistant. Der Zeitpunkt „nicht verfügbar seit“ übersteht einen Neustart; der Hinweis verschwindet, sobald der Kontakt wieder da ist.
- Ein eingetragener Raumsensor (Temperatur, Feuchte, VOC, PM2.5, PM10, CO₂) oder Außensensor (Temperatur, absolute und relative Feuchte), den es seit über einer Stunde gar nicht mehr gibt (gelöscht oder umbenannt, nicht nur „nicht verfügbar“), erzeugt ebenfalls einen Reparaturhinweis. Dasselbe gilt für ein eingetragenes Handy, das seit über einer Stunde kein Gerät oder keinen `notify`-Dienst mehr hat. Die Stunde übersteht einen Neustart, der Hinweis verschwindet von selbst, und für Wetter, Zone und Thermostat gibt es keinen Hinweis.
- Texte siehe 7.5.

### 8.1 Öffnungen ohne Start

Öffnet jemand ein Fenster, ohne das Lüften zu starten, wird auch das aufgezeichnet. So kommen mehr Daten über den Raum zusammen. Das gilt nur für Räume mit Kontakt und lässt sich fürs ganze Haus abschalten (3.1).

- **Beginn:** Alle Kontakte waren zu, einer geht auf, und es läuft kein Lüftvorgang. Startwerte und Umgebung werden festgehalten wie in 5.1. Bleibt ein Fenster nach einem beendeten Lüftvorgang offen oder ist der Zeitpunkt des Öffnens unbekannt (Neustart, Kontakt war nicht verfügbar), beginnt keine Aufzeichnung.
- **Ende:** Alle Kontakte sind zu. War der Kontakt direkt davor nicht verfügbar, ist der Zeitpunkt des Schließens unbekannt und die Öffnung wird verworfen. Danach Nachbeobachtung wie in 5.5, bei einer Kurzöffnung höchstens 10 min. Wird in dieser Zeit wieder geöffnet oder ein Lüftvorgang gestartet, endet sie mit `unterbrochen = true`.
- **Art:** Unter der Mindestöffnungszeit ist es eine Kurzöffnung (`kurz`), zum Beispiel um eine Spinne hinauszuwerfen. Sie zählt nicht als Lüften. Ab der Mindestöffnungszeit ist es ein Lüftvorgang ohne Start (`beobachtet`).
- **Pufferzeit:** Wird das Lüften innerhalb der Pufferzeit nach dem Öffnen gestartet, gehört die Öffnung zu diesem Lüftvorgang. Er beginnt dann beim Öffnen, mit den Werten von diesem Moment. Bei einem späteren Start beginnt er beim Start, die Zeit davor wird nicht protokolliert. Die Pufferzeit gilt auch, wenn die Aufzeichnung abgeschaltet ist; 0 s schaltet sie ab.
- **Getrennt von den gestarteten Vorgängen:** eigene Liste im Speicher, eigener Sensor. Lüftvorgänge, Kalender, Logbuch, Ereignis und Wärmeverlust ändern sich nicht. Es gibt keine Meldungen, und der Status bleibt `idle`. Der Fensterwächter arbeitet unverändert.
- **Lernen:** Kurzöffnungen lehren nie. Beobachtete Öffnungen lehren nur den Luftaustausch, und zwar in einer zweiten, getrennt geführten Fassung (10.2). Ein Schalter je Raum bestimmt, ob diese benutzt wird (10.3).
- **Neustart:** Die Aufzeichnung geht weiter und bekommt `fortgesetzt = true`.

## 9. Protokoll

### 9.1 Inhalt

Schema `version: 2`. Gegenüber Version 1 aus dem bisherigen Blueprint-Protokoll neu: `raum_id` (stabile ID des Raums) und `quelle` (`blueprint` | `integration`). Beim Import fehlen diese beiden Felder; `quelle` wird dann gesetzt.

- `raum`, `raum_id`, `person`, `modus` (`kontakt` | `helfer`), `art` (`gestartet` | `beobachtet` | `kurz`, siehe 8.1; fehlt das Feld, ist es `gestartet`), `fortgesetzt`, `start`, `ende` (ISO mit Zeitzone), `dauer_s`, `empfohlen_s`, `meldung_nach_s`, `grund` (`done` | `cold` | `timeout` | `closed`), `nachbeobachtung_s`, `unterbrochen`, `ueber_grenze_nach_s`, `volumen_m3`
- `grenzwerte {t_min, t_max, rh, voc, pm25, pm10, co2}`
- `werte_start`, `werte_ende`, `werte_nach`, jeweils `{t, rh, ah, voc, pm25, pm10, co2}`; nur vorhandene Schlüssel
- `umgebung {t_aussen, ah_aussen, wetter, wind, boeen, windrichtung, wind_einheit, bewoelkung, fenster_offen_raum, andere_fenster_offen, andere_fenster_offen_etage, heizung_soll, heizung_aktion, heizung_modus, monat, stunde}`
- `heizung_ende {soll, aktion}`
- `ergebnis {luftwechsel, luftwechsel_pro_h, waerme_kwh, rueckfeuchte_g_m3, rueckfeuchte_anteil, temp_abfall, temp_delle}`
- `verlauf`, nur bei `beobachtet` und `kurz`: Liste aus `[Sekunden seit dem Öffnen, t, rh]`, ein Punkt je Änderung in den ersten 10 min nach dem Öffnen und nach dem Schließen, dazu der Stand beim Schließen, wenn er sich seit dem letzten Punkt geändert hat. Daran lässt sich ablesen, wie schnell die Sensoren reagieren. Steht nicht in der CSV.

Bei `beobachtet` und `kurz` sind `person`, `grund` und `meldung_nach_s` leer.

`andere_fenster_offen` zählt die offenen Fenster aller anderen Räume der Integration; `…_etage` nur die auf derselben Etage (Floor des Bereichs).

### 9.2 Speicherung, Ereignis, Import

- Im HA-Store der Integration, je Raum höchstens 1000 Einträge (die ältesten fallen heraus). Öffnungen ohne Start (8.1) liegen in einer eigenen Liste, höchstens 500 je Art, damit viele Kurzöffnungen keine langen verdrängen.
- Zusätzlich das HA-Ereignis `<domain>_protokoll` mit demselben Inhalt, nur für gestartete Vorgänge.
- Import im Options Flow: JSONL-Datei, Vorschlag `/config/lueftassistent/protokoll.jsonl` (die lesbare Kopie aus 9.4). Zeilen, die kein JSON sind, überspringen (die File-Integration schreibt Kopfzeilen). Zuordnung über das Feld `raum` zum Raumnamen, im Dialog bestätigen. Dubletten über `raum` + `start` erkennen. Importierte Einträge bekommen `quelle: blueprint`. Das Feld `art` entscheidet, in welche Liste ein Eintrag kommt.
- Diagnose-Download: Konfiguration, Lernwerte, die letzten 50 Einträge und die letzten 50 Öffnungen ohne Start.

### 9.3 Formeln

- Absolute Feuchte (g/m³) = 216,7 · RH/100 · 6,112 · e^(17,62·T/(243,12+T)) / (273,15+T)
- Luftwechsel N = ln((AH0 − AHa)/(AH1 − AHa)), nur wenn AH0 − AHa ≥ 1, AH1 − AHa > 0,2 und AH0 > AH1. Index 0 = Start, 1 = Schließen, 2 = Ende der Nachbeobachtung, a = außen.
- Luftwechselrate n_h = N · 3600 / dauer_s
- Wärmeverlust kWh = 0,000335 · V · N · ((T0 + T1)/2 − Ta), nur wenn positiv. Das ist nur die Luftwärme; im Bad zu niedrig, weil nasse Flächen nachdampfen.
- Rückfeuchte = AH2 − AH1; Anteil = (AH2 − AH1)/(AH0 − AH1), wenn AH0 − AH1 > 0,3
- Temperaturabfall = T1 − T0; Temperaturdelle = T2 − T0

### 9.4 Export und Ansicht

- **Sicherung:** Der Store liegt unter `/config/.storage` und ist damit Teil jeder HA-Sicherung. Zusätzlich (Option, Standard an) wird jeder Eintrag als JSON-Zeile an `/config/lueftassistent/protokoll.jsonl` angehängt: eine lesbare Kopie, unabhängig vom Store-Format. Kopie und Export enthalten auch die Öffnungen ohne Start; über `art` lassen sie sich trennen.
- **Export-Aktion** `lueftassistent.export` mit den Parametern Raum (optional), Zeitraum (optional) und Format (`csv` | `jsonl`). Sie schreibt nach `/config/lueftassistent/export/` und liefert Pfad und Anzahl als Antwort. Die CSV hat flache Spalten (z. B. `werte_start_rh`), Semikolon als Trenner, Dezimalkomma, UTF-8 mit BOM und Start und Ende in Ortszeit ohne Mikrosekunden (`2026-12-13 13:45:45`), damit Excel sie direkt richtig öffnet und die Zeiten als Datum erkennt. Das JSONL behält die gespeicherten Zeiten unverändert.
- **Download ohne Dateizugriff:** Ein Button „Protokoll exportieren“ am Haus-Gerät erstellt die CSV und zeigt eine dauerhafte Benachrichtigung mit zeitlich begrenztem Download-Link, der eine Anmeldung voraussetzt (z. B. signierter Pfad). Nichts unter `/config/www` ablegen, weil das ohne Anmeldung abrufbar ist.
- **Ansicht in HA:**
  - Logbuch-Eintrag je Lüftvorgang, z. B. „Bad: 9 min gelüftet – fertig · Feuchte 82 → 64 % · ≈ 0,06 kWh“.
  - Kalender-Entität je Raum „Lüftvorgänge“: jeder Vorgang als Termin von Start bis Ende, die Kerndaten in der Beschreibung.
  - Sensor „Letzter Lüftvorgang“ mit den wichtigsten Werten als Attribute. Gelernte Werte und kWh als Sensoren mit `state_class`, damit HA Verläufe und Statistiken zeigt.
- **Wiederherstellung:** Import (9.2) und Export verwenden dasselbe Schema. Ein JSONL-Export lässt sich wieder importieren.

## 10. Lernmodell (je Raum)

Bewusst einfach: Jeder Raum lernt genau zwei Zahlen. Feinere Modelle und die Wahl des Ziels beschreibt der Entwurf in Kapitel 17; sie lernen später aus demselben Protokoll rückwirkend.

### 10.1 Gültige Einträge

- **Für den Luftaustausch:** `grund` vorhanden, nicht `fortgesetzt`, `luftwechsel_pro_h` vorhanden und zwischen 0,5 und 60, Temperaturunterschied innen/außen mindestens 2 K. Zum Lernen von k kommen drei Bedingungen dazu, die nur gelten, wenn das Feld im Eintrag steht: Dauer mindestens 3 min, Rate höchstens 25 pro Stunde, Feuchteabfall (`werte_start.ah` − `werte_ende.ah`) mindestens 0,5 g/m³. Kurze und kaum messbare Vorgänge liefern sonst überhöhte Raten (Regelversion 2).
- **Für die Rückfeuchte:** zusätzlich `unterbrochen = false`, Nachbeobachtung mindestens 20 min und `rueckfeuchte_anteil` vorhanden. Die drei neuen Bedingungen gelten hier nicht: ein kurzer Vorgang lehrt k nicht, aber die Rückfeuchte.
- **Öffnungen ohne Start (8.1):** nur Einträge der Art `beobachtet`, und nur für den Luftaustausch. `grund` haben sie nie, alle anderen Bedingungen gelten wie oben, die Dauer muss im Eintrag stehen. Dazu kommt eine Obergrenze: Die Öffnung dauerte höchstens so lange wie die Maximaldauer des Raums. Niemand schließt hier das Fenster, sobald die Luft ausgetauscht ist, und eine zu lange Zeit ergibt eine viel zu niedrige Rate. Eine geänderte Maximaldauer gilt für neue Einträge und bei der nächsten Neuberechnung (Regelversion 3).
- Einträge mit `modus: helfer` zählen halb, weil die Schließzeit ungenau ist. Öffnungen ohne Start zählen ebenfalls halb, weil der Kontakt gekippt und ganz offen nicht unterscheidet.

### 10.2 Was jeder Raum lernt

- **Luftaustausch k:** wie schnell sich die Raumluft in diesem Raum austauscht, bezogen auf den Temperaturunterschied: k = n_h / √ΔT, mit ΔT = (T0 + T1)/2 − T_außen. k wird immer in zwei Fassungen geführt: nur aus gestarteten Vorgängen, und aus gestarteten Vorgängen und Öffnungen ohne Start zusammen. Jede hat ihre eigene Zahl gültiger Einträge.
- **Rückfeuchte r:** Anteil der beim Lüften entfernten Feuchte, der nach dem Schließen zurückkommt. Startwert aus dem Raumtyp (3.3), begrenzt auf 0 … 0,8. Lernt nur aus gestarteten Vorgängen.
- **Aktualisierung** nach jedem gültigen Eintrag als gleitender Mittelwert: neu = alt + w · (Messwert − alt), mit w = Gewicht des Eintrags · max(1/m; 0,2). m ist die Zahl der gültigen Einträge einschließlich des neuen; eine Öffnung ohne Start zählt dabei halb. Die ersten Einträge werden also gleichmäßig gemittelt, danach zählt jeder neue mit 20 %. So passt sich der Raum an Jahreszeit und Gewohnheiten an. Der Rückfeuchte-Startwert zählt dabei wie 2 Einträge.
- Die Lernwerte lassen sich jederzeit aus dem Protokoll neu berechnen. Sie tragen die Version der Lernregeln; ändert sie sich (auch beim Zurücknehmen einer Änderung), rechnet der Raum beim nächsten Start neu. Der Reset-Button setzt sie auf die Startwerte zurück.

### 10.3 Anwendung

- **Welches k gilt:** Der Schalter „Aus Öffnungen ohne Start lernen“ je Raum (Standard an) wählt die Fassung für die empfohlene Dauer und die erwartete Rate. Er wirkt sofort. Beide Fassungen lernen immer weiter, Umschalten verliert also nichts. Ist die Aufzeichnung (3.1) abgeschaltet, kommen keine neuen Öffnungen zum Lernen dazu; schon aufgezeichnete zählen weiter. Räume ohne Kontakt haben den Schalter nicht und nutzen nur gestartete Vorgänge.
- **Feuchte-Ziel mit Rückfeuchte** (ab dem ersten Lüftvorgang, notfalls mit dem Startwert): AH_ziel = (AH_grenze − r · AH0) / (1 − r), höchstens AH_grenze, mindestens AH_außen + 0,5 g/m³. AH0 ist die absolute Feuchte beim Start, AH_grenze die absolute Feuchte bei der Feuchte-Grenze und aktueller Raumtemperatur.
- **Empfohlene Dauer** ab 3 gültigen Einträgen (vorher Faustregel, 5.7):
  - Erwartete Rate n̂ = k · √ΔT mit dem aktuellen ΔT, mindestens 2 K.
  - Nötige Luftwechsel N: Ist die Feuchte zu hoch, N = ln((AH0 − AH_außen)/(AH_ziel − AH_außen)), mindestens 1. Sonst N = 1, also die Raumluft einmal austauschen.
  - Dauer = N / n̂, begrenzt auf 1 min … Maximaldauer. Ohne Außentemperatur: Maximaldauer.
- Die Dauer wird beim Start des Lüftens berechnet und bestimmt „Fertig um“ (6). Im Ruhezustand zeigt der Sensor „Empfohlene Dauer“ den Wert für die aktuellen Bedingungen.

## 11. Heizung

In der Grundversion nur im Protokoll: Sollwert, Heizstatus und Modus. Das Pausieren der Heizung während des Lüftens steht auf der Merkliste.

## 12. Nicht-Ziele (vorerst)

Keine Steuerung von Fenstern oder Lüftern, keine Cloud, keine YAML-Konfiguration, keine eigene Dashboard-Karte.

## 13. Etappen und Abnahme

1. **Grundgerüst:** Config und Options Flow (Haus, Räume, Raumtyp-Vorlagen), ein Gerät je Raum, Schalter „Lüften“, Binärsensor „Fenster offen“. Abnahme: Raum per Oberfläche anlegen, ändern, löschen; Flow-Tests grün.
2. **Entitäten:** Status, Fertig um, Restzeit, Empfohlene Dauer (Faustregel), Button „Fenster ist zu“.
3. **Lüftlogik:** Zustandsautomat, einfache Restzeit (6), Benachrichtigungen, Fensterwächter, Wiederaufnahme nach Neustart, Feuchte-Ziel mit Rückfeuchte-Startwert. Mindestdauer und Anpassungs-Schalter entfernen. Abnahme: T1–T11, T14, T16; Verhalten wie in Kapitel 5–8.
4. **Protokoll:** Store, Ereignis, JSONL-Import, Diagnose, Wärmeverlust-Sensoren, Export und Ansicht (9.4). Abnahme: T12, T13.
5. **Lernmodell:** Kapitel 10, gelernte Sensoren, Reset-Button. Abnahme: T15.
6. **Ausbau nach Merkliste** (Kapitel 16): einzeln und nur nach Bedarf, jeweils mit eigenem Plan.
7. **Abschluss:** Release und Kurzanleitung zur Installation über den Marketplace per Link. Das Repository bleibt privat und wird nur zum Installieren und Aktualisieren kurz öffentlich gestellt. Kein Marketplace-Katalog. Im README ein deutlicher Hinweis: persönliches Projekt, KI-generiert, ohne Gewähr und ohne Support.

## 14. Testszenarien

| Nr. | Szenario                                                                                                        | Erwartung                                                                                                                                                                                       |
| --- | --------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| T1  | Raum vom Typ „Sonstiges“ ohne Kontakt, außen 2 °C / 4,6 g/m³, Feuchte 82 % → 64 % in 7 min, Feuchte-Grenze 65 % | `done` nach 7 min, Meldung mit Aktion; Bestätigung nach 9 min bei 21,1 °C / 64 %, danach 30 min Nachbeobachtung; Protokoll mit `luftwechsel` ≈ 0,57                                             |
| T2  | Zimmer mit Kontakt, VOC 210 → 160 (Grenze 150), Fenster nach 8 min zu                                           | `closed`, keine Ende-Meldung, Protokoll ohne `meldung_nach_s`                                                                                                                                   |
| T3  | Sommer: absolute Außenfeuchte höher als innen, Feuchte über Grenze                                              | `done` mit Hinweis „Außenluft zu feucht“                                                                                                                                                        |
| T4  | Draußen wärmer als drinnen, Raum über T-Obergrenze                                                              | `done` mit Hinweis „draußen wärmer“                                                                                                                                                             |
| T5  | Alle Außensensoren `unavailable`                                                                                | Empfohlene Dauer = Maximaldauer, keine Fehler, Protokoll mit `None`                                                                                                                             |
| T6  | Raumtemperatur fällt unter T-Untergrenze                                                                        | `cold`                                                                                                                                                                                          |
| T7  | Maximaldauer erreicht, Feuchte und VOC noch zu hoch                                                             | `timeout`, Meldung nennt „Luftfeuchte, VOC“; nach Ablauf der empfohlenen Dauer waren Restzeit und „Fertig um“ unbekannt                                                                         |
| T8  | Mit Kontakt eingeschaltet, kein Fenster geöffnet                                                                | nach 2 min Abbruch mit Meldung, kein Protokoll                                                                                                                                                  |
| T9  | Neustart während `airing` und während `observing`                                                               | wird fortgesetzt, `fortgesetzt = true`                                                                                                                                                          |
| T10 | Letzte Person verlässt die Zone bei offenem Fenster                                                             | Alarm an alle                                                                                                                                                                                   |
| T11 | Start durch Benutzer A mit eigenem Handy; Start durch eine Automation                                           | Meldungen nur an A; bei der Automation an alle                                                                                                                                                  |
| T12 | Import einer JSONL mit zwei Kopfzeilen, einer Dublette und einem unbekannten Raum                               | Kopfzeilen übersprungen, Dublette ignoriert, unbekannter Raum im Dialog zugeordnet oder verworfen                                                                                               |
| T13 | Export als CSV und JSONL, danach Re-Import des JSONL in eine leere Installation                                 | CSV öffnet in Excel mit korrekten Umlauten und Zahlen; Re-Import ergibt identische Einträge                                                                                                     |
| T14 | Alle Werte beim Öffnen schon im Zielbereich, außen 0 °C, noch keine Lernwerte                                   | Frischluft-Lüften: endet nach 5 min mit „Frischluft getankt“; nicht schon nach der ersten Minute                                                                                                |
| T15 | Drei gültige Vorgänge mit n_h = 12/h bei ΔT = 16 K                                                              | k = 3; bei ΔT = 25 K und Frischluft-Lüften empfohlene Dauer 4 min; ein vierter Vorgang mit k = 4 hebt k auf 3,25 (Gewicht 1/4), ab dem fünften zählt jeder neue mit 20 %                        |
| T16 | Wie T1, aber Raumtyp „Bad“ (Rückfeuchte-Start 0,3)                                                              | endet erst bei etwa 57 % statt 64 %, weil das Feuchte-Ziel um die Rückfeuchte korrigiert ist                                                                                                    |
| T17 | Fenster 5 min offen, ohne das Lüften zu starten                                                                 | nach 30 min Nachbeobachtung ein Eintrag `beobachtet` in der eigenen Liste; Lüftvorgänge und Wärmeverlust unverändert; k nur in der Fassung mit Öffnungen gelernt; keine Meldung                 |
| T18 | Fenster 10 s offen, ohne das Lüften zu starten                                                                  | nach 10 min ein Eintrag `kurz`, zählt nicht als Lüftvorgang                                                                                                                                     |
| T19 | Fenster geöffnet, 20 s später das Lüften gestartet                                                              | ein Lüftvorgang, der beim Öffnen beginnt, mit den Werten vom Öffnen; keine Öffnung ohne Start                                                                                                   |
| T20 | Neustart, während ein Fenster ohne Start offen ist                                                              | wird fortgesetzt, `fortgesetzt = true`                                                                                                                                                          |
| T21 | Drei gestartete Vorgänge mit k = 3, danach drei Öffnungen ohne Start mit k = 6                                  | gestartete Fassung bleibt bei k = 3 mit 3 Einträgen, die mit Öffnungen steigt mit 6 Einträgen; der Schalter ändert die empfohlene Dauer sofort in beide Richtungen und übersteht einen Neustart |

## 15. Referenzumgebung (Hinweise)

- Außenluft von einem Außensensor; Wind nur aus der Wetter-Integration.
- Noch kein CO₂-Sensor im Haus; die meisten Räume haben Zigbee-Sensoren, die Werte in Stufen und verzögert melden.
- Einzelne Räume: Fußbodenheizung, geregelt über eine Thermostat-Integration (PID).
- Eine File-Integration schreibt das bisherige Blueprint-Protokoll in eine JSONL-Datei im Konfigurationsordner.

## 16. Merkliste: später genauer machen

Nicht Teil der Grundversion. Jeder Punkt wird erst angegangen, wenn die Grundversion läuft und der Bedarf da ist, jeweils mit eigenem Plan. Das Protokoll enthält schon jetzt die Daten dafür.

- **Restzeit aus der Messkurve:** Abklingrate aus allen Messpunkten schätzen (ln(x − a) linear über die Zeit) und mit der empfohlenen Dauer mischen, statt nur herunterzuzählen.
- **Temperaturschutz über den Abfall:** zusätzlich `cold`, wenn die Raumtemperatur mehr als z. B. 2 K unter den Startwert fällt.
- **Fensterzahl und Querlüften:** Luftaustausch getrennt für ein Fenster und mehrere Fenster lernen, offene Fenster derselben Etage berücksichtigen.
- **Wind und Wetter** als Einflussgrößen im Modell (Entwurf: Kapitel 17).
  - **Wind je Raum lernen:** Jeder Raum lernt aus dem Protokoll, ob Wind den Luftaustausch verstärkt und aus welcher Richtung. Stufen: zuerst ein Windfaktor je Raum, dann die Richtung relativ zur Fensterseite (neue Einstellung je Raum: in welche Himmelsrichtung das Fenster zeigt), erst danach feinere Richtungen. Zusammen mit Querlüften betrachten. Nur Vorgänge mit deutlichem Wind zählen. Rückwirkend aus dem Protokoll berechenbar, weil Wind, Böen und Richtung schon je Vorgang gespeichert werden.
- **Robusteres Lernen:** Ausreißer-Erkennung, Vergessensfaktor mit Halbwertszeit, Regression statt Mittelwert (Regression: Kapitel 17).
- **Weitere Werte in die Dauer einbeziehen:** CO₂, VOC und Feinstaub, sobald Sensoren dafür da sind; die Frischluft-Menge (bisher fest 1 Luftwechsel) je Raum einstellbar oder lernbar machen.
- **Temperaturdelle lernen,** also wie stark der Raum nach dem Lüften kühler bleibt.
- **Kipp-Erkennung:** Hinweis „Fenster ganz öffnen?“, wenn sich die Luft viel langsamer austauscht als gelernt.
- **Heizungspause:** Thermostat während des Lüftens aus- und danach wieder einschalten, auch über Neustarts hinweg, ohne eine zwischenzeitliche Änderung durch den Benutzer zu überschreiben.
- **Kosten:** Wärmeverlust in Strom und Euro umrechnen (Wärmepumpen-COP, Tarif).
- **Eigene Ansicht** in der Seitenleiste mit Tabelle und Diagrammen.
- **Schalter „Lüftdauer an Außentemperatur anpassen“** je Raum wieder einführen: aus = feste Lüftdauer statt Faustregel bzw. Gelerntem.
- **Faustregel im Sommer begrenzen** bzw. vom Lernmodell ersetzen lassen: Die Faustregel (5 min + 1 min je °C außen) ergibt bei warmer Außenluft schnell die Maximaldauer.
- **Alle-weg-Alarm nach einem Neustart:** Ist beim Start der Zonenzustand noch unbekannt und wird dann sofort 0, fehlt der vorherige Wert und der Alarm bleibt aus, obwohl ein Fenster offen ist. Den Zustand vor dem Neustart sichern oder den ersten bekannten Wert mit offenem Fenster auswerten.

## 17. Modelle und Ziele (Entwurf)

Entwurf zur Durchsicht, nicht freigegeben und noch nicht gebaut. Er ersetzt Kapitel 10 nicht, sondern ordnet es ein: Das heutige Lernmodell wird Modell A. Nichts hier ändert das Verhalten, bis die Etappen aus 17.6 freigegeben sind.

### 17.1 Modell und Ziel trennen

Heute vermischt die Dauerberechnung (10.3) zwei Fragen. Sie werden getrennt:

- **Modell:** Was passiert, wenn das Fenster aufgeht? Es sagt für die aktuellen Bedingungen den Luftwechsel n̂ (1/h) und den Rückfeuchte-Anteil r voraus. Ein Modell kennt keine Wünsche.
- **Ziel:** Was soll das Lüften erreichen? Es wählt, wie weit die Feuchte sinken und wie viel Luft getauscht werden soll, und macht daraus mit den Vorhersagen des Modells die Dauer.

Wer das Modell wechselt, ändert die Genauigkeit der Vorhersage, nie die Absicht. Wer das Ziel wechselt, ändert die Absicht, nie die Vorhersage. Die Berechnungen sind damit getrennt prüfbar.

### 17.2 Ziele

Eine Einstellung je Raum, Standard „ausgewogen“. Ein Ziel besteht aus drei Zahlen, die in 10.3 an die Stelle der festen Werte treten:

| Ziel                    | Puffer p | Frischluft N_frisch | Obergrenze der Dauer |
| ----------------------- | -------- | ------------------- | -------------------- |
| `balanced` (ausgewogen) | 0        | 1                   | Maximaldauer         |
| `dry` (trocken)         | 0,5      | 1,5                 | Maximaldauer         |
| `save_energy` (sparsam) | 0        | 0,5                 | 0,6 · Maximaldauer   |

- **Puffer p:** Anteil der Strecke von der Feuchte-Grenze, korrigiert um die Rückfeuchte, bis AH_außen + 0,5 g/m³, den das Ziel zusätzlich trockener liegt: AH_ziel' = AH_ziel − p · (AH_ziel − (AH_außen + 0,5)). Bei p = 0 gilt 10.3 unverändert.
- **Frischluft N_frisch:** Zahl der Luftwechsel, wenn nichts zu senken ist (heute fest 1).
- **Obergrenze:** begrenzt die berechnete Dauer, nie über die Maximaldauer des Raums.
- Die Zahlen sind Startvorschläge. Sie werden mit echten Protokollen geprüft, bevor sie festgeschrieben werden.
- Die Grenzwerte des Raums (Feuchte-Grenze, Temperaturen) und die Schutzabbrüche (kalt, Maximaldauer) gelten in jedem Ziel unverändert. Ein Ziel verschiebt nur den Zielpunkt, nicht die Schutzregeln.
- Offen für die Entscheidung des Maintainers: Die Einstellung je Raum ist der kleinste Weg. Ein Standard fürs Haus mit Überschreibung je Raum wäre eine spätere Ergänzung.

### 17.3 Modellkandidaten

Alle Kandidaten sagen den Luftwechsel n_h voraus, den Wert, der das Lüften am stärksten bestimmt. Die Rückfeuchte r bleibt in allen Kandidaten beim Verfahren aus 10.2; sie hängt am Raum, nicht an Wetter und Wind. ΔT = (T0 + T1)/2 − T_außen wie in 10.2, Wind in m/s.

| Modell                   | Vorhersage                                                                           | Braucht aus dem Protokoll                             | Verlässlich ab                                          |
| ------------------------ | ------------------------------------------------------------------------------------ | ----------------------------------------------------- | ------------------------------------------------------- |
| **A** Zwei Werte (heute) | n̂ = k · √ΔT                                                                          | `luftwechsel_pro_h`, Temperaturen innen und außen     | 3 gültige Vorgänge (10.3)                               |
| **B** Physikalisch       | n̂ = √(a · ΔT + b · v²), a und b nicht negativ, gewichtet gefittet                    | wie A, dazu `wind` und `wind_einheit`                 | 8 gültige Vorgänge mit Wind, davon nicht nur Windstille |
| **C** Regression         | n̂ = β₀ + β₁·√ΔT + β₂·v + β₃·v·cos(φ) + β₄·v·sin(φ) + β₅·Zahl anderer offener Fenster | wie B, dazu `windrichtung` und `andere_fenster_offen` | 30 gültige Vorgänge (5 je Parameter)                    |

- **A** ist k aus 10.2. Es ist der Rückfall und die Messlatte.
- **B** folgt dem bekannten Ansatz aus der Lüftungstechnik, bei dem Thermik (∝ ΔT) und Wind (∝ v²) unter der Wurzel zusammenwirken. Keine Richtung, kein Fenstertyp.
- **C** kennt die Himmelsrichtung des Fensters nicht, braucht sie aber auch nicht: v·cos(φ) und v·sin(φ) lassen den Fit die bevorzugte Windrichtung selbst finden. Mit Ridge-Regularisierung (λ = 1 auf standardisierten Größen), damit wenige Vorgänge nicht überangepasst werden. Hierher gehört auch „Querlüften“ aus Kapitel 16 über die Zahl anderer offener Fenster.
- Alle Kandidaten gewichten Vorgänge wie 10.1 (`helfer` zählt halb) und nutzen nur gültige Vorgänge für den Luftaustausch.
- Fehlt der Wind, kann B und C nicht rechnen; es gilt A. Fehlt nur die Richtung, ist v·cos(φ) = v·sin(φ) = 0.
- Nicht vorgesehen: ein Kandidat, der Physik des Raums (Volumen, Fensterfläche) selbst schätzt. Das wären Eingaben, die der Nutzer nicht kennt.

### 17.4 Automatische Auswahl je Raum

Jeder Raum prüft nach jedem gültigen Vorgang, welches Modell die Vorgänge am besten vorhergesagt hätte.

1. **Rückblick:** Jeder Kandidat sagt jeden früheren Vorgang aus den davor liegenden voraus (Vorwärtsprüfung, nie mit dem Vorgang selbst). Ein Kandidat zählt erst, wenn er die Mindestzahl aus 17.3 an Vorgängen vor sich hatte.
2. **Fenster:** Verglichen werden die letzten 20 Vorhersagen des Kandidaten, jeweils gegen A auf denselben Vorgängen. Maß ist der mittlere absolute Fehler in 1/h.
3. **Wahl:** Ein Kandidat wird gewählt, wenn er mindestens 8 eigene Vorhersagen im Fenster hat und sein Fehler mindestens 15 % kleiner ist als der von A. Gibt es mehrere, gewinnt der mit der größten Verbesserung.
4. **Rückfall:** Sonst Modell A. Bei weniger als 3 gültigen Vorgängen gilt unverändert die Faustregel (5.7).
5. **Ruhe:** Ein Wechsel weg vom bisher gewählten Modell braucht ebenfalls 15 % Vorsprung, damit der Raum nicht zwischen zwei gleich guten Modellen hin- und herspringt.

- Die Wahl lässt sich jederzeit aus dem Protokoll neu berechnen (wie 10.2). Gespeichert wird nur der Name des gewählten Modells.
- Sichtbar: Das gewählte Modell steht als Attribut am Sensor „Luftwechselrate (gelernt)“ und in der Diagnose.
- Ein Raum kann das Modell nicht von Hand wählen. Das wäre eine weitere Einstellung, die ohne Messwerte kaum jemand sinnvoll setzen kann.
- Im Protokoll (9.1) kommt später ein Feld `modell` mit dem Namen des gewählten Modells und der Vorhersage `luftwechsel_vorhergesagt_pro_h` dazu. Ein zusätzliches Feld braucht keine Migration; ältere Einträge haben es nicht.

### 17.5 Auswertungsskript

`script/auswertung/modelle_vergleichen.py` liest einen JSONL-Export und führt 17.4 auf diesen Daten aus. Es ist eigenständig (nur Python-Standardbibliothek, kein Import aus der Integration) und läuft deshalb auch auf einem Rechner ohne Home Assistant.

```text
python3 script/auswertung/modelle_vergleichen.py export.jsonl [--room Bad] [--window 20] [--json]
```

- Ausgabe je Raum: Zahl gültiger Vorgänge, je Modell Zahl der Vorhersagen, mittlerer Fehler in 1/h, Fehler von A auf denselben Vorgängen, Verbesserung, Median des relativen Fehlers, und die Auswahl nach 17.4.
- Das Skript wählt aus dem Stand am Ende des Exports. Die Ruhe-Regel (17.4, Punkt 5) braucht den bisherigen Zustand und wird dort nicht nachgebildet.
- Kopfzeilen der File-Integration und Zeilen ohne JSON werden übersprungen (9.2).
- Testdaten: `script/auswertung/testdaten_erzeugen.py` erzeugt `beispieldaten.jsonl` mit vier erfundenen Räumen, deren Ursache bekannt ist (Schlafzimmer: A, Bad: B, Wohnzimmer: C, Gästezimmer: zu wenig Daten). Der Test `tests/test_model_comparison.py` prüft, dass jeder Raum das erwartete Modell wählt.
- Das Skript steht vor jedem Bau von B oder C: Erst ein echter Export zeigt, ob sie sich im Haus lohnen. Ist der Gewinn gegenüber A bei echten Daten klein, bleibt es bei A, und nur das Ziel wird gebaut.

### 17.6 Etappen

Jede einzeln, jeweils mit eigenem Plan und nur nach Freigabe (wie Kapitel 16):

1. **Ziel:** Einstellung je Raum, Zahlen aus 17.2 in die Dauerberechnung, Tests mit den drei Zielen. Verändert das Verhalten nur, wenn ein Raum ein anderes Ziel als „ausgewogen“ wählt.
2. **Modell-Schnittstelle:** Modell A hinter die Trennung aus 17.1 stellen, ohne das Verhalten zu ändern, Feld `modell` im Protokoll.
3. **Auswertung mit echten Daten:** Export des Hauses durch das Skript laufen lassen, Zahlen aus 17.3 und 17.4 prüfen.
4. **Modelle B und C mit Auswahl:** nur die, die sich in Schritt 3 lohnen.
