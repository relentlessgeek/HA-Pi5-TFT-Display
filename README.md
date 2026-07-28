# HA TFT Stats Display

A Home Assistant local add-on that displays live system stats on an ST7789 240×240 TFT screen connected to a Raspberry Pi 5. Built for Home Assistant OS (HAOS) running on a Pi 5 with a 3D-printed custom case.

## What it displays

The screen updates every second and shows:

- Date and time
- CPU load (%)
- CPU temperature (°C)
- RAM — cycles through total / used / free / percent every second
- Disk — cycles through total / used / free / percent every second

## Hardware

| Component | Details |
|---|---|
| Single-board computer | Raspberry Pi 5 |
| Display | ST7789 240×240 IPS TFT |
| Interface | Hardware SPI |
| Case | Custom 3D printed |

### Wiring

| ST7789 Pin | Pi 5 GPIO | Pi 5 Physical Pin |
|---|---|---|
| GND | GND | Pin 9 |
| VCC | 3.3V | Pin 17 |
| SCK | GPIO 11 (SPI SCLK) | Pin 23 |
| SDA | GPIO 10 (SPI MOSI) | Pin 19 |
| RES | GPIO 22 | Pin 15 |
| DC | GPIO 17 | Pin 11 |
| BLK | GPIO 27 | Pin 13 |

## Software

- **Home Assistant OS** 17.3+
- **HA Core** 2026.5+
- Python 3.11 (inside Docker container)
- `rpi-lgpio` — GPIO access inside Docker on Pi 5
- `spidev` — SPI bus access
- `Pillow` — image and text rendering
- `numpy` — fast pixel conversion
- `psutil` — system stats

## Installation

### Prerequisites

**1. Enable SPI** on the boot partition. SSH into the HAOS host on port 22222 (see [Host SSH Access](#host-ssh-access) below) and add these lines to `/mnt/boot/config.txt`:

```
dtparam=spi=on
dtoverlay=spi0-1cs
```

Then reboot:
```bash
reboot
```

**2. Verify SPI is available** after reboot:
```bash
ls /dev/spidev*
# Should show /dev/spidev0.0
```

### Add-on installation

**1. Copy the add-on files** to your Pi using the SSH add-on (port 22) terminal:

```bash
mkdir -p /addons/tft_display
```

Then copy `tft_stats.py`, `Dockerfile`, and `config.yaml` into `/addons/tft_display/`.

**2. Install the add-on** in the HA web UI:

- Go to **Settings → Add-ons → Add-on Store**
- Click the three-dot menu (⋮) → **Check for updates**
- Find **TFT Stats Display** under Local add-ons
- Click **Install** (first build takes 5–10 minutes)

**3. Configure the add-on:**

- Enable **Start on boot**
- Enable **Watchdog** (auto-restarts on crash)
- Click **Start**

**4. Monitor the log** — you should see:

```
Initialising ST7789 display...
Display ready.
14:23:01 | CPU 12.3% 52.1°C | MEM 34.0% | DISK 18.0%
```

## Files

```
tft_display/
├── config.yaml      # HA Supervisor add-on configuration
├── Dockerfile       # Docker image definition
└── tft_stats.py     # Main display script
```

### config.yaml

```yaml
name: "TFT Stats Display"
description: "Displays system stats on the ST7789 240x240 TFT screen"
version: "1.0.10"
slug: "tft_display"
init: false
arch:
  - aarch64
devices:
  - /dev/spidev0.0
  - /dev/gpiochip0
  - /dev/gpiomem0
  - /dev/gpiomem4
full_access: true
```

> **Note:** Both `devices` and `full_access: true` are required together. `full_access` alone is not sufficient for GPIO access on HAOS with the Pi 5.

### Dockerfile

```dockerfile
FROM ghcr.io/home-assistant/base-debian:bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    python3-dev \
    gcc \
    swig \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install --break-system-packages \
    lgpio \
    rpi-lgpio \
    spidev \
    Pillow \
    numpy \
    psutil

COPY tft_stats.py /tft_stats.py

CMD ["python3", "-u", "/tft_stats.py"]
```

## Customisation

### Colours

Edit the colour constants at the top of `tft_stats.py`:

```python
BLACK  = (0,   0,   0)
BLUE   = (0,   0,   255)   # Date and time
YELLOW = (255, 255, 0)     # Stats labels and values
WHITE  = (255, 255, 255)   # Default text
```

Reduce values to dim the display, for example `(200, 200, 0)` for a less bright yellow.

### Update rate

The display updates once per second by default. To slow it down, add a sleep at the end of the main loop in `tft_stats.py`:

```python
display_mode = (display_mode + 1) % 4
time.sleep(2)   # Add this line for 2-second updates
```

### Font size

Change the font size in `main()`:

```python
font_large = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 24)
```

If you increase the font size, also increase the spacing between rows by adjusting the x-position values in `build_frame()`.

## Making changes

| Change | Action needed |
|---|---|
| Edit `tft_stats.py` only | Rebuild |
| Edit `config.yaml` only | Restart (bump version number) |
| Edit `Dockerfile` | Rebuild |

To rebuild: **Settings → Add-ons → TFT Stats Display → three-dot menu → Rebuild**

## Host SSH Access

HAOS doesn't expose the host filesystem to add-on containers or the standard SSH add-on. To access the host directly (needed to edit `config.txt` for SPI, or to mount partitions):

1. Generate an SSH key pair on your PC: `ssh-keygen -t ed25519`
2. Create a USB drive with a FAT32 partition labelled `CONFIG`
3. Place your public key (`id_ed25519.pub`) in a file called `authorized_keys` (no extension) in the root of the partition — saved with Unix (LF) line endings
4. In the SSH add-on terminal run: `ha os import`
5. Connect: `ssh root@homeassistant.local -p 22222`

The key is stored permanently — you won't need the USB drive again.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Add-on won't install | Syntax error in `config.yaml` | Check with `ha supervisor logs` |
| `can not open gpiochip` | Missing device mappings | Ensure both `devices` list and `full_access: true` are in `config.yaml` |
| Screen completely dark | SPI not enabled or wiring issue | Check `/mnt/boot/config.txt` has `dtparam=spi=on`; check wiring |
| Stats in log but blank screen | GPIO working, SPI not passing through | Check `devices` includes `/dev/spidev0.0` |
| Build takes 10+ minutes | Normal on first build | Docker caches layers; subsequent builds are faster |
| Version not updating | HA Supervisor cache | Run `ha addons reload` then rebuild; or uninstall and reinstall |

## Background and lessons learned

Getting GPIO access working inside a Docker container on HAOS on a Pi 5 is non-trivial. Key findings from this project:

- **`RPi.GPIO` does not work in HAOS containers** — it detects it isn't on a Pi and refuses to run
- **`lgpio` alone does not work** — it cannot open `/dev/gpiochip0` without the correct combination of device mappings
- **`rpi-lgpio` bridges the gap** — installing both `lgpio` and `rpi-lgpio` via pip provides a working GPIO implementation
- **`full_access: true` alone is insufficient** — you must also explicitly list the required devices in `config.yaml`
- **sysfs GPIO is deprecated** — `/sys/class/gpio` is not available in the HAOS kernel
- **The Pi 5 uses `gpiochip0`** — identified via `raspberrypi,rp1-gpio` label, not `gpiochip4` as often documented for Pi 5

## Credits

Display driver based on [Python_ST7789](https://github.com/solinnovay/Python_ST7789) by solinnovay, with GPIO/SPI wrappers from [Adafruit_Python_GPIO](https://github.com/adafruit/Adafruit_Python_GPIO).
