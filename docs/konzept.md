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

- **Optional heißt optional.** Außer Raumtemperatur und Raumfeuchte darf jeder Sensor fehlen oder `unavailable`/`unknown` sein. Fehlende Werte landen als `None` im Protokoll, die Logik fällt auf die nächstbeste Regel zurück. Niemals Exceptions, Fehlerzustand oder abgebrochene Abläufe deswegen.
- Nur lokale Berechnung: Die Integration liest vorhandene Entitäten und stellt eigene bereit. Keine Cloud, kein eigener Gerätezugriff.
- Einrichtung und Änderungen komplett über die Oberfläche (Config Flow und Options Flow), kein YAML.
- Der Zustand übersteht Neustarts und das Neuladen der Integration: laufendes Lüften, Warten aufs Schließen, Nachbeobachtung, Protokoll und Lernwerte.
- Code und Kommentare auf Englisch, Oberflächentexte über `translations/` auf Deutsch und Englisch.

## 3. Konfiguration

### 3.1 Haus (einmal)

| Feld                                         | Pflicht | Vorschlag                                                                                                               |
| -------------------------------------------- | ------- | ----------------------------------------------------------------------------------------------------------------------- |
| Außentemperatur                              | nein    | `sensor.carport_temperature`                                                                                            |
| Absolute Außenfeuchte (g/m³)                 | nein    | `sensor.carport_absolute_luftfeuchtigkeit`                                                                              |
| Relative Außenfeuchte                        | nein    | `sensor.carport_humidity` – Ersatz: Fehlt die absolute Feuchte, wird sie aus Temperatur und relativer Feuchte berechnet |
| Wetter-Entität                               | nein    | `weather.forecast_home` – liefert Wind, Böen, Windrichtung, Bewölkung, Zustand                                          |
| Zone                                         | ja      | `zone.home`                                                                                                             |
| Handys (Geräte der Integration `mobile_app`) | ja      | –                                                                                                                       |
| Heizgrenze                                   | ja      | 15 °C                                                                                                                   |

Vorschläge nur vorbelegen, wenn die Entität existiert.

Architektur: bevorzugt ein Haupteintrag (Haus) mit einem Unter-Eintrag je Raum (Config Subentries). Ist das unpraktisch, ein Eintrag je Raum mit gemeinsamen Einstellungen. Die Wahl im Plan begründen.

### 3.2 Raum

| Feld                                        | Pflicht | Bemerkung                                                                               |
| ------------------------------------------- | ------- | --------------------------------------------------------------------------------------- |
| Name, Bereich (Area)                        | ja      | Bereich für die Etagen-Zuordnung                                                        |
| Raumtyp                                     | ja      | belegt die Zielwerte vor (3.3)                                                          |
| Fensterkontakte                             | nein    | 0 … n `binary_sensor`; „offen“ = mindestens einer offen. 0 = Betrieb ohne Kontakt (5.4) |
| Temperatur, Feuchte                         | ja      |                                                                                         |
| VOC, PM2.5, PM10, CO₂                       | nein    |                                                                                         |
| Thermostat (`climate`)                      | nein    | Protokoll, ab Etappe 6 Heizungspause                                                    |
| Raumvolumen m³                              | nein    | 0 = keine Wärmeverlust-Berechnung                                                       |
| Zielwerte                                   | ja      | aus Vorlage, änderbar                                                                   |
| Mindestdauer, Maximaldauer                  | ja      | aus Vorlage                                                                             |
| Max. Öffnungsdauer, Alarm-Mindesttemperatur | ja      | aus Vorlage                                                                             |
| Nachbeobachtung                             | ja      | 30 min                                                                                  |
| Lüftdauer an Außentemperatur anpassen       | ja      | an                                                                                      |
| Countdown-Benachrichtigung                  | ja      | an                                                                                      |

### 3.3 Raumtyp-Vorlagen

| Raumtyp       | T-Untergrenze | T-Obergrenze | Feuchte max | CO₂ max  | Alarm-Mindesttemp. | Mindestdauer | Max. Öffnung |
| ------------- | ------------- | ------------ | ----------- | -------- | ------------------ | ------------ | ------------ |
| Wohnzimmer    | 19 °C         | 24 °C        | 55 %        | 800 ppm  | 17 °C              | 5 min        | 15 min       |
| Schlafzimmer  | 16 °C         | 20 °C        | 55 %        | 700 ppm  | 15 °C              | 5 min        | 15 min       |
| Kinderzimmer  | 19 °C         | 23 °C        | 55 %        | 700 ppm  | 17 °C              | 5 min        | 10 min       |
| Arbeitszimmer | 19 °C         | 24 °C        | 55 %        | 800 ppm  | 17 °C              | 5 min        | 15 min       |
| Küche         | 17 °C         | 25 °C        | 60 %        | 1000 ppm | 16 °C              | 5 min        | 20 min       |
| Bad           | 20 °C         | 26 °C        | 65 %        | 1000 ppm | 18 °C              | 10 min       | 15 min       |
| Sonstiges     | 19 °C         | 24 °C        | 55 %        | 800 ppm  | 16 °C              | 5 min        | 15 min       |

Für alle: VOC max 150 (Sensirion-Index; Einheit wie der Sensor), PM2.5 max 15 µg/m³, PM10 max 45 µg/m³, Maximaldauer 30 min.

## 4. Entitäten je Raum (ein Gerät je Raum)

| Entität                      | Plattform                          | Bedeutung                                                                                                                                   |
| ---------------------------- | ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| Lüften                       | `switch`                           | An = Lüftvorgang läuft. Ohne Kontakt zusätzlich „Fenster gilt als offen“, bis das Schließen bestätigt ist. Ziel des Doppeltipps (`toggle`). |
| Status                       | `sensor` (enum)                    | `idle`, `waiting_for_open`, `airing`, `waiting_for_close`, `observing`                                                                      |
| Fertig um                    | `sensor` (timestamp)               | voraussichtliches Ende, `None` wenn nicht gelüftet wird                                                                                     |
| Restzeit                     | `sensor` (min)                     | dasselbe als Minuten                                                                                                                        |
| Empfohlene Dauer             | `sensor` (min)                     | aktuelle Empfehlung für das Wetter jetzt, auch im Ruhezustand                                                                               |
| Fenster offen                | `binary_sensor` (window)           | Kontakte ODER-verknüpft bzw. Zustand ohne Kontakt                                                                                           |
| Wärmeverlust letzter Vorgang | `sensor` (kWh)                     |                                                                                                                                             |
| Wärmeverlust gesamt          | `sensor` (kWh, `total_increasing`) |                                                                                                                                             |
| Luftwechselrate (gelernt)    | `sensor` (1/h, diagnostic)         |                                                                                                                                             |
| Rückfeuchte-Anteil (gelernt) | `sensor` (%, diagnostic)           |                                                                                                                                             |
| Lüftvorgänge                 | `sensor` (diagnostic)              | Anzahl protokollierter Vorgänge                                                                                                             |
| Fenster ist zu               | `button`                           | nur ohne Kontakt angelegt; bestätigt das Schließen                                                                                          |
| Lernwerte zurücksetzen       | `button` (config)                  |                                                                                                                                             |

## 5. Ablauf (Zustandsautomat)

### 5.1 Start

Lüften wird eingeschaltet. Merken, welcher Benutzer das war (`context.user_id`).

- Mit Kontakt und noch kein Fenster offen: `waiting_for_open`. Wird innerhalb von 2 min kein Fenster geöffnet: Abbruch, Schalter aus, Meldung „kein Fenster geöffnet“. Kein Protokoll.
- Sonst: `airing`. Startzeit, Momentaufnahme `werte_start` und Umgebung (9.1) festhalten.

### 5.2 Lüften (`airing`)

Bewertung bei jeder Zustandsänderung relevanter Sensoren, spätestens alle 30 s. Endbedingungen in dieser Reihenfolge:

1. Schalter aus: Mit Kontakt und Fenster noch offen = Abbruch ohne Protokoll, Wächter übernimmt. Sonst wie 2.
2. Mit Kontakt: alle Fenster zu → Grund `closed` (früh geschlossen). Keine Meldung, direkt Nachbeobachtung.
3. Vor Ablauf der Mindestdauer: weiter.
4. Raumtemperatur < T-Untergrenze → `cold`.
5. Alle Werte im Zielbereich → `done`.
6. Empfohlene Dauer erreicht → `timeout`.

„Im Zielbereich“:

- Jeder vorhandene Wert ≤ Grenzwert. Fehlende oder nicht verfügbare Sensoren werden übersprungen.
- Feuchte zählt nur, solange Lüften sie noch senken kann: absolute Innenfeuchte > absolute Außenfeuchte + 0,5 g/m³. Ohne Außenwert zählt sie immer.
- T-Obergrenze zählt nur, solange es draußen kühler ist als drinnen. Ohne Außenwert zählt sie immer.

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

- Ohne Lernwerte, mit Anpassung an die Außentemperatur: 5 min + 1 min je °C außen, mindestens 5 min, höchstens die Maximaldauer.
- Ohne Außentemperatur oder Anpassung aus: Maximaldauer.
- Mit Lernwerten: siehe 10.3.

## 6. Restzeit-Schätzung

Für jeden noch offenen Wert x mit Asymptote a und Ziel g:

| Wert                 | Asymptote a           | Ziel g                                                                                                                               |
| -------------------- | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| Feuchte              | absolute Außenfeuchte | absolute Feuchte bei der Feuchte-Grenze und aktueller Raumtemperatur; mit Lernwerten zusätzlich um die Rückfeuchte korrigiert (10.3) |
| Temperatur (zu warm) | Außentemperatur       | T-Obergrenze                                                                                                                         |
| CO₂                  | 420 ppm               | Grenzwert                                                                                                                            |
| VOC, PM              | 0                     | Grenzwert                                                                                                                            |

- Feuchte immer als absolute Feuchte rechnen.
- ln(x − a) über die Zeit linear anpassen (alle Messpunkte seit Start, ab 3 Punkten und mindestens 2 min) → Rate n.
- Restzeit je Wert = ln((x − a)/(g − a)) / n. Über alle offenen Werte das Maximum nehmen. Ist der Wert nicht schätzbar (steigt, g ≤ a, zu wenig Punkte), gilt das Vorwissen.
- Vorwissen = empfohlene Dauer minus bisherige Dauer. Das Gewicht der Messung steigt linear von 0 (Minute 2) auf 1 (Minute 10).
- Grenzen: mindestens der Rest der Mindestdauer und 30 s, höchstens der Rest der empfohlenen Dauer.
- „Fertig um“ und den Countdown nur nachstellen, wenn sich das Ende um mehr als 60 s verschiebt.
- Viele Sensoren (z. B. Aqara) melden in Stufen. Nur Zeitpunkte mit Wertänderung als Messpunkte verwenden und robust gegen Stufen bleiben.

## 7. Benachrichtigungen

### 7.1 Empfänger

- Lüft-Meldungen: an die Person, die den Schalter eingeschaltet hat (`user_id` → `person` → deren `device_trackers` → zugehörige `mobile_app`-Geräte aus der Hauskonfiguration). Klappt das nicht (z. B. Start über eine Automation), an alle.
- Alarme (Kapitel 8): an alle.

### 7.2 Countdown (optional)

Tag `<domain>_<raum>_live`. Daten: `live_update: true`, `chronometer: true`, `when` (Unix-Zeit des Endes, `when_relative: false`), `progress` und `progress_max` in Sekunden, `alert_once: true`, `silent: true`, `push.interruption-level: passive`, Icon `mdi:window-open-variant`. Text: „Mindestdauer läuft.“ bzw. „Wartet noch auf: Luftfeuchte, VOC.“ plus „Fertig ca. HH:MM Uhr.“. Am Ende mit `clear_notification` entfernen.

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

| Anlass                                                         | Titel                               | Text                                                                                                                         |
| -------------------------------------------------------------- | ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| Countdown beim Start, Außentemperatur bekannt und Anpassung an | 🪟 {Raum}: Lüften läuft             | Bei {T_außen} °C draußen sind etwa {Minuten} Minuten sinnvoll. Ich melde mich, sobald die Raumluft passt.                    |
| Countdown beim Start, sonst                                    | 🪟 {Raum}: Lüften läuft             | Ich melde mich, sobald die Raumluft wieder passt – spätestens nach {Minuten} Minuten.                                        |
| Countdown-Update in der Mindestdauer                           | 🪟 {Raum}: Lüften läuft             | Mindestdauer läuft. Fertig ca. {HH:MM} Uhr.                                                                                  |
| Countdown-Update danach                                        | 🪟 {Raum}: Lüften läuft             | Wartet noch auf: {offene Werte}. Fertig ca. {HH:MM} Uhr.                                                                     |
| Kein Fenster geöffnet (5.1)                                    | {Raum}: Lüften abgebrochen          | Innerhalb von 2 Minuten wurde kein Fenster geöffnet.                                                                         |
| `done`                                                         | ✅ {Raum}: Lüften fertig            | Die Werte sind wieder im grünen Bereich – das Fenster kann zu.                                                               |
| `done`, weil Außenluft zu feucht oder draußen wärmer           | ✅ {Raum}: Lüften fertig            | Weiteres Lüften bringt gerade nichts – das Fenster kann zu.                                                                  |
| `cold`                                                         | 🥶 {Raum}: Fenster schließen        | Die Temperatur ist unter {T-Untergrenze} °C gefallen – bitte das Fenster schließen.                                          |
| `timeout`                                                      | ⏱️ {Raum}: Lüftdauer erreicht       | Nach {Minuten} Minuten noch nicht im Zielbereich: {offene Werte}. Am besten Fenster schließen und später noch einmal lüften. |
| Hinweis Feuchte (angehängt)                                    |                                     | Die Außenluft ist zu feucht, um die Luftfeuchte weiter zu senken.                                                            |
| Hinweis Temperatur (angehängt)                                 |                                     | Draußen ist es wärmer als drinnen, Lüften kühlt gerade nicht.                                                                |
| Ohne Kontakt (angehängt)                                       |                                     | Danach bitte „Fenster ist zu“ tippen.                                                                                        |
| Zweite Zeile der Ende-Meldung                                  |                                     | Temperatur 21,1 °C · Luftfeuchte 64 % · außen 2 °C · Wärmeverlust ≈ 0,06 kWh                                                 |
| Ohne Kontakt, nicht bestätigt (5.3)                            | 🪟 {Raum}: Fenster noch offen?      | Nach dem Lüften seit über {Minuten} Minuten nicht als geschlossen bestätigt. Ist es zu, bitte „Fenster ist zu“ tippen.       |
| Zu lange offen (8)                                             | 🪟 {Raum}: Fenster noch offen       | Seit über {Minuten} Minuten offen: {Fensternamen}.                                                                           |
| Kühlt aus (8)                                                  | 🥶 {Raum} kühlt aus                 | Nur noch {T_innen} °C (Grenze {Alarm-Mindesttemp.} °C) – noch offen: {Fensternamen}.                                         |
| Alle weg (8)                                                   | 🏠 Fenster offen – niemand zu Hause | Alle haben {Zonenname} verlassen, aber im Raum „{Raum}“ ist noch offen: {Fensternamen}.                                      |
| Kipp-Erkennung (10.3)                                          | 🪟 {Raum}: Fenster nur gekippt?     | Die Luft tauscht sich langsamer aus als sonst. Fenster ganz öffnen?                                                          |

{offene Werte} = Bezeichnungen durch Komma getrennt (Luftfeuchte, VOC, PM2.5, PM10, CO₂, Temperatur). {Fensternamen} = Namen der offenen Kontakte; ohne Kontakt „Fenster (nicht als geschlossen bestätigt)“. Aktion und Button heißen „Fenster ist zu“.

## 8. Fensterwächter (wenn kein Lüftvorgang läuft)

- Mit Kontakt, zu lange offen: Fenster länger als die max. Öffnungsdauer offen und außen kälter als die Heizgrenze (oder kein Außenwert) → Alarm an alle. Einmal je Öffnung.
- Mit Kontakt, kühlt aus: Fenster offen und Raumtemperatur < Alarm-Mindesttemperatur → Alarm an alle. Einmal je Öffnung; erneut erst, wenn die Temperatur zwischendurch wieder 0,5 K über der Grenze war.
- Immer, alle weg: Die Zone fällt auf 0 Personen, während ein Fenster offen ist (ohne Kontakt: Schalter an) → Alarm an alle. Läuft mit Kontakt gerade ein Lüftvorgang, endet er ohne Protokoll.
- Texte siehe 7.5.

## 9. Protokoll

### 9.1 Inhalt

Schema `version: 2`. Gegenüber Version 1 aus dem bisherigen Blueprint-Protokoll neu: `raum_id` (stabile ID des Raums) und `quelle` (`blueprint` | `integration`). Beim Import fehlen diese beiden Felder; `quelle` wird dann gesetzt.

- `raum`, `raum_id`, `person`, `modus` (`kontakt` | `helfer`), `fortgesetzt`, `start`, `ende` (ISO mit Zeitzone), `dauer_s`, `empfohlen_s`, `meldung_nach_s`, `grund` (`done` | `cold` | `timeout` | `closed`), `nachbeobachtung_s`, `unterbrochen`, `ueber_grenze_nach_s`, `volumen_m3`
- `grenzwerte {t_min, t_max, rh, voc, pm25, pm10, co2}`
- `werte_start`, `werte_ende`, `werte_nach`, jeweils `{t, rh, ah, voc, pm25, pm10, co2}`; nur vorhandene Schlüssel
- `umgebung {t_aussen, ah_aussen, wetter, wind, boeen, windrichtung, wind_einheit, bewoelkung, fenster_offen_raum, andere_fenster_offen, andere_fenster_offen_etage, heizung_soll, heizung_aktion, heizung_modus, monat, stunde}`
- `heizung_ende {soll, aktion}`
- `ergebnis {luftwechsel, luftwechsel_pro_h, waerme_kwh, rueckfeuchte_g_m3, rueckfeuchte_anteil, temp_abfall, temp_delle}`

`andere_fenster_offen` zählt die offenen Fenster aller anderen Räume der Integration; `…_etage` nur die auf derselben Etage (Floor des Bereichs).

### 9.2 Speicherung, Ereignis, Import

- Im HA-Store der Integration, je Raum höchstens 1000 Einträge (die ältesten fallen heraus).
- Zusätzlich das HA-Ereignis `<domain>_protokoll` mit demselben Inhalt.
- Import im Options Flow: JSONL-Datei, Vorschlag `/config/lueften/protokoll.jsonl`. Zeilen, die kein JSON sind, überspringen (die File-Integration schreibt Kopfzeilen). Zuordnung über das Feld `raum` zum Raumnamen, im Dialog bestätigen. Dubletten über `raum` + `start` erkennen. Importierte Einträge bekommen `quelle: blueprint`.
- Diagnose-Download: Konfiguration, Lernwerte und die letzten 50 Einträge.

### 9.3 Formeln

- Absolute Feuchte (g/m³) = 216,7 · RH/100 · 6,112 · e^(17,62·T/(243,12+T)) / (273,15+T)
- Luftwechsel N = ln((AH0 − AHa)/(AH1 − AHa)), nur wenn AH0 − AHa ≥ 1, AH1 − AHa > 0,2 und AH0 > AH1. Index 0 = Start, 1 = Schließen, 2 = Ende der Nachbeobachtung, a = außen.
- Luftwechselrate n_h = N · 3600 / dauer_s
- Wärmeverlust kWh = 0,000335 · V · N · ((T0 + T1)/2 − Ta), nur wenn positiv. Das ist nur die Luftwärme; im Bad zu niedrig, weil nasse Flächen nachdampfen.
- Rückfeuchte = AH2 − AH1; Anteil = (AH2 − AH1)/(AH0 − AH1), wenn AH0 − AH1 > 0,3
- Temperaturabfall = T1 − T0; Temperaturdelle = T2 − T0

## 10. Lernmodell (je Raum)

### 10.1 Gültige Einträge

`grund` nicht leer, nicht `fortgesetzt`, `luftwechsel_pro_h` vorhanden und zwischen 0,5 und 60. Einträge mit `modus: helfer` zählen halb (die Schließzeit ist ungenau). Für die Rückfeuchte zusätzlich `unterbrochen = false` und Nachbeobachtung ≥ 20 min.

### 10.2 Parameter

- **Luftwechselrate:** n_h = k · √ΔT (+ c ab 15 gültigen Einträgen), ΔT = mittlere Innentemperatur − Außentemperatur, mindestens 0,5 K. Gewichtete kleinste Quadrate mit Vergessensfaktor (Halbwertszeit 30 Vorgänge), damit sich das Modell an die Jahreszeit anpasst.
- **Ausreißer:** Residuum > 3 × MAD → verwerfen und mitzählen (diagnostic).
- **Rückfeuchte-Anteil r:** gewichteter Mittelwert, auf 0 … 0,8 begrenzt.
- **Temperaturdelle je K ΔT:** gewichteter Mittelwert (Anzeige, später Heizung).
- Wind (Wetter-Entität), Querlüften (`fenster_offen_raum` > 1) und andere offene Fenster auf derselben Etage erst ab etwa 30 gültigen Einträgen als zusätzliche Terme, in Etappe 6.

### 10.3 Anwendung

- Ab 5 gültigen Einträgen. Erwartete Rate n̂ = Modell, gemischt mit dem Wert aus der Faustregel. Gewicht des Modells m/(m + 5) bei m gültigen Einträgen.
- Feuchte-Ziel mit Rückfeuchte: AH_ziel = (AH_grenze − r · AH0) / (1 − r), höchstens AH_grenze, mindestens AH_außen + 0,5. Damit bleibt die Feuchte auch nach dem Wiederanstieg unter der Grenze (Bad: kein zweites Lüften).
- Empfohlene Dauer = Maximum über die offenen Werte von ln((x0 − a)/(g − a)) / n̂, begrenzt auf Mindestdauer … Maximaldauer. Ist ein Ziel unerreichbar (g ≤ a): Maximaldauer, der Wert zählt nicht.
- Das Vorwissen der Restzeit (Kapitel 6) ist diese Dauer.
- Kipp-Erkennung (Etappe 6): Liegt die gemessene Rate nach 3 min unter 0,4 · n̂, Hinweis „Fenster ganz öffnen?“ an die lüftende Person, einmal je Vorgang.

## 11. Heizung (Etappe 6)

Optional je Raum, Standard aus: Thermostat während des Lüftens pausieren. Beim Start den `hvac_mode` merken und `off` setzen; nach dem Schließen wiederherstellen, auch nach einem Neustart. Nie einen Modus wiederherstellen, den der Benutzer zwischenzeitlich selbst geändert hat.

## 12. Nicht-Ziele (vorerst)

Keine Steuerung von Fenstern oder Lüftern, keine Cloud, keine YAML-Konfiguration, keine eigene Dashboard-Karte.

## 13. Etappen und Abnahme

1. **Grundgerüst:** Config und Options Flow (Haus, Räume, Raumtyp-Vorlagen), ein Gerät je Raum, Schalter „Lüften“, Binärsensor „Fenster offen“. Abnahme: Raum per Oberfläche anlegen, ändern, löschen; Flow-Tests grün.
2. **Entitäten:** Status, Fertig um, Restzeit, Empfohlene Dauer (Faustregel), Button „Fenster ist zu“.
3. **Lüftlogik:** Zustandsautomat, Restzeit-Schätzung, Benachrichtigungen, Fensterwächter, Wiederaufnahme nach Neustart. Abnahme: Testszenarien T1–T11 grün; Verhalten wie in Kapitel 5–8.
4. **Protokoll:** Store, Ereignis, JSONL-Import, Diagnose, Wärmeverlust-Sensoren. Abnahme: T12.
5. **Lernmodell:** Kapitel 10 außer Kipp-Erkennung, gelernte Sensoren, Reset-Button. Abnahme: Tests mit erfundenen Lüftkurven, deren Parameter bekannt sind.
6. **Feinschliff:** Heizungspause, Kipp-Erkennung, Wind und Querlüften im Modell.
7. **Veröffentlichung:** README, `brand/icon.png`, GitHub Actions für hassfest und HACS-Validierung, Release.

## 14. Testszenarien

| Nr. | Szenario                                                                                   | Erwartung                                                                                                                                           |
| --- | ------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| T1  | Bad ohne Kontakt, außen 2 °C / 4,6 g/m³, Feuchte 82 % → 64 % in 7 min, Feuchte-Grenze 65 % | `done` nach 7 min, Meldung mit Aktion; Bestätigung nach 9 min bei 21,1 °C / 64 %, danach 30 min Nachbeobachtung; Protokoll mit `luftwechsel` ≈ 0,57 |
| T2  | Zimmer mit Kontakt, VOC 210 → 160 (Grenze 150), Fenster nach 8 min zu                      | `closed`, keine Ende-Meldung, Protokoll ohne `meldung_nach_s`                                                                                       |
| T3  | Sommer: absolute Außenfeuchte höher als innen, Feuchte über Grenze                         | `done` mit Hinweis „Außenluft zu feucht“                                                                                                            |
| T4  | Draußen wärmer als drinnen, Raum über T-Obergrenze                                         | `done` mit Hinweis „draußen wärmer“                                                                                                                 |
| T5  | Alle Außensensoren `unavailable`                                                           | Empfohlene Dauer = Maximaldauer, keine Fehler, Protokoll mit `None`                                                                                 |
| T6  | Raumtemperatur fällt unter T-Untergrenze                                                   | `cold`                                                                                                                                              |
| T7  | Empfohlene Dauer erreicht, Feuchte und VOC noch zu hoch                                    | `timeout`, Meldung nennt „Luftfeuchte, VOC“                                                                                                         |
| T8  | Mit Kontakt eingeschaltet, kein Fenster geöffnet                                           | nach 2 min Abbruch mit Meldung, kein Protokoll                                                                                                      |
| T9  | Neustart während `airing` und während `observing`                                          | wird fortgesetzt, `fortgesetzt = true`                                                                                                              |
| T10 | Letzte Person verlässt die Zone bei offenem Fenster                                        | Alarm an alle                                                                                                                                       |
| T11 | Start durch Benutzer A mit eigenem Handy; Start durch eine Automation                      | Meldungen nur an A; bei der Automation an alle                                                                                                      |
| T12 | Import einer JSONL mit zwei Kopfzeilen, einer Dublette und einem unbekannten Raum          | Kopfzeilen übersprungen, Dublette ignoriert, unbekannter Raum im Dialog zugeordnet oder verworfen                                                   |

## 15. Umgebung des Entwicklers (Hinweise)

- Außenluft vom Carport-Sensor; Wind nur aus der Wetter-Integration.
- Noch kein CO₂-Sensor im Haus; die meisten Räume haben Aqara-Sensoren (Stufen, verzögert).
- Wohnzimmer und eigenes Zimmer: Fußbodenheizung über die HACS-Integration Smart Thermostat (PID).
- Eine File-Integration schreibt das bisherige Blueprint-Protokoll nach `/config/lueften/protokoll.jsonl`.
