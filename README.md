# Lüftassistent

> [!WARNING]
> **Personal project, AI-generated, no warranty and no support.** Use it at your own risk. The integration is not part of any default catalog (HACS or Marketplace).

<!-- ha-marketplace:exclude-start -->

[![GitHub Release][releases-shield]][releases]
[![License][license-shield]](LICENSE)
[![Checks][checks-shield]][checks]

<!-- ha-marketplace:exclude-end -->

## What it does

Lüftassistent helps you ventilate properly, room by room. You start ventilating with a switch, and it watches temperature and humidity and, where available, VOC, particulates and CO₂. When the air is good again it tells you on your phone that the window can be closed, and it estimates the time left. While no ventilation is running it guards open windows and warns when one stays open too long, the room cools down, or everyone has left home. Every ventilation run is logged, and each room learns from its runs how long it needs to be ventilated.

Everything is calculated locally, with no cloud. Setup happens entirely in the UI: the house once (outdoor sensors, phones, heating limit), then each room as its own sub-entry.

## What you get

Each room gets one device called "Lüftung" with the switch "Lüften", the sensors "Status", "Fertig um", "Restzeit" and "Empfohlene Dauer", the window sensor, heat loss and learned values, the log as a calendar, and, for rooms without a window contact, a "window closed" button. There is also an action to export the log.

## Documentation

The guides are written in German, because only I and my family read them.

- [Installation, setup and daily use](docs/user/GETTING_STARTED.md)
- [Settings and entities](docs/user/CONFIGURATION.md)
- [Examples: dashboard card, script and automations](docs/user/EXAMPLES.md)
- [Project status](docs/STATUS.md)

## Installation in brief

**Prerequisites:** Home Assistant 2026.12 or newer, which has the Marketplace built in (**Settings** > **Marketplace**). The repository is private, so it has to be made public briefly for every installation and update.

1. Make the repository public.
2. In the Marketplace, add it as a custom repository of type "Integration", turn on **Pre-release**, then download it.
3. Restart Home Assistant and make the repository private again.

<!-- ha-marketplace:exclude-start -->

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=HiAnonym&repository=ha-lueften-helfer&category=integration)

Without the Marketplace: download `lueftassistent.zip` from the [latest release][releases], unpack it into a new folder `custom_components/lueftassistent/` in your configuration directory (its files are at the root of the archive) and restart Home Assistant.

<!-- ha-marketplace:exclude-end -->

Then add the integration:

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=lueftassistent)

## Known limitations

- Rooms without a window contact need you to confirm that the window is closed (a button or a notification action). Otherwise the integration cannot know when it was closed.
- Without a phone in the house setup, or without a matching Companion app notify service, no notifications are sent. Ventilation itself keeps working.
- The integration does not control windows or fans and brings no dashboard card of its own.
- The current state with all known issues is in [`docs/STATUS.md`](docs/STATUS.md).

<!-- ha-marketplace:exclude-start -->

## Development

This is a personal project. Notes for development are in [`CONTRIBUTING.md`](CONTRIBUTING.md), the rules for AI agents in [`AGENTS.md`](AGENTS.md), the architecture in [`docs/development/ARCHITECTURE.md`](docs/development/ARCHITECTURE.md). What is to be built is in [`docs/konzept.md`](docs/konzept.md) (German).

<!-- ha-marketplace:exclude-end -->

## AI-assisted development

> [!NOTE]
> **Transparency notice:** This integration was written almost entirely by an AI coding agent (Claude). AI assistance by itself neither guarantees nor rules out software quality. The fields below say what was checked and what was not. See also [`AI_POLICY.md`](AI_POLICY.md).
>
> - **AI assistance:** predominant
> - **Human review:** changes go through pull requests that the maintainer merges; no complete line-by-line review was done
> - **Automated tests:** present (unit, flow and configuration tests, plus time-lapse scenarios); coverage is not published
> - **Real-device testing:** according to [`docs/STATUS.md`](docs/STATUS.md), not yet checked with real sensors
> - **Work behind it:** a private project for a single household, young, with no long operating history
> - **Maturity and known limitations:** beta, see above and [`docs/STATUS.md`](docs/STATUS.md)

## License

This project is licensed under the MIT License, see the [LICENSE](LICENSE) file.

---

**A personal project by [@HiAnonym][user_profile]**

[checks]: https://github.com/HiAnonym/ha-lueften-helfer/actions/workflows/lint.yml
[checks-shield]: https://img.shields.io/github/actions/workflow/status/HiAnonym/ha-lueften-helfer/lint.yml?branch=main&label=checks&style=for-the-badge
[license-shield]: https://img.shields.io/github/license/HiAnonym/ha-lueften-helfer.svg?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/HiAnonym/ha-lueften-helfer.svg?style=for-the-badge
[releases]: https://github.com/HiAnonym/ha-lueften-helfer/releases
[user_profile]: https://github.com/HiAnonym
