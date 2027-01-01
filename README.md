# OC Tunneled Display Manager

The [OpenCreator Display Manager](https://github.com/pappicio/display-manager) for the **SBC** (Raspberry, Radxa, Orange Pi, Banana
Pi...) of a Creator 5: it switches the touchscreen of the printer between **HappyScreen**, **GrumpyScreen** and **HelixScreen**, in
tunneled and in SoC mode. In Python, standard library only: nothing to compile, and nothing stays in memory on the printer.

> **Disclaimer**
>
> This plugin is provided "as is", without warranty of any kind, express or implied. Whoever installs or uses it does so entirely at
> their own risk and under their own full responsibility. To the maximum extent permitted by law, the author accepts no
> liability of any kind for any damage, loss or injury, direct or indirect, to the printer, to prints, to property, to data or
> to people, arising from installing it, using it or not being able to use it. By installing it you accept these terms.

```sh
oc-plugin install https://github.com/pappicio/oc-tunneled-display-manager
```

## Printer or SBC?

**One is enough**: the installer stops if the printer already has its own. To move it here: `oc-plugin remove display-manager` on the
printer (the screen that is on stays on), then install this one.

## How to switch

- the macros `SCREEN_HAPPY`, `SCREEN_GRUMPY`, `SCREEN_HELIX`
- the buttons **Screen** of the two dashboards (API Server and Mode Monitor, port 8765)
- on the SBC: `python3 app/display_manager.py happy` (or `grumpy`, `helix`, `status`) in the plugin folder

Every switch is made by OpenCreator's own `oc-switchscreen`, and stays after a restart. It is refused during a print, and HelixScreen
also on a printer with 256 MB in SoC mode: then the screen that is on stays.

## How it works

- The work is done by `oc-screen`, a command of the [API Server](https://github.com/pappicio/api-server) of the printer (**1.31.0 or
  later**), that runs only for the time of a switch. In SoC mode the macros of the printer ask it directly: the SBC may be off.
- After a change of mode the screen must read another Moonraker: the one of the SBC in tunneled mode, the one of the printer in SoC
  mode. The API Server sets it right at its start; this service checks it again when the printer comes back, when the address of the
  SBC changes, and every 10 minutes. Only that address is changed (in `happyscreen.cfg`, `grumpyscreen.cfg`, or the `settings.json`
  of HelixScreen); your other settings are kept.
- Every 10 seconds the service reads which screen is asked for on the printer (`/usr/data/opencreator/screen`), and has it switched on.

Log of the service: `oc-plugin logs oc-tunneled-display-manager`. Log of the switches, on the printer: `/tmp/oc-display-manager.log`.

## What it installs or checks

The OpenCreator plugins work together, so installing or updating any of them checks that these are present on both
machines, and installs the missing ones:

| Machine | Plugin | What it is for |
|---|---|---|
| Creator 5 | [api-server](https://github.com/pappicio/api-server) | dashboard of the Creator, SoC / tunneled switch, sync with the SBC |
| SBC | [oc-tunneled-mode-monitor](https://github.com/pappicio/oc-tunneled-mode-monitor) | dashboard of the SBC, SoC / tunneled switch, sync with the Creator |

The two machines find each other with OpenCreator's own link ([oc-plugin link](https://opencreatorcfw.github.io/cfw/rpi-klipper/link/)): mDNS is not needed any more. The plugins opencreator-mdns and oc-tunneled-mdns are removed when all the plugins on both machines are up to date.

For itself, this plugin also installs or checks, on the printer:

- its macros in `klipper/config/api-server/oc-tunneled-display-manager.cfg`. On the SBC they come with the Mode Monitor
- GrumpyScreen and HelixScreen, downloaded if they are missing. HappyScreen is downloaded at the first switch

- After `oc-plugin link` nothing asks for a password. Without the link the installer asks user, SSH port and password of the
  other machine; the password goes to `ssh` only and is not stored.
- **An update asks nothing** when everything is there. During a print nothing is installed on the other machine.
- **Uninstalling** removes only this plugin and its macros on the printer: never the plugins in the table, never a screen.

## Tests

`python3 tests/test_service.py`: the service against a simulated printer.
