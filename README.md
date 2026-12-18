**English** | [Türkçe](README.tr.md)

# Akko Light Studio (Akko Işık Stüdyosu)

A Windows app that drives the lighting of the **Akko 5075B Plus** keyboard (USB `3151:4015`, stock firmware)
with live effects. Effects are drawn live; when the app closes, the keyboard returns to its previous lighting.
The keyboard keeps its light mode setting in its own memory, so the app writes mode changes rarely
(at most once per second, and not at all unless needed).

> The app's interface is currently in **Turkish** only. Unofficial project, not affiliated with Akko.
> It never modifies the keyboard's firmware.

## Installation
Download the latest `AkkoIsikStudyosu.exe` from the [Releases](https://github.com/baddogVII/akko-isik-studyosu/releases)
page and run it. If Akko Cloud Driver is open, quit it completely first (including its system tray icon).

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
- In-app updates (the downloaded file is checked by size and SHA-256 fingerprint)
- **Ayarlar > Deneysel** (Settings > Experimental): tests for exploring the keyboard protocol

Settings and the log file (`log.txt`, at most 1 MB) are in `%APPDATA%\AkkoIsikStudyosu`.

## Keyboard details
VID/PID, device ID, firmware, chip, commands and light mode numbers:
[docs/KEYBOARD.md](docs/KEYBOARD.md).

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
