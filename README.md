# TUF Light Sync

Sync the keyboard backlight of an ASUS TUF laptop with your **screen colors** and **music**, using a single Python script and no lighting software.

Built and tested on the **ASUS TUF Gaming A15 FA506IC**. It should also work on other TUF laptops whose keyboard RGB is controlled through the ASUS system driver (ATK ACPI) rather than USB.

## Features

- **Screen mode:** the keyboard follows the average color of your screen (movies, videos, games).
- **Music mode:** the keyboard reacts to any audio playing on your PC (bass = red, mids = green, highs = blue).
- **Both mode:** screen colors, with brightness pulsing to the music.
- **Adjustable brightness:** set it at launch or change it live with `+` and `-`.
- **Adjustable update speed:** change `FPS` in the script.
- No Armoury Crate, SignalRGB or OpenRGB needed.

## Requirements

- Windows 10 / 11
- Python 3.9 or newer
- ASUS System Control Interface driver (installed by default on ASUS laptops; check Device Manager > System devices)
- Python packages: `mss`, `numpy`, `soundcard`

## Installation

```
pip install mss numpy soundcard
```

Download `tuf_sync_acpi.py` and save it in a folder of your choice.

## Usage

1. **Quit G-Helper and Armoury Crate completely** (right-click the tray icon > Quit, and end any leftover processes in Task Manager). They re-apply their own lighting and will override this script.
2. Set the keyboard backlight to maximum with the Fn keys.
3. Open **Command Prompt as Administrator** and go to the script folder:

```
cd C:\path\to\your\folder
```

4. Test that it works:

```
python tuf_sync_acpi.py test
```

The keyboard should cycle through red, green, blue and white.

5. Run a mode:

```
python tuf_sync_acpi.py screen
python tuf_sync_acpi.py music
python tuf_sync_acpi.py both
```

Press `Ctrl+C` to stop.

### Options

| Option | Description | Example |
| --- | --- | --- |
| `--brightness` | Color brightness multiplier (1.0 = normal) | `--brightness 1.5` |
| `--cmd` | First command byte sent to the driver (default `0xB4`). Try `0` or `1` if the test does nothing | `--cmd 0` |

Examples:

```
python tuf_sync_acpi.py screen --brightness 1.5
python tuf_sync_acpi.py both --cmd 0 --brightness 1.3
```

### Controls while running

| Key | Action |
| --- | --- |
| `+` | Increase brightness |
| `-` | Decrease brightness |
| `Ctrl+C` | Stop |

### Changing the update rate

Open `tuf_sync_acpi.py` and edit this line near the top:

```python
FPS = 12
```

Higher values give smoother changes but use more CPU. Values above about 25 usually give no visible improvement because the system driver is the bottleneck.

## Restoring your normal lighting

After stopping the script, reopen G-Helper (or Armoury Crate) and select your usual lighting mode.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| "Could not open the ASUS system driver" | Run Command Prompt as Administrator. Check that ASUS System Control Interface is installed. |
| Test runs but the keyboard does not change | Quit G-Helper and Armoury Crate completely. Raise Fn keyboard brightness. Try `--cmd 0` and `--cmd 1`. |
| Music mode errors about `numpy` or `fromstring` | `pip install --upgrade soundcard` |
| Colors look washed out | Lower `--brightness`. Very high values push all color channels to maximum. |
| Only one color shown on the whole keyboard | Expected: single-zone RGB keyboards show one color at a time. |

## How it works

- **Keyboard:** the script talks to the ASUS ATK ACPI driver (`\\.\ATKACPI`) and sends a keyboard RGB command for the static mode. The same interface is used by projects such as [G-Helper](https://github.com/seerge/g-helper) and the Linux `asus-wmi` driver.
- **Screen:** `mss` grabs the primary monitor, the image is downsampled, and the average color is boosted slightly in saturation.
- **Audio:** `soundcard` records the default speaker's loopback, and an FFT splits the sound into bass, mid and treble bands with automatic gain.
- Colors are smoothed between frames to avoid flicker.

## Limitations

- Windows only.
- Single color for the whole keyboard (no per-key or per-zone effects).
- Only the primary monitor is captured.
- Update rate is limited by the system driver (about 10 to 20 updates per second).
- Not tested on models other than the FA506IC.

## Disclaimer

This project is not affiliated with or endorsed by ASUS. It sends lighting commands to the system driver; use it at your own risk. No warranty is provided.

## License

MIT. Add a `LICENSE` file to your repository to apply it.
