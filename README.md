**English** | [Türkçe](README.tr.md)

# Akko Light Studio (Akko Işık Stüdyosu)

[![Latest release](https://img.shields.io/github/v/release/baddogVII/akko-isik-studyosu?include_prereleases&label=release)](https://github.com/baddogVII/akko-isik-studyosu/releases)
[![Downloads](https://img.shields.io/github/downloads/baddogVII/akko-isik-studyosu/total)](https://github.com/baddogVII/akko-isik-studyosu/releases)
![Windows 10/11](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6)

A Windows app that drives the lighting of the **Akko 5075B Plus** keyboard (stock firmware) with live effects:
reactive effects that follow your key presses, ambient animations, and all of the keyboard's own light modes,
with a live on-screen preview.

![Akko Light Studio: the Wave effect reacting to key presses](docs/img/ekran.png)

> **Disclaimer.** Unofficial project, not affiliated with or endorsed by Akko or RongYuan. It is based on
> reverse engineering and comes with no warranty. It never modifies the keyboard's firmware.
> The interface is currently in **Turkish** only.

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
1. Download the latest `AkkoIsikStudyosu.exe` from the [Releases](https://github.com/baddogVII/akko-isik-studyosu/releases) page.
2. Quit Akko Cloud Driver completely, including its system tray icon. Both apps cannot use the keyboard at once.
3. Connect the keyboard with its cable and run the exe. No installation is needed.

Later updates come from inside the app: **Ayarlar > Güncelleme** (Settings > Update).

## Features
- An exact drawing of the keyboard with a live lighting preview
- **CustomRGB:** 13 effects drawn by the app (ones that react to key presses and ones that run on their own);
  speed, intensity, colour and animation per effect
- **AkkoRGB:** the keyboard's own 19 light modes (play mode, Dazzle/colour, speed, brightness), each with an
  on-screen animation that shows what it looks like
- Simulation mode: try an effect on screen first, then apply it to the keyboard
- Runs in the background from the system tray; pick effects from the tray; start with Windows
- Screen-saver effect while the computer is idle
- In-app updates, downloaded only from this repository's releases and checked by SHA-256 fingerprint
- **Ayarlar > Deneysel** (Settings > Experimental): tests for exploring the keyboard protocol

## Privacy and safety
- **Key presses:** reactive effects need to know which key was pressed. The app only turns each key into a column
  of the keyboard drawing. Key presses are never stored, logged or sent anywhere.
- **Network:** the only connection is to GitHub, to check for and download updates.
- **Keyboard memory:** the keyboard stores its light mode setting in flash memory. The app writes it at most once
  per second and only when it changes. Effects are drawn live and are not saved to the keyboard.
- **Firmware:** the app only sends documented lighting commands. It never sends update, erase or unknown commands.
- When the app closes, the keyboard returns to the lighting it had before.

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
- Settings and the log file (`log.txt`, at most 1 MB) are in `%APPDATA%\AkkoIsikStudyosu`.
  Include `log.txt` when you report a problem in [Issues](https://github.com/baddogVII/akko-isik-studyosu/issues).

## Terms
The app uses Turkish names. Akko Cloud Driver's English version calls them:

| In the app (Turkish) | In Cloud Driver (English) |
|---|---|
| Işık modu | Light mode |
| Alt mod | Play mode |
| Işıltı | Dazzle |

The keyboard's own light modes (AkkoRGB), with the names Cloud Driver uses:

| In the app (Turkish) | In Cloud Driver (English) |
|---|---|
| Her Zaman Açık | Always On |
| Nefes | Breath |
| Neon | Neon |
| Dalga | Wave |
| Dalgalanma | Ripple |
| Yıldız Parıltısı | Stars twinkle |
| Sabit Akış | Steady Stream |
| Gölgeler Gibi | Like Shadows |
| Yakınlaşma | Converage |
| Sinüs Dalgası | Sine Wave |
| Akan Nehir | Flowing Spring |
| Güne Açan Çiçekler | Flowers Blooming |
| Lazer | Laser |
| Zirve Dönüşü | Peak Turn |
| Eğimli Yağmur | Inclined rain |
| Yağmur Damlası | Raindrop |
| Meteor | Meteor |
| Kuzey Işıkları | Aurora |
| Sonsuz | Endless |

## Development
```
pip install -r requirements.txt
python main.py            # the app
python main.py --demo     # preview without a keyboard
python -m pytest tests    # core tests (no Qt needed)
```
`akko_isik/core` does not depend on Qt (protocol, layout, effects, engine, settings, updates).
`akko_isik/ui` is the PySide6 interface: `main_window.py` main window, `widgets.py` small building blocks,
`updates.py` update section, `keyboard_view.py` keyboard drawing.

## Acknowledgements
- [sharkfin](https://github.com/dniminenn/sharkfin) documents the protocol of the same ROYUAN keyboard family;
  its notes on destructive commands and the update protocol helped keep this app safe.
