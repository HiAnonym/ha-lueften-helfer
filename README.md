# Lüftassistent

> [!WARNING]
> **Personal project, AI-generated, no warranty and no support.** This integration was written almost entirely by an AI coding agent for one household. Use it at your own risk. Issues and pull requests may go unanswered.

<!-- ha-marketplace:exclude-start -->

[![GitHub Release][releases-shield]][releases]
[![License][license-shield]](LICENSE)
[![Checks][checks-shield]][checks]

<!-- ha-marketplace:exclude-end -->

Lüftassistent is a Home Assistant custom integration that helps you air your rooms properly: long enough to get the air back into range, short enough not to waste heat. You start airing a room with a switch, and Lüftassistent watches the room's sensors, tells your phone when the window can be closed, guards windows that stay open, and logs every run.

## Why

Fixed rules such as "air for 10 minutes" fit no room well. A small bathroom with wet tiles behaves differently from a large living room, and both behave differently at −5 °C than at 15 °C. Lüftassistent therefore starts every room with a simple rule of thumb and then learns from each run how quickly that room's air is exchanged and how much moisture comes back after the window is closed. The recommended duration follows from what the room has learned, not from a fixed table.

The learning model is deliberately simple: each room learns exactly two numbers. The log keeps all measurements, so finer models could be added later and learn from past runs.

## Use cases

- **Bathroom after a shower:** humidity is high and comes back from wet tiles and towels. Lüftassistent airs until the humidity stays below the limit even after the return, and learns how much comes back in this bathroom.
- **Kitchen after cooking:** humidity, VOC or particulates are too high; airing ends as soon as they are back in range.
- **Bedroom in the morning:** the air is often fine already. Lüftassistent then does a short fresh-air airing that exchanges the room's air once, and warns if the window is forgotten and the room cools down.
- **Leaving the house:** if everyone leaves with a window still open, all phones get an alarm.
- **Rooms without window contacts:** the switch stands in for the contact; a notification action confirms closing.

## What it does

- **Airing with a switch.** Turn on the room's **Airing** switch, for example with a double tap on a dashboard tile. With a window contact, Lüftassistent waits up to 2 minutes for a window to open; otherwise it cancels and tells you.
- **Knows when the window can close.** While airing, it checks temperature and humidity and, where available, VOC, PM2.5, PM10 and CO₂ against the room's target values. Airing ends when all values are in range, when the room gets too cold, when the recommended duration is over (if the air was already fine at the start), or when the maximum duration is reached.
- **Takes the outside air into account.** Humidity only counts while airing can still lower it, and the upper temperature limit only counts while it is cooler outside than inside. In rooms where moisture returns after closing, such as bathrooms and kitchens, the humidity target is lowered by the learned share, so the room stays below the limit afterwards.
- **Countdown and end notification on your phone**, sent to the person who started airing.
- **Window guard.** While no airing runs, it alerts everyone when a window stays open too long while it is cold outside, when the room cools below an alarm temperature, or when everyone has left home with a window still open.
- **Observation after closing.** For 30 minutes after the window closes, it records how temperature and humidity recover. That is what the room learns from.
- **Log, calendar and export** of every run, including an estimate of the heat lost with the exchanged air.
- **Survives restarts.** A running airing, the observation, the window guard, the log and the learned values continue after a restart or reload.

Rooms without a window contact are supported. The **Airing** switch then also stands for "window open", and you confirm closing with the **Window is closed** button or the action in the notification.

## Requirements

- Home Assistant 2026.12 or newer, which has the Marketplace built in.
- Per room: a temperature sensor and a humidity sensor. VOC, PM2.5, PM10 and CO₂ sensors, window contacts (binary sensors with the device class window, door or opening), a thermostat and the room volume are optional.
- The Home Assistant Companion app on the phones that should get notifications. They are picked as devices of the Mobile App integration.
- A zone that counts as home, usually `zone.home`.
- Optional, strongly recommended: an outdoor temperature sensor and an outdoor humidity sensor, either absolute in g/m³ or relative, from which the absolute humidity is calculated. Without an outdoor temperature, airing always runs to the maximum duration and the outdoor-based checks are skipped.
- Optional: a weather entity. Wind, gusts, wind direction, cloud cover and condition are stored in the log only; they do not change the airing.
- Areas in Home Assistant. A room is exactly one area, and its sensors are suggested from the devices in that area.

## Installation

The integration is installed as a custom repository in the Marketplace. It is not part of any default catalog.

<!-- ha-marketplace:exclude-start -->

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=HiAnonym&repository=ha-lueften-helfer&category=integration)

The button opens this repository in the Marketplace of your Home Assistant. Without it, go to **Settings** > **Marketplace**, open the menu in the top right, select **Custom repositories**, enter `https://github.com/HiAnonym/ha-lueften-helfer` and pick the type **Integration**.

<!-- ha-marketplace:exclude-end -->

1. Open **Lüftassistent** in the Marketplace.
2. While only beta versions exist, turn on **Pre-release** before you download. Betas are GitHub pre-releases; without the switch, the Marketplace offers the latest commit instead of a release, and the installation fails. The version shown must be a release such as `v0.3.1-beta.1`, not a commit hash.
3. Select **Download**, then restart Home Assistant.

Updates work the same way: open the entry, check **Pre-release**, download the new version and restart.

<!-- ha-marketplace:exclude-start -->

<details>
<summary><strong>Manual installation</strong></summary>

1. Download `lueftassistent.zip` from the [latest release][releases].
2. Unpack it into a new folder `custom_components/lueftassistent/` in your Home Assistant configuration directory. Its files are at the root of the archive.
3. Restart Home Assistant.

</details>

<!-- ha-marketplace:exclude-end -->

## Setup

Everything is set up in the UI; there is no YAML configuration.

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=lueftassistent)

Or go to **Settings** > **Devices & services** > **Add integration** and search for "Lüftassistent".

### The house, once

| Field                                    | Required | Description                                                                                                                           |
| ---------------------------------------- | -------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| **Outdoor temperature**                  | no       | Sensor for the temperature outside                                                                                                    |
| **Outdoor absolute humidity (g/m³)**     | no       | Sensor for the absolute humidity outside                                                                                              |
| **Outdoor relative humidity**            | no       | Used to calculate the absolute humidity when no absolute sensor is set                                                                |
| **Weather**                              | no       | Weather entity; its values go into the log                                                                                            |
| **Zone**                                 | yes      | The zone that counts as home                                                                                                          |
| **Phones**                               | yes      | Mobile App devices that receive notifications; at least one                                                                           |
| **Heating limit (°C)**                   | yes      | Below this outdoor temperature an open window is a problem; default 15 °C                                                             |
| **Keep a readable copy of the protocol** | yes      | Appends each run as one line to `lueftassistent/protokoll.jsonl`; on by default                                                       |
| **Record openings without a start**      | yes      | Logs when a window with a contact is opened and nobody started airing; also the source for learning from such openings; on by default |
| **Minimum opening time**                 | yes      | A shorter opening is logged as a short opening and does not count as airing; default 1 minute                                         |
| **Buffer before a start**                | yes      | A run started within this time after the window was opened begins at the opening; default 30 seconds                                  |

Change these later under **Settings** > **Devices & services** > **Lüftassistent** > **Configure** > **House settings**.

### Rooms, one per area

Select **Add room** on the integration's page. The dialog has four pages:

1. **Area.** A room is exactly one area and takes its name. Each area can be a room only once.
2. **Room type and name.** The type is suggested from the area's name (bathroom, kitchen, otherwise other) and pre-fills the target values. An optional different name is used in notifications, the log and repair issues.
3. **Sensors.** Pre-filled from the area: a sensor belongs to it if the sensor or its device is assigned to the area. Disabled and hidden entities are left out. All window contacts of the area are suggested. Only temperature and humidity are required.
4. **Target values and behavior.** Pre-filled from the room type and editable.

| Room type       | Lower temp. | Upper temp. | Humidity max | CO₂ max  | Alarm temp. | Max. open | Return moisture (start) |
| --------------- | ----------- | ----------- | ------------ | -------- | ----------- | --------- | ----------------------- |
| Living room     | 19 °C       | 24 °C       | 55 %         | 800 ppm  | 17 °C       | 15 min    | 0                       |
| Bedroom         | 16 °C       | 20 °C       | 55 %         | 700 ppm  | 15 °C       | 15 min    | 0                       |
| Children's room | 19 °C       | 23 °C       | 55 %         | 700 ppm  | 17 °C       | 10 min    | 0                       |
| Office          | 19 °C       | 24 °C       | 55 %         | 800 ppm  | 17 °C       | 15 min    | 0                       |
| Kitchen         | 17 °C       | 25 °C       | 60 %         | 1000 ppm | 16 °C       | 20 min    | 0.1                     |
| Bathroom        | 20 °C       | 26 °C       | 65 %         | 1000 ppm | 18 °C       | 15 min    | 0.3                     |
| Other           | 19 °C       | 24 °C       | 55 %         | 800 ppm  | 16 °C       | 15 min    | 0                       |

All room types also use VOC max 150 (in the sensor's unit), PM2.5 max 15 µg/m³, PM10 max 45 µg/m³, a maximum duration of 30 minutes and an observation of 30 minutes. The return moisture is not a setting; it is where learning starts.

Edit or delete a room from the menu next to it. Changes to target values apply at once, without disturbing a running airing.

## Entities

Each room gets one device named **Ventilation** (German: "Lüftung"). Home Assistant puts the area in front of entity IDs, so they look like `switch.bathroom_ventilation_airing`. Names follow the language of Home Assistant; the integration ships English and German.

| Entity                                  | Type                           | Meaning                                                                                                                                                |
| --------------------------------------- | ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Airing**                              | switch                         | On while a run is active. Without a window contact it also stands for "window open" until closing is confirmed.                                        |
| **Status**                              | sensor (enum)                  | Idle, Waiting for window, Ventilating, Waiting for window to close, Observing. Attributes: values still too high, end reason, hints, fresh-air airing. |
| **Done at**                             | sensor (timestamp)             | Expected end of airing; empty when not airing or when the end is unknown                                                                               |
| **Remaining time**                      | sensor (min)                   | The same as a countdown in minutes                                                                                                                     |
| **Recommended duration**                | sensor (min)                   | Duration for the current weather, also while idle                                                                                                      |
| **Window open**                         | binary sensor (window)         | On if at least one contact is open; without a contact, the switch state; unknown while a contact is unavailable                                        |
| **Window is closed**                    | button                         | Only in rooms without a window contact; confirms closing                                                                                               |
| **Heat loss of last run**               | sensor (kWh)                   | Estimated heat lost with the exchanged air; needs the room volume                                                                                      |
| **Heat loss total**                     | sensor (kWh, total increasing) | Sum of all runs; keeps counting when old log entries drop out                                                                                          |
| **Ventilation runs**                    | sensor (diagnostic)            | Number of logged runs                                                                                                                                  |
| **Ventilation without a start**         | sensor (diagnostic)            | Only in rooms with a window contact; number of logged openings nobody started a run for, short openings and the last one as attributes                 |
| **Last ventilation**                    | sensor (timestamp)             | End of the last run, its key data as attributes                                                                                                        |
| **Ventilation runs**                    | calendar                       | Each run as an event from start to end, key data in the description                                                                                    |
| **Learned air exchange rate**           | sensor (1/h, diagnostic)       | Expected rate at the current temperatures; the learned factor k as an attribute, with a window contact also in both versions                           |
| **Learned return moisture share**       | sensor (%, diagnostic)         | Share of the removed moisture that comes back after closing                                                                                            |
| **Learn from openings without a start** | switch (configuration)         | Only in rooms with a window contact; whether openings nobody started a run for take part in the learned air exchange; on by default                    |
| **Reset learned values**                | button (configuration)         | Resets the learned values to their start values; the log is kept                                                                                       |

The house gets a device of its own, named like the entry; the room devices are connected through it. It has one more button, **Export protocol**.

### How the duration is learned

Until a room has 3 valid runs (openings without a start can count too, see below), the recommended duration is the rule of thumb: 5 minutes plus 1 minute per °C outside, at least 1 minute, at most the maximum duration. After that it is calculated from the room's learned air exchange factor and the current difference between indoor and outdoor temperature. Each new valid run moves the learned values as a running mean; after the first few runs each new run counts 20 %, so the room follows the seasons. Runs resumed after a restart do not count, and runs in rooms without a contact count half, because their closing time is less precise.

In rooms with a window contact, openings nobody started a run for can teach the air exchange as well. The factor is always calculated twice, from started runs alone and together with those openings, and the switch **Learn from openings without a start** decides which one is used. Switching takes effect at once and loses nothing. With recording turned off in the house settings, no new openings are added; those already logged keep counting. Such an opening counts half, and only when it lasted between 3 minutes and the room's maximum duration and the humidity dropped measurably. A contact cannot tell a tilted window from an open one, so turn the switch off for a room whose window is mostly tilted.

### How data is updated

Lüftassistent does not poll anything. It reacts to state changes of the sensors set up for a room and, while airing, evaluates at least every 30 seconds. The recommended duration follows the current outdoor temperature. Learned values change only at the end of a run or an opening without a start, after the observation.

## Notifications

Notifications go to the Companion app on the phones chosen in the house setup.

- **Who gets them:** airing notifications go to the person who turned on the switch (user, then person, then their device trackers, then their phones). If that does not resolve, for example when an automation started the run, they go to all phones. Alarms always go to all phones.
- **Countdown** while airing, optional per room: a live update with a chronometer and a progress bar, silently updated once a minute and removed at the end. If it is swiped away, it comes back right away while the room is airing. Once the estimate has run out, it shows a full bar and "Taking a little longer" instead of a negative timer.
- **End notification** with the reason (done, too cold, maximum duration reached), current values, outdoor temperature and heat loss so far. Without a window contact it carries the action **Window is closed**.
- **Cancelled:** no window was opened within 2 minutes.
- **Alarms** from the window guard: open too long, room cooling down, everyone left home. Without a contact there is a one-time reminder when closing was not confirmed.
- **Repair issues** in Home Assistant when a window contact has been unavailable for more than an hour, when a room or outdoor sensor has not existed for more than an hour (deleted or renamed), or when a phone from the house setup has had no notify service for more than an hour. They clear themselves when the cause is gone. There are none for the weather entity, the zone or the thermostat.

Texts are in German or English, following the language of Home Assistant.

## Log and export

- Every run is stored in the integration's storage, at most 1000 entries per room, plus 500 openings without a start and 500 short openings in a list of their own. It is part of every Home Assistant backup.
- Every run fires the event `lueftassistent_protokoll` with the full entry, adds a logbook entry and appears in the room's calendar.
- Optionally, every run is appended as a JSON line to `lueftassistent/protokoll.jsonl` in the configuration directory, as a readable copy.
- Openings nobody started a run for are logged too, in rooms with a window contact. They are kept in a list of their own and change neither the runs, the calendar nor the heat loss; no event is fired. Whether the room learns from them is up to a switch per room. In the copy and the export, the field `art` tells them apart: `gestartet` (started run), `beobachtet` (opening without a start) and `kurz` (shorter than the minimum opening time).
- The action `lueftassistent.export`, for administrators only, writes the log as CSV or JSONL to `lueftassistent/export/` in the configuration directory, filtered by room and period. The CSV uses semicolons, decimal commas, UTF-8 with BOM and local times without microseconds, so spreadsheet programs open it correctly. If the file cannot be written, the action and the button show a translated error. Deleted rooms are included.
- The **Export protocol** button creates the CSV and shows a notification with a download link that is valid for 15 minutes and requires login.
- **Import** under **Configure** > **Import protocol** reads a JSONL file: an export of this integration or the log of the automation blueprint this integration replaces. Duplicates are skipped, and the room's learned values are recalculated right away.
- **Diagnostics** contain the configuration, the learned values, the last 50 entries and the last 50 openings without a start.

```yaml
action: lueftassistent.export
data:
  room: Bathroom
  format: csv
```

## Data and privacy

- All calculation happens locally in Home Assistant. The integration talks to no cloud service and to no device of its own; it only reads existing entities and provides its own.
- Notifications are sent through the notify services of the Companion app, the same way as any other Home Assistant notification. They contain the room name and measured values.
- The log stays in Home Assistant's storage and, if enabled, in the readable copy in the configuration directory. Diagnostics contain the configuration, the learned values and recent log entries; review them before sharing.

## Known limitations

- Rooms without a window contact wait until closing is confirmed. After 6 hours without confirmation the run ends without a log entry.
- With a window contact, waiting for the window to close ends after 4 hours without a log entry.
- If a room reports no reading at all after the start, it counts as done after one minute, because missing values are skipped.
- Without a phone in the house setup, or without a working notify service of the Companion app, no notifications are sent; a warning is logged and airing continues.
- The heat loss only covers the heat in the air. In bathrooms it is too low, because wet surfaces keep evaporating.
- The thermostat and the weather entity are only recorded in the log. The integration does not pause the heating and does not use wind or weather.
- Until a room has learned its own values, the rule of thumb reaches the maximum duration quickly in warm weather.
- Adding or deleting a room reloads the integration. Airings running in other rooms resume from storage and are marked as resumed.
- One house setup per Home Assistant instance. A room is exactly one area, and each area can be one room only.
- Notifications only reach phones with the Companion app (`notify.mobile_app_*` services) that are chosen in the house setup.
- The learned duration needs 3 valid runs per room, counting openings without a start while their switch is on; until then the rule of thumb applies.
- The log copy and the exports are written to the configuration directory.
- No control of windows or fans, and no dashboard card of its own.
- So far tested with automated tests and time-lapse simulations only, not yet with real sensors.

Planned, not built: a remaining-time estimate from the measured curve, pausing the heating while airing, cross ventilation and wind in the model, converting heat loss into costs, and a dedicated panel. They are collected in [`docs/konzept.md`](docs/konzept.md) (German) and built only when needed.

## Troubleshooting

- **The Marketplace offers a commit instead of a version:** turn on **Pre-release** in the entry and pick the version again.
- **No notifications:** check that the phone is listed under **Phones** in the house settings and that its `notify.mobile_app_…` service works under **Developer tools** > **Actions**. A warning in the Home Assistant log names the problem.
- **Nothing happens after turning on Airing:** with a window contact, Lüftassistent waits 2 minutes for a window to open and then cancels. Check that **Window open** turns on.
- **Airing ends after about a minute:** the room reported no readings. Check its temperature and humidity sensors.
- **Airing always runs to the maximum duration:** no outdoor temperature is set up, or the room has not learned enough yet.
- **Learned values stay empty:** a run only counts if it was not resumed after a restart, the air exchange could be measured, and the indoor-outdoor difference was at least 2 K. Return moisture also needs an uninterrupted observation of at least 20 minutes.
- **Window open shows unknown:** a window contact is unavailable. After an hour a repair issue appears.
- **A repair issue reports a missing sensor or phone:** pick the right sensor in the room (**Edit room**) or in the house settings (**Configure**), or check the Companion app on the phone. The issue clears itself.
- **More detail:** download the diagnostics from the integration's three-dot menu, or turn on debug logging with **Enable debug logging** on the integration's page.

## Removal

1. Go to **Settings** > **Devices & services** > **Lüftassistent**.
2. To remove a single room, delete it from the menu next to it. To remove everything, open the three-dot menu of the entry and select **Delete**.
3. To uninstall the code, open **Lüftassistent** in the Marketplace, select **Remove** and restart Home Assistant. After a manual installation, delete `custom_components/lueftassistent/` and restart.
4. If you no longer need them, delete the folder `lueftassistent/` in the configuration directory. It holds the readable copy of the log and the exports; the integration does not remove it.

What happens to the data:

- **Deleting a room** removes its device, entities and learned values. Its log is kept as a deleted room and stays in the export.
- **Deleting the integration** leaves its stored log in Home Assistant's storage. If you set it up again later, the old rooms show up as deleted rooms in the export.

## Further documentation

- User guides in German: [getting started](docs/user/GETTING_STARTED.md), [settings](docs/user/CONFIGURATION.md), [examples](docs/user/EXAMPLES.md)
- [Specification](docs/konzept.md) and [project status](docs/STATUS.md), in German

<!-- ha-marketplace:exclude-start -->

## Development

Development notes are in [`CONTRIBUTING.md`](CONTRIBUTING.md), the rules for AI agents in [`AGENTS.md`](AGENTS.md) and the architecture in [`docs/development/ARCHITECTURE.md`](docs/development/ARCHITECTURE.md).

<!-- ha-marketplace:exclude-end -->

## AI-assisted development

> [!NOTE]
> **Transparency notice:** This integration was written almost entirely by an AI coding agent (Claude). AI assistance by itself neither guarantees nor rules out software quality. The fields below say what was checked and what was not. See [`AI_POLICY.md`](AI_POLICY.md).
>
> - **AI assistance:** predominant
> - **Human review:** changes go through pull requests that the maintainer merges; no complete line-by-line review
> - **Automated tests:** unit, flow and configuration tests, plus time-lapse scenarios of the specification's test cases; coverage is not published
> - **Real-device testing:** not yet with real sensors, according to [`docs/STATUS.md`](docs/STATUS.md)
> - **Work behind it:** a personal project for a single household, young, with no long operating history
> - **Maturity and known limitations:** beta, see above

## License and credits

MIT License, see [LICENSE](LICENSE). Based on [ha-integration-blueprint](https://github.com/jpawlowski/ha-integration-blueprint).

[checks]: https://github.com/HiAnonym/ha-lueften-helfer/actions/workflows/lint.yml
[checks-shield]: https://img.shields.io/github/actions/workflow/status/HiAnonym/ha-lueften-helfer/lint.yml?branch=main&label=checks&style=for-the-badge
[license-shield]: https://img.shields.io/github/license/HiAnonym/ha-lueften-helfer.svg?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/HiAnonym/ha-lueften-helfer.svg?style=for-the-badge
[releases]: https://github.com/HiAnonym/ha-lueften-helfer/releases
