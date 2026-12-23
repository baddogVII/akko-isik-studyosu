**English** | [Türkçe](KLAVYE.md)

# Akko 5075B Plus (ISO UK): technical reference

What we know about this keyboard's stock firmware, collected while building Eclypse RGB (formerly Akko Light Studio).
Everything marked **verified** was seen on a real keyboard. Everything else comes from Akko Cloud Driver's code,
the official firmware file or public sources, and is marked as such.

> **Safety first.** Some commands of this keyboard family erase flash or the keymap. Only send the commands listed
> under [Commands](#commands). Never flash firmware made for another model, even one with the same USB ID.

## Identity

| Item | Value | Source |
|---|---|---|
| Model | Akko 5075B Plus, ISO UK layout (Cloud Driver: `5075BP-ISO-UK`) | Cloud Driver |
| Manufacturer (USB) | `ROYUAN` (RongYuan) | USB descriptor, verified |
| Product name (USB) | `Akko Multi-modes Keyboard-B` | USB descriptor, verified |
| USB VID:PID, normal | **`3151:4015`** (decimal 12625:16405) | verified |
| USB VID:PID, update mode | **`3151:4016`** | update tool config, firmware |
| Vendor HID interface | interface **2**, usage page `0xFFFF`, usage `0x02` | verified |
| Update-mode HID interface | usage page `0xFF01`, usage `0x01` | update tool config |
| Device ID | **1165** (`0x048D`), returned by command `0x8F` | verified |
| Cloud Driver name | `yc500_5075bp_iso_uk_soc`, group `rongyuan_k_rgb` | Cloud Driver code |
| Firmware version | **ID1165_V102** | Cloud Driver |
| Official firmware package | `AKKO 5075BP-ISO-UK_YC3121_SOC ID_1165_CV102.zip` | Akko |
| Firmware file `X` | 282,912 bytes, SHA-256 `ae25ed6a8fb6247c69cc96ad3e590d9478037c24d8adafdf4200c3626b093e9c` | official package |
| Chip | Yichip **YC3121** (Cloud Driver calls the platform `yc500`) | package name, datasheet memory map |
| Bluetooth name | `Akko 5075BP-EU BT3.0` | string in firmware, not checked on the keyboard |

Other variants of the 5075B Plus (ANSI, ISO-DE, Nordic) have **different device IDs and firmware builds**.
For example, the sharkfin project lists an "Akko 5075B Plus" as device 1042. Do not mix them up.

The firmware file is not included in this repository. Get it from Akko.

## Hardware (from the YC3121 datasheet and the firmware)

- 32-bit ARM Cortex-M (Thumb, M0 class), up to 96 MHz.
- Memory map: ROM 32 KB at `0x00000000`, RAM 64 KB at `0x00020000`–`0x0002FFFF`, peripherals from `0x000F0000`,
  flash 512 KB at `0x01000000`.
- The firmware file holds a bootloader in its first 64 KB. The update tool sends only the rest, which runs from
  `0x01010200` (file offset + `0x200`).
- QFN-56 package. Pins of interest (datasheet, not traced on the board): 35 `PA0` ROM boot UART RX,
  37 `PA1` ROM boot UART TX, 51 `PA14` SWCLK, 52 `PA15` SWDIO, 24 RESET. Pin 50 `VPP` is the 6.5 V OTP programming
  input: never apply voltage to it. The datasheet calls the debug port "controlled"; it may be locked.

## Packets

- 64-byte HID **feature reports** on interface 2, no report ID. With hidapi on Windows, prefix one `0x00` byte:
  `send_feature_report(b"\x00" + 64 bytes)`. Read the reply with `get_feature_report(0, 65)` and drop the first byte.
- Checksum: `b[i] = 0xFF - (sum(b[0:i]) & 0xFF)`, with `i = 7` for most commands and `i = 8` for `0x07`.

## Commands

| Opcode | Name | What it does | Writes flash? |
|---|---|---|---|
| `0x8F` | GET_INFOR | Reply `8F 8D 04 …`: device ID 1165, little endian | no |
| `0x87` | GET_LEDPARAM | Reply `87 mode speed brightness option R G B` | no |
| `0x07` | SET_LEDPARAM | `07 mode speed brightness option R G B ck8` | **yes**, verified. Write rarely (we use ≥ 1 s apart) |
| `0x0D` | AUDIO | Live bars: `0D 00 00 00 00 00 00 F2` + 32 band levels (bytes 8–39). Only in modes 20 and 22 | no |
| `0x0E` | WINDOS | Live whole-keyboard colour: `0E R G B FF 00 00 ck7`. Only in mode 21 | no |
| `0x0C` | SET_USERPIC | Per-key colours, 7 pages × 56 bytes (128 slots × RGB, slot = column × 6 + row) | **yes**, every full upload |

**Never send:** `7F 55 AA 55 AA` (enters update mode and first **erases the keymap and key settings**),
`0xAC` (erases the flash chip), `0x2C`, `0x30`. Do not probe unknown opcodes.

### SET_LEDPARAM fields

- **Speed** 0–4, **inverted**: Cloud Driver's fastest setting (4) sends 0.
- **Brightness** 0–4.
- **Option** byte: high nibble = **play mode**; low nibble = `7` **Dazzle** (the keyboard's own colours) or
  `8` single colour (the given RGB).
  Example: Steady Stream, play mode Return, red → `07 07 02 04 18 FF 00 00`.

## Light modes

Firmware numbers differ from the order of Cloud Driver's list. Verified one by one with USB captures.

| No. | Cloud Driver (English) | Old Turkish name (Akko Light Studio) | Play modes (option high nibble) |
|---|---|---|---|
| 1 | Always On | Her Zaman Açık | — |
| 2 | Breath | Nefes | — |
| 3 | Neon | Neon | — (speed only) |
| 4 | Wave | Dalga | 2 Down, 3 Up (0 Right and 1 Left work but are hidden) |
| 5 | Ripple | Dalgalanma | — (reacts to key presses) |
| 6 | Stars twinkle | Yıldız Parıltısı | — |
| 7 | Steady Stream | Sabit Akış | 0 Zig-zag, 1 Return |
| 8 | Like Shadows | Gölgeler Gibi | — (reacts to key presses) |
| 9 | Converage | Yakınlaşma | — |
| 10 | Sine Wave | Sinüs Dalgası | — |
| 11 | Flowing Spring | Akan Nehir | 0 Out, 1 In (factory default: `0B 03 04 17 FF FF FF`) |
| 12 | Flowers Blooming | Güne Açan Çiçekler | 0 Right, 1 Left (hidden in Cloud Driver) |
| 13 | User Picture | Kullanıcı Profili | — (shows the `0x0C` pattern) |
| 14 | Laser | Lazer | — (reacts to key presses) |
| 15 | Peak Turn | Zirve Dönüşü | 0 Anti-clockwise, 1 Clockwise |
| 16 | Inclined rain | Eğimli Yağmur | — |
| 17 | Raindrop | Yağmur Damlası | — |
| 18 | Meteor | Meteor | — |
| 19 | Light Trace | Işık İzi | — (pressed key briefly goes dark) |
| 20 | Music Follow | Müzik Takibi 1 | 0 Upright, 1 Separate, 2 Intersect (draws `0x0D` data) |
| 21 | Light Shadow | Işık Gölgesi | — (shows the `0x0E` colour) |
| 22 | Music Follow | Müzik Takibi 2 | same as 20 |
| 23 | Aurora | Kuzey Işıkları | — |
| 24 | Endless | Sonsuz | 0 Right, 1 Left |

Mode 25 (animation in other models) shows nothing on this keyboard.

## Live bars (`0x0D`, modes 20 and 22)

- **Upright (0):** bands 1–16 are 16 columns from left to right. Level *n* (0–6) lights the bottom *n* rows.
- **Separate (1):** 6 rows, 2 bands per row; each row opens **from the centre outwards**.
- **Intersect (2):** 6 rows, 2 bands per row; each band lights `max(0, level − 1)` keys from the left edge,
  up to 10 keys per row (Esc–F9 width).
- Keep levels at **0–6**. 7–8 act like 6; 9 and above make random keys flicker (the firmware does not clamp them).
- Colour (option low nibble), verified: `0` keyboard palette, `1` colour cycle, `2` red inside the bar and green
  outside, `3` red, `4` the given RGB, `5`–`8` nothing.
- Cloud Driver sends about 33 packets per second. Send every frame.

## What the stock firmware cannot do

- **No live per-key RGB.** The firmware has no streaming command. The live paths are bars (`0x0D`) and one colour
  for the whole keyboard (`0x0E`). Per-key colour only exists through `0x0C`, which writes flash.
- No animation upload (mode 25, GIF): the firmware ignores it.
- The current `0x0C` pattern cannot be read back; uploading replaces the user's pattern.

## Firmware update and recovery

- Official tool: `Upgrade-Tool.exe` with the firmware file `X`. Wired mode only, 2.4 GHz receiver unplugged,
  Cloud Driver closed, only one tool open.
- The tool switches the keyboard to update mode (`3151:4016`), the bootloader erases the application and receives
  64-byte packets checked with a byte sum. There is no signature check.
- **Interrupted update:** recoverable. Disconnect all power (USB and battery), **open the tool first**, then plug the
  cable in; the tool reflashes the keyboard by itself.
- **Update finished but the firmware crashes:** no known way back over USB, since update mode can only be entered
  through a running firmware. That is why we never flash modified firmware.
- Updating can erase custom key assignments; set them again in Cloud Driver.

## Sources

- Our own tests and USB captures (Wireshark/USBPcap) on this keyboard, December 2026.
- Akko Cloud Driver V370.1.54 code, the official upgrade tool and its manual.
- Yichip YC3121 datasheet V1.2.
- [sharkfin PROTOCOL.md](https://github.com/dniminenn/sharkfin/blob/master/docs/PROTOCOL.md): the same
  ROYUAN keyboard family (destructive opcodes, update protocol).
