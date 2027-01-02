# Changelog

All notable changes to Sentry Alarm are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [1.14.0] - 2027-01-02

### Added

- Each mode has a new "Licht" page. "Alle Lichter ausschalten" turns off all lights once the mode is active, except for the ones you select.
- The selected lights can turn on from sunset to sunrise, or take turns at random intervals of 20 to 60 minutes until a set time, so the home looks occupied during vacations.
- One minute after a mode becomes active, and one minute after the door lock is locked while a mode is active, Sentry Alarm checks the lights once. Selected lights that another automation turned off in the meantime turn back on, and lights that did not turn off are switched again.
- The alarm entity has a new `controls_lights` attribute. It is `true` while the active mode turns off all lights itself, so automations such as "door locked, lights off" can skip their part.
- "Nie schalten" excludes lights from all modes, for example status displays of appliances.

### Notes

- Lights are only switched when a mode becomes active, at sunset, and at sunrise, or when the next light takes its turn. Apart from the one-time check, changes made by hand in between are kept. Disarming leaves all lights as they are.
- Light groups from deCONZ, Hue, and Home Assistant helpers are skipped when turning off all lights, because they would also turn off excluded lights. Their members are switched individually.
- Sentry devices show the page with firmware 2.13.0 or later.
- Before downgrading, turn off "Alle Lichter ausschalten", remove the selected lights in every mode, and clear "Nie schalten".

## [1.13.0] - 2027-01-02

### Added

- Sentry devices list every enabled mode under "Farben der Modi", including Urlaub and custom modes. The color of a custom mode can be changed there as well. It requires a personal code because it is stored in Home Assistant.

### Notes

- Requires firmware 2.12.0 or later on the device. With older firmware, colors of custom modes are still set under "Name und Symbol".

## [1.12.0] - 2027-01-02

### Added

- Custom modes can have their own color. Choose one of eight colors or any hue when creating a mode or later under "Name und Symbol". The LED ring, the lock on the display, and the dashboard card use it while the mode is active. Without its own color, a custom mode keeps the color of the mode it is based on.

### Notes

- Sentry devices show the color with firmware 2.11.0 or later.
- Turn off "Eigene Ringfarbe" for all custom modes before downgrading to 1.11.0.

## [1.11.0] - 2027-01-02

### Added

- Custom modes: up to four additional modes with a name of up to 12 characters and one of 24 symbols. A new mode copies the sensors and delays of Abwesend, Zuhause, or Nacht and can be adjusted independently afterwards.
- Each custom mode has its own button entity, so automations and dashboards can arm it. If a code is required for arming, the button is rejected.
- The alarm entity has a new `mode_name` attribute with the name of the active mode.
- The dashboard card shows more than four modes in two columns with symbols. A yellow dot marks modes with open sensors.

### Notes

- Home Assistant and Apple Home only support fixed alarm states. They show a custom mode as the mode it is based on.
- Sentry devices show custom modes with firmware 2.10.0 or later.
- Delete all custom modes before downgrading to an earlier version.

## [1.10.3] - 2027-01-01

### Fixed

- Arming when leaving now also works when the button on the lock is pressed while the door is already open. Previously, the button only counted if the door was opened after pressing it.

## [1.10.2] - 2026-12-31

### Fixed

- Alarm notifications no longer show an outdated camera picture. Some cameras, battery-powered door viewers in particular, first return their last stored picture and take up to a minute to deliver a new one. Sentry Alarm now waits for the new picture before sending it.
- The new picture is also delivered when the alarm is disarmed before the camera is ready. If no new picture arrives within 100 seconds, the stored one is sent and marked "Älteres Bild".
- Opening the notification while the picture is still on its way no longer shows the picture of a previous alarm.

## [1.10.1] - 2026-12-29

### Fixed

- A siren that is unavailable when an alarm starts is now switched on as soon as it is reachable again, as long as the alarm is active. A siren that is unavailable when the alarm is disarmed is switched off once it returns.
- Removing, disabling, or reassigning a smoke, water, or gas sensor while it reports a hazard no longer leaves the hazard active indefinitely.

## [1.10.0] - 2026-12-29

### Changed

- Code entry no longer reveals how long the code is. The dashboard card and the panel show one dot per digit entered instead of a fixed number of placeholders.
- Codes with four or five digits are now confirmed with the check mark or the "Weiter" button. Six-digit codes are still submitted automatically.

## [1.9.4] - 2026-12-29

### Changed

- Clearer wording on the lock page: the sections for unlocking and locking from inside now state the configured times and what happens outside of them.

## [1.9.3] - 2026-12-28

### Changed

- For locks that report who unlocks them, the lock page now hides two settings that have no effect without a door contact: re-arming when the door is not opened, and arming when leaving. A short note explains what a door contact adds.

## [1.9.2] - 2026-12-28

First release available through HACS. Requires Home Assistant 2026.12 or later.

### Fixed

- The alarm is re-armed after Auto Unlock only if the door contact reports closed. Without a door contact, it could previously trigger while someone was coming in.
- An incorrect code sent when no code is required no longer blocks disarming.
- Invalid battery readings no longer prevent arming.
- Invalid expiry dates for user codes are now rejected. They could previously stop updates from reaching the Sentry device.
- The dashboard card and panel keep following the alarm state after a reload or restart, and show "Offline" when the alarm is unavailable.

[1.10.3]: https://github.com/Sorrow91/sentry-homeassistant/releases/tag/1.10.3
[1.10.2]: https://github.com/Sorrow91/sentry-homeassistant/releases/tag/1.10.2
[1.10.1]: https://github.com/Sorrow91/sentry-homeassistant/releases/tag/1.10.1
[1.10.0]: https://github.com/Sorrow91/sentry-homeassistant/releases/tag/1.10.0
[1.9.4]: https://github.com/Sorrow91/sentry-homeassistant/releases/tag/1.9.4
[1.9.3]: https://github.com/Sorrow91/sentry-homeassistant/releases/tag/1.9.3
[1.9.2]: https://github.com/Sorrow91/sentry-homeassistant/releases/tag/1.9.2
