# Changelog

## [0.2.0-beta.1](https://github.com/HiAnonym/ha-lueften-helfer/compare/v0.1.0...v0.2.0-beta.1) (2026-12-13)


### ⚠ BREAKING CHANGES

* **coordinator:** the minimum duration and "adapt duration to outdoor temperature" settings of a room are gone; stored values are ignored without migration (before 1.0.0, as decided in the specification)

### 🎉 What's new

* add status, timing sensors and window-closed button per room ([#4](https://github.com/HiAnonym/ha-lueften-helfer/issues/4)) ([5d86a32](https://github.com/HiAnonym/ha-lueften-helfer/commit/5d86a32db41362dc9ac6792076eb6c872dd8c31c))
* **config-flow:** add house entry with a subentry per room ([#3](https://github.com/HiAnonym/ha-lueften-helfer/issues/3)) ([2212ef8](https://github.com/HiAnonym/ha-lueften-helfer/commit/2212ef8505eeccdde39fddcc749b57b3514549e9))
* **coordinator:** run the ventilation state machine with stored state ([#6](https://github.com/HiAnonym/ha-lueften-helfer/issues/6)) ([38aeae7](https://github.com/HiAnonym/ha-lueften-helfer/commit/38aeae7389f910f36f6fe3a54f10ef37c29ba025))
* **coordinator:** send notifications, watch windows and flag unavailable contacts ([#11](https://github.com/HiAnonym/ha-lueften-helfer/issues/11)) ([bdb1324](https://github.com/HiAnonym/ha-lueften-helfer/commit/bdb13241cc0e4421fe0737b05e5c304dbd3bac3d))
