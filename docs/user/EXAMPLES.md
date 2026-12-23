# Beispiele

Fertige Beispiele für das Dashboard, ein Skript und Automationen. Die Entitäts-IDs sind Beispiele: Deine heißen je nach Bereich und Sprache anders. Die genauen IDs stehen unter **Einstellungen** > **Geräte & Dienste** > **Entitäten**. Ersetze sie überall, wo sie vorkommen.

Verwendet werden diese Beispiel-IDs:

| Entität                              | Beispiel-ID                                |
| ------------------------------------ | ------------------------------------------ |
| Schalter **Lüften** im Bad           | `switch.bad_lueftung_lueften`              |
| Schalter **Lüften** im Wohnzimmer    | `switch.wohnzimmer_lueftung_lueften`       |
| Schalter **Lüften** im Schlafzimmer  | `switch.schlafzimmer_lueftung_lueften`     |
| Sensor **Status** im Bad             | `sensor.bad_lueftung_status`               |
| Sensor **Restzeit** im Bad           | `sensor.bad_lueftung_restzeit`             |
| Sensor **Fertig um** im Bad          | `sensor.bad_lueftung_fertig_um`            |
| Binärsensor **Fenster offen** im Bad | `binary_sensor.bad_lueftung_fenster_offen` |
| Luftfeuchte-Sensor im Bad (eigener)  | `sensor.bad_luftfeuchte`                   |

## Dashboard: Doppeltipp auf ein Fenster-Symbol

Eine Kachel mit Fenster-Symbol. Ein einfacher Tipp zeigt Details, erst der Doppeltipp schaltet **Lüften** um. So startet niemand versehentlich einen Vorgang.

```yaml
type: tile
entity: switch.bad_lueftung_lueften
name: Bad lüften
icon: mdi:window-open-variant
tap_action:
  action: more-info
double_tap_action:
  action: toggle
hold_action:
  action: more-info
```

Mehrere Räume nebeneinander, jeweils mit Doppeltipp:

```yaml
type: grid
columns: 3
square: false
cards:
  - type: tile
    entity: switch.bad_lueftung_lueften
    name: Bad
    icon: mdi:window-open-variant
    tap_action:
      action: more-info
    double_tap_action:
      action: toggle
  - type: tile
    entity: switch.wohnzimmer_lueftung_lueften
    name: Wohnzimmer
    icon: mdi:window-open-variant
    tap_action:
      action: more-info
    double_tap_action:
      action: toggle
  - type: tile
    entity: switch.schlafzimmer_lueftung_lueften
    name: Schlafzimmer
    icon: mdi:window-open-variant
    tap_action:
      action: more-info
    double_tap_action:
      action: toggle
```

Soll das Symbol zeigen, ob das Fenster offen ist, nimm statt des Schalters den Sensor **Fenster offen** für die Anzeige und rufe den Schalter über die Aktion auf:

```yaml
type: tile
entity: binary_sensor.bad_lueftung_fenster_offen
name: Bad
tap_action:
  action: more-info
double_tap_action:
  action: perform-action
  perform_action: switch.toggle
  target:
    entity_id: switch.bad_lueftung_lueften
```

Der Doppeltipp ist eine Funktion der Karte, nicht der Integration. Für Räume ohne Fensterkontakt bedeutet er während des Lüftens „Fenster ist zu“.

## Dashboard: Restzeit nur während des Lüftens

Eine Entities-Karte mit dem Schalter und dem Status. „Fertig um“ (als Uhrzeit) und „Restzeit“ erscheinen nur, solange der Status `airing` („Lüftet“) ist.

```yaml
type: entities
title: Bad
entities:
  - entity: switch.bad_lueftung_lueften
    name: Lüften
  - entity: sensor.bad_lueftung_status
    name: Status
  - type: conditional
    conditions:
      - condition: state
        entity: sensor.bad_lueftung_status
        state: airing
    row:
      entity: sensor.bad_lueftung_fertig_um
      name: Fertig um
      format: time
  - type: conditional
    conditions:
      - condition: state
        entity: sensor.bad_lueftung_status
        state: airing
    row:
      entity: sensor.bad_lueftung_restzeit
      name: Restzeit
```

Ist das Ende unbekannt (die empfohlene Dauer ist um, die Werte sind aber noch nicht im Ziel), zeigen beide Zeilen „Unbekannt“.

## Skript: Alle Räume lüften

Schaltet **Lüften** in allen Räumen ein. In Räumen mit Fensterkontakt wartet der Assistent 2 Minuten darauf, dass du das Fenster öffnest, sonst bricht er dort ab. Da das Skript die Vorgänge startet, gehen die Meldungen an alle Handys aus der Hauseinrichtung.

```yaml
script:
  alle_raeume_lueften:
    alias: Alle Räume lüften
    icon: mdi:window-open-variant
    mode: single
    sequence:
      - action: switch.turn_on
        target:
          entity_id:
            - switch.bad_lueftung_lueften
            - switch.wohnzimmer_lueftung_lueften
            - switch.schlafzimmer_lueftung_lueften
```

Das Skript lässt sich unter **Einstellungen** > **Automatisierungen & Szenen** > **Skripte** auch in der Oberfläche anlegen. Eine Kachel dafür:

```yaml
type: tile
entity: script.alle_raeume_lueften
name: Alle lüften
tap_action:
  action: toggle
```

## Automationen

### Bad lüften, wenn es zu feucht ist

Startet **Lüften** im Bad, sobald die Feuchte fünf Minuten über 75 % liegt (zum Beispiel nach dem Duschen) und gerade nicht gelüftet wird. Der Assistent meldet dann aufs Handy, wann das Fenster wieder zu kann. Ohne Fensterkontakt bleibt es dabei, dass du das Schließen bestätigst.

```yaml
automation:
  - alias: "Bad lüften bei hoher Feuchte"
    triggers:
      - trigger: numeric_state
        entity_id: sensor.bad_luftfeuchte
        above: 75
        for:
          minutes: 5
    conditions:
      - condition: state
        entity_id: sensor.bad_lueftung_status
        state: idle
    actions:
      - action: switch.turn_on
        target:
          entity_id: switch.bad_lueftung_lueften
```

Der Zustand `idle` ist die technische Entsprechung von „Ruhe“. Der Sensor **Status** zeigt in der Oberfläche den deutschen Namen, in Automationen gilt der Wert `idle`.

### Morgens ans Lüften erinnern

Schickt jeden Morgen um 7:30 Uhr eine Erinnerung, wenn jemand zu Hause ist und es draußen nicht frostig ist.

```yaml
automation:
  - alias: "Morgens ans Lüften erinnern"
    triggers:
      - trigger: time
        at: "07:30:00"
    conditions:
      - condition: numeric_state
        entity_id: zone.home
        above: 0
      - condition: numeric_state
        entity_id: sensor.outdoor_temperature
        above: -5
    actions:
      - action: notify.notify
        data:
          title: "🪟 Zeit zum Lüften"
          message: "Schlafzimmer und Bad durchlüften? Doppeltipp auf das Fenster-Symbol im Dashboard."
```

Passe `sensor.outdoor_temperature` und `notify.notify` an deine Außentemperatur und deinen Benachrichtigungsdienst an.

### Melden, wenn ein Lüftvorgang die Maximaldauer erreicht hat

Reagiert auf das Ereignis, das jeder Vorgang auslöst. Endet das Lüften mit `timeout`, kamen die Werte nicht in den Zielbereich. Die Automation legt dafür eine Mitteilung im Benachrichtigungsbereich von Home Assistant an.

```yaml
automation:
  - alias: "Lüften hat nicht gereicht"
    triggers:
      - trigger: event
        event_type: lueftassistent_protokoll
        event_data:
          grund: timeout
    actions:
      - action: persistent_notification.create
        data:
          title: "Lüften im Raum {{ trigger.event.data.raum }} hat nicht gereicht"
          message: >-
            Nach {{ (trigger.event.data.dauer_s / 60) | round(0) }} Minuten
            waren die Werte noch nicht im Zielbereich. Vielleicht
            später noch einmal lüften.
```

## Weiterführende Seiten

- [Erste Schritte](GETTING_STARTED.md): Installation, Einrichtung, Bedienung, Fehlersuche
- [Einstellungen](CONFIGURATION.md): Alle Felder, Voreinstellungen und Aktionen
