**English** | [Türkçe](README.tr.md)

# Eclypse RGB

[![Latest release](https://img.shields.io/github/v/release/baddogVII/eclypse-rgb?include_prereleases&label=release)](https://github.com/baddogVII/eclypse-rgb/releases)
[![Downloads](https://img.shields.io/github/downloads/baddogVII/eclypse-rgb/total)](https://github.com/baddogVII/eclypse-rgb/releases)
![Windows 10/11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6)

A Windows app that drives the lighting of the **Akko 5075B Plus** keyboard (stock firmware): effects that react
to your key presses, ambient animations, music visualisation, per-key painting, profiles and all of the keyboard's
own light modes, with a live on-screen preview.

![Eclypse RGB: the Rainbow effect](docs/img/ekran.png)

> **Disclaimer.** Unofficial project, not affiliated with or endorsed by Akko or RongYuan. It is based on
> reverse engineering and comes with no warranty. It never modifies the keyboard's firmware.

## Supported keyboard

| | |
|---|---|
| Keyboard | Akko 5075B Plus, ISO UK layout |
| USB VID:PID | `3151:4015` (update mode `3151:4016`) |
| Device ID | 1165 |
| Firmware | ID1165_V102 (stock) |
| Chip | Yichip YC3121 |
| Connection | USB cable (wireless modes not tested) |

Other 5075B Plus variants (ANSI, ISO-DE, Nordic) may have different device IDs and firmware builds and are **untested**.
Full technical details: [docs/KEYBOARD.md](docs/KEYBOARD.md).

## Installation
1. Download the latest `EclypseRGB.exe` from the [Releases](https://github.com/baddogVII/eclypse-rgb/releases) page.
2. Quit Akko Cloud Driver completely, including its system tray icon. Both apps cannot use the keyboard at once.
3. Connect the keyboard with its cable and run the exe. No installation is needed.

Later updates come from inside the app: **Settings > Updates**.

## Features
- A drawing of the keyboard with a live lighting preview, in a dark, frameless window
- **EclypseRGB:** 15 effects drawn by the app (reactive, ambient and music); speed and brightness in 4 levels,
  colour (Dazzle, Cycle, Single) and animation per effect
- **Music:** follows the sound your computer plays: equalizer, equalizer with bass hits, or a level meter.
  It listens to any Windows output device (speakers, USB or Bluetooth headsets, HDMI); pick it in **Settings > Music**
- **Custom:** paint each key its own colour and save it to the keyboard
- **AkkoRGB:** the keyboard's own light modes, with the names Akko Cloud Driver uses
- **Profiles:** save, load and switch complete setups, also from the system tray
- Runs in the background from the system tray; start with Windows
- Screen-saver effect while the computer is idle
- In-app updates, downloaded only from this repository's releases and checked by SHA-256 fingerprint

| Music | Custom | Profiles |
|---|---|---|
| ![Music effect, equalizer](docs/img/muzik.png) | ![Per-key painting](docs/img/custom.png) | ![Profiles](docs/img/profiller.png) |

### EclypseRGB effects
| Group | Effects |
|---|---|
| Reactive (follow your key presses) | Ripple, Heatmap, Fireworks, Charge & Burst, Fountain |
| Ambient | Rainbow, Color Cycle, Breathing, Fire, Ocean, Stacking Blocks, Scanner, Hourglass, Matrix Rain |
| Music | Music: Equalizer, Equalizer + bass hit, Level meter |

### AkkoRGB modes
Always On, Breath, Neon, Wave, Ripple, Stars Twinkle, Steady Stream, Like Shadows, Converage, Sine Wave,
Flowing Spring, Flowers Blooming, Laser, Peak Turn, Inclined Rain, Raindrop, Meteor, Light Trace, Aurora, Endless.

## Privacy and safety
- **Key presses:** reactive effects need to know which key was pressed. The app only turns each key into a column
  of the keyboard drawing. Key presses are never stored, logged or sent anywhere.
- **Network:** the only connection is to GitHub, to check for and download updates.
- **Keyboard memory:** the keyboard stores its light mode setting in flash memory. The app writes it at most once
  per second and only when it changes. Effects are drawn live and are not saved to the keyboard. A Custom pattern is
  written to the keyboard only when you press *Apply to keyboard*.
- **Firmware:** the app only sends documented lighting commands. It never sends update, erase or unknown commands.
- **Music:** the Music effect reads a copy of what your computer plays, only while that effect is on. The sound is
  turned into 16 levels in memory and is never recorded, stored or sent anywhere.
- When the app closes, the keyboard returns to the lighting it had before (a Custom pattern you applied stays).

## Troubleshooting
- **"Keyboard not found":** quit Cloud Driver completely (tray icon too), use the USB cable, then restart the app.
- **Windows SmartScreen says "Windows protected your PC":** the exe is not code-signed. Click *More info* >
  *Run anyway*. Only download it from this repository's Releases page.
- **Antivirus warning:** reactive effects use a Windows keyboard hook, which some antivirus programs flag.
  See [Privacy and safety](#privacy-and-safety).
- **Effects do not react to key presses:** the keyboard hook could not start; the app shows a message.
  Ambient effects still work.
- **Lights stay on an app effect after a crash:** start the app again and close it normally, or pick a light mode
  in Cloud Driver.
- Settings and the log file (`log.txt`, at most 1 MB) are in `%APPDATA%\EclypseRGB`
  (settings from the old `%APPDATA%\AkkoIsikStudyosu` folder are copied there on first start).
  Include `log.txt` when you report a problem in [Issues](https://github.com/baddogVII/eclypse-rgb/issues).

## Development
```
pip install -r requirements.txt
python main.py            # the app
python main.py --demo     # preview without a keyboard
python -m pytest tests    # core tests (no Qt needed)
```
`akko_isik/core` does not depend on Qt (protocol, layout, effects, engine, settings, updates).
`akko_isik/ui` is the PySide6 interface: `main_window.py` main window, `widgets.py` small building blocks,
`updates.py` update section, `keyboard_view.py` keyboard drawing, `paint_panel.py` Custom painting,
`profile_panel.py` profiles, `tray.py` system tray. The Python package keeps its old name `akko_isik`.

## Acknowledgements
- [sharkfin](https://github.com/dniminenn/sharkfin) documents the protocol of the same ROYUAN keyboard family;
  its notes on destructive commands and the update protocol helped keep this app safe.
