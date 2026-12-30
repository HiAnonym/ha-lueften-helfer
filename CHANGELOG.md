# Changelog

## [0.3.2-beta.1](https://github.com/HiAnonym/ha-lueften-helfer/compare/v0.3.1-beta.1...v0.3.2-beta.1) (2026-12-30)


### 🎉 What's new

* log window openings nobody started a run for ([#52](https://github.com/HiAnonym/ha-lueften-helfer/issues/52)) ([e9d7471](https://github.com/HiAnonym/ha-lueften-helfer/commit/e9d7471f87c2212c93cbccaafb7ba85c6b190d4d))


### 🐛 Fixed

* **config-flow:** suggest the readable protocol copy for the import ([#50](https://github.com/HiAnonym/ha-lueften-helfer/issues/50)) ([20b0f4c](https://github.com/HiAnonym/ha-lueften-helfer/commit/20b0f4c82982cca12987cf185241917b021b5b30))

## [0.3.1-beta.1](https://github.com/HiAnonym/ha-lueften-helfer/compare/v0.3.0-beta.1...v0.3.1-beta.1) (2026-12-14)


### 🎉 What's new

* **repairs:** report room and outdoor sensors and phones that no longer exist ([#40](https://github.com/HiAnonym/ha-lueften-helfer/issues/40)) ([50507f6](https://github.com/HiAnonym/ha-lueften-helfer/commit/50507f64cdefd2145e1fca03f57e40b813035b0f))


### 🐛 Fixed

* **service-actions:** translated export errors, Excel times and rooms reached through the house ([#34](https://github.com/HiAnonym/ha-lueften-helfer/issues/34)) ([b2fcd8d](https://github.com/HiAnonym/ha-lueften-helfer/commit/b2fcd8d03ce57acac1c6b1b9a81656290c3edb6e))

## [0.3.0-beta.1](https://github.com/HiAnonym/ha-lueften-helfer/compare/v0.2.1-beta.1...v0.3.0-beta.1) (2026-12-13)


### ⚠ BREAKING CHANGES

* **config-flow:** device name and entity IDs of new and recreated entities change (for example sensor.badezimmer_lueftung_status); existing entity IDs stay until they are recreated in the entity settings. No migration before 1.0.

### 🎉 What's new

* **config-flow:** build rooms from an area with suggested type and sensors ([#25](https://github.com/HiAnonym/ha-lueften-helfer/issues/25)) ([88f22a8](https://github.com/HiAnonym/ha-lueften-helfer/commit/88f22a83f62648e7db21015fc7f64d5b5212294b))
* **config-flow:** import and export the protocol ([#26](https://github.com/HiAnonym/ha-lueften-helfer/issues/26)) ([ac32b7e](https://github.com/HiAnonym/ha-lueften-helfer/commit/ac32b7ed90a54d8864a719ecc0676cd343828c53))
* **coordinator:** learn air exchange and return moisture per room ([#27](https://github.com/HiAnonym/ha-lueften-helfer/issues/27)) ([0b63adf](https://github.com/HiAnonym/ha-lueften-helfer/commit/0b63adffb2eccbc566b2d0694f1cea9b03759dfc))


### 🐛 Fixed

* **coordinator:** count the window open time from the end of a run ([#31](https://github.com/HiAnonym/ha-lueften-helfer/issues/31)) ([290e813](https://github.com/HiAnonym/ha-lueften-helfer/commit/290e81399bf1ab216d2619cc3d6b6f678ccff87d))
* **coordinator:** wait for sensors after a restart before values count as unreadable ([#30](https://github.com/HiAnonym/ha-lueften-helfer/issues/30)) ([e1a82e0](https://github.com/HiAnonym/ha-lueften-helfer/commit/e1a82e0700aeaf72edcaca6ad0a83eec256c3d2c))

## [0.2.1-beta.1](https://github.com/HiAnonym/ha-lueften-helfer/compare/v0.2.0-beta.1...v0.2.1-beta.1) (2026-12-13)


### 🎉 What's new

* **coordinator:** publish the protocol, add heat-loss sensors, calendar and diagnostics ([#20](https://github.com/HiAnonym/ha-lueften-helfer/issues/20)) ([9c6c82f](https://github.com/HiAnonym/ha-lueften-helfer/commit/9c6c82f3c96e4559906ea87f975cc6839c98edbc))


### 🐛 Fixed

* **config-flow:** reject duplicate room names and tag notifications by room ID ([#19](https://github.com/HiAnonym/ha-lueften-helfer/issues/19)) ([3c4c9c3](https://github.com/HiAnonym/ha-lueften-helfer/commit/3c4c9c3afb6158380d460a960001d4f5cda2160f))
* **coordinator:** keep the window guard state while a contact is unknown ([#16](https://github.com/HiAnonym/ha-lueften-helfer/issues/16)) ([1911c5e](https://github.com/HiAnonym/ha-lueften-helfer/commit/1911c5e5f2dce1cde1970470e40f8663ff24a2a2))
* **manifest:** show integration under Integrationen instead of Helfer ([#14](https://github.com/HiAnonym/ha-lueften-helfer/issues/14)) ([8c3ef8d](https://github.com/HiAnonym/ha-lueften-helfer/commit/8c3ef8de18e6974e7c67c31edfce1a9a8fe3fe2a))
* **notifier:** log undeliverable notifications and send to each phone on its own ([#18](https://github.com/HiAnonym/ha-lueften-helfer/issues/18)) ([211b8a5](https://github.com/HiAnonym/ha-lueften-helfer/commit/211b8a5de3226bb09292a7befe3d9e403fc769f8))
* **translations:** use singular and plural for minutes in notifications ([#21](https://github.com/HiAnonym/ha-lueften-helfer/issues/21)) ([5f0e12a](https://github.com/HiAnonym/ha-lueften-helfer/commit/5f0e12af1cecef96c82542634d7790db2fb0ddf4))

## [0.2.0-beta.1](https://github.com/HiAnonym/ha-lueften-helfer/compare/v0.1.0...v0.2.0-beta.1) (2026-12-13)


### ⚠ BREAKING CHANGES

* **coordinator:** the minimum duration and "adapt duration to outdoor temperature" settings of a room are gone; stored values are ignored without migration (before 1.0.0, as decided in the specification)

### 🎉 What's new

* add status, timing sensors and window-closed button per room ([#4](https://github.com/HiAnonym/ha-lueften-helfer/issues/4)) ([5d86a32](https://github.com/HiAnonym/ha-lueften-helfer/commit/5d86a32db41362dc9ac6792076eb6c872dd8c31c))
* **config-flow:** add house entry with a subentry per room ([#3](https://github.com/HiAnonym/ha-lueften-helfer/issues/3)) ([2212ef8](https://github.com/HiAnonym/ha-lueften-helfer/commit/2212ef8505eeccdde39fddcc749b57b3514549e9))
* **coordinator:** run the ventilation state machine with stored state ([#6](https://github.com/HiAnonym/ha-lueften-helfer/issues/6)) ([38aeae7](https://github.com/HiAnonym/ha-lueften-helfer/commit/38aeae7389f910f36f6fe3a54f10ef37c29ba025))
* **coordinator:** send notifications, watch windows and flag unavailable contacts ([#11](https://github.com/HiAnonym/ha-lueften-helfer/issues/11)) ([bdb1324](https://github.com/HiAnonym/ha-lueften-helfer/commit/bdb13241cc0e4421fe0737b05e5c304dbd3bac3d))
