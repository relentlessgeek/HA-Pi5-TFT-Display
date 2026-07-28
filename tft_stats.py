#!/usr/bin/env python3
import datetime, time, psutil, spidev, numpy as np
from PIL import Image, ImageDraw, ImageFont
import lgpio

RST_PIN = 22
DC_PIN  = 17
BLK_PIN = 27

SPI_PORT     = 0
SPI_DEVICE   = 0
SPI_MODE     = 0b11
SPI_SPEED_HZ = 40000000
WIDTH        = 240
HEIGHT       = 240
BLACK        = (0, 0, 0)
WHITE        = (255, 255, 255)
BLUE         = (0, 0, 255)
YELLOW       = (255, 255, 0)
GREEN        = (0, 255, 0)

ST7789_CASET = 0x2A
ST7789_RASET = 0x2B
ST7789_RAMWR = 0x2C

def _image_to_data(image):
    pb = np.array(image.convert('RGB')).astype('uint16')
    colour = ((pb[:,:,0] & 0xF8) << 8) | ((pb[:,:,1] & 0xFC) << 3) | (pb[:,:,2] >> 3)
    return np.dstack(((colour >> 8) & 0xFF, colour & 0xFF)).flatten().tolist()

class ST7789Display:
    def __init__(self):
        print("Opening gpiochip0...")
        self._h = lgpio.gpiochip_open(0)
        print(f"GPIO handle: {self._h}")
        print("Claiming GPIO pins...")
        lgpio.gpio_claim_output(self._h, DC_PIN)
        print(f"DC pin {DC_PIN} claimed")
        lgpio.gpio_claim_output(self._h, RST_PIN)
        print(f"RST pin {RST_PIN} claimed")
        lgpio.gpio_claim_output(self._h, BLK_PIN)
        print(f"BLK pin {BLK_PIN} claimed")
        lgpio.gpio_write(self._h, BLK_PIN, 1)
        print("Backlight ON")

        self._spi = spidev.SpiDev()
        self._spi.open(SPI_PORT, SPI_DEVICE)
        self._spi.max_speed_hz = SPI_SPEED_HZ
        self._spi.mode = SPI_MODE
        self.width  = WIDTH
        self.height = HEIGHT
        self._reset()
        self._init()

    def _reset(self):
        print("Resetting display...")
        lgpio.gpio_write(self._h, RST_PIN, 1); time.sleep(0.1)
        lgpio.gpio_write(self._h, RST_PIN, 0); time.sleep(0.1)
        lgpio.gpio_write(self._h, RST_PIN, 1); time.sleep(0.1)
        print("Reset done")

    def _send(self, data, is_data=True, chunk_size=4096):
        lgpio.gpio_write(self._h, DC_PIN, 1 if is_data else 0)
        if isinstance(data, int):
            data = [data & 0xFF]
        for start in range(0, len(data), chunk_size):
            self._spi.writebytes(data[start:start + chunk_size])

    def _command(self, data): self._send(data, is_data=False)
    def _data(self, data):    self._send(data, is_data=True)

    def _init(self):
        print("Initialising display registers...")
        time.sleep(0.010)
        self._command(0x11); time.sleep(0.150)
        self._command(0x36); self._data(0x00)
        self._command(0x3A); self._data(0x05)
        self._command(0xB2); self._data(0x0C); self._data(0x0C)
        self._command(0xB7); self._data(0x35)
        self._command(0xBB); self._data(0x1A)
        self._command(0xC0); self._data(0x2C)
        self._command(0xC2); self._data(0x01)
        self._command(0xC3); self._data(0x0B)
        self._command(0xC4); self._data(0x20)
        self._command(0xC6); self._data(0x0F)
        self._command(0xD0); self._data(0xA4); self._data(0xA1)
        self._command(0x21)
        self._command(0xE0)
        for b in [0x00,0x19,0x1E,0x0A,0x09,0x15,0x3D,0x44,0x51,0x12,0x03,0x00,0x3F,0x3F]:
            self._data(b)
        self._command(0xE1)
        for b in [0x00,0x18,0x1E,0x0A,0x09,0x25,0x3F,0x43,0x52,0x33,0x03,0x00,0x3F,0x3F]:
            self._data(b)
        self._command(0x29); time.sleep(0.100)
        print("Display init done")

    def _set_window(self, x0=0, y0=0, x1=None, y1=None):
        if x1 is None: x1 = self.width  - 1
        if y1 is None: y1 = self.height - 1
        self._command(ST7789_CASET)
        self._data([x0 >> 8, x0 & 0xFF, x1 >> 8, x1 & 0xFF])
        self._command(ST7789_RASET)
        self._data([y0 >> 8, y0 & 0xFF, y1 >> 8, y1 & 0xFF])
        self._command(ST7789_RAMWR)

    def display(self, image):
        self._set_window()
        self._data(_image_to_data(image))

    def clear(self, colour=BLACK):
        self.display(Image.new('RGB', (self.width, self.height), colour))

    def cleanup(self):
        lgpio.gpio_write(self._h, BLK_PIN, 0)
        self._spi.close()
        lgpio.gpiochip_close(self._h)

def get_cpu_temp():
    for path in ["/sys/class/thermal/thermal_zone0/temp",
                 "/sys/class/thermal/thermal_zone1/temp"]:
        try:
            with open(path) as f:
                return round(float(f.read()) / 1000, 1)
        except Exception:
            continue
    return 0.0

def get_stats():
    mem  = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    return {
        'cpu_pct':       psutil.cpu_percent(interval=0.5),
        'cpu_temp':      get_cpu_temp(),
        'mem_total_gb':  round(mem.total  / 2**30, 1),
        'mem_used_gb':   round(mem.used   / 2**30, 1),
        'mem_free_gb':   round(mem.free   / 2**30, 1),
        'mem_pct':       mem.percent,
        'disk_total_gb': round(disk.total / 2**30, 0),
        'disk_used_gb':  round(disk.used  / 2**30, 0),
        'disk_free_gb':  round(disk.free  / 2**30, 0),
        'disk_pct':      round(disk.percent, 0),
    }

def draw_rotated_text(image, text, position, angle, font, fill=WHITE):
    draw = ImageDraw.Draw(image)
    bbox = draw.textbbox((0, 0), text, font=font)
    w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    text_img = Image.new('RGBA', (w, h + 6), (0, 0, 0, 0))
    ImageDraw.Draw(text_img).text((0, 0), text, font=font, fill=fill)
    rotated = text_img.rotate(angle, expand=True)
    image.paste(rotated, position, rotated)

def build_frame(stats, mode, font):
    img = Image.new('RGB', (WIDTH, HEIGHT), BLACK)
    now = datetime.datetime.now()
    ram_labels = ["RAM (tot.)", "RAM (use)", "RAM (free)", "RAM %"]
    ram_values = [f"{stats['mem_total_gb']} G", f"{stats['mem_used_gb']} G",
                  f"{stats['mem_free_gb']} G",  f"{stats['mem_pct']}%"]
    disk_labels = ["Disk (tot.)", "Disk (use)", "Disk (free)", "Disk %"]
    disk_values = [f"{stats['disk_total_gb']:.0f} G", f"{stats['disk_used_gb']:.0f} G",
                   f"{stats['disk_free_gb']:.0f} G",  f"{stats['disk_pct']:.0f}%"]
   
    draw_rotated_text(img, now.strftime("%d/%m/%Y"), (220, 0),   270, font, WHITE)
    draw_rotated_text(img, now.strftime("%H:%M:%S"), (190, 0),   270, font, WHITE)
    draw_rotated_text(img, "CPU Load",               (146, 0),   270, font, GREEN)
    draw_rotated_text(img, f"{stats['cpu_pct']}%",   (146, 150), 270, font, GREEN)
    draw_rotated_text(img, "CPU Temp",               (114, 0),   270, font, GREEN)
    draw_rotated_text(img, f"{stats['cpu_temp']}°",  (114, 150), 270, font, GREEN)
    draw_rotated_text(img, ram_labels[mode], (82, 0),   270, font, GREEN)
    draw_rotated_text(img, ram_values[mode], (82, 150), 270, font, GREEN)
    draw_rotated_text(img, disk_labels[mode], (50, 0),   270, font, GREEN)
    draw_rotated_text(img, disk_values[mode], (50, 150), 270, font, GREEN)   
    return img

def main():
    print("Initialising ST7789 display...")
    disp = ST7789Display()
    disp.clear()
    print("Display ready.")
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 24)
    except Exception as e:
        print(f"Font warning: {e}")
        font = ImageFont.load_default()

    mode, last_second = 0, ""
    try:
        while True:
            current_second = datetime.datetime.now().strftime("%H:%M:%S")
            if current_second == last_second:
                time.sleep(0.5)
                continue
            last_second = current_second
            try:
                stats = get_stats()
                disp.display(build_frame(stats, mode, font))
                print(f"{current_second} | CPU {stats['cpu_pct']}% "
                      f"{stats['cpu_temp']}°C | MEM {stats['mem_pct']}% "
                      f"| DISK {stats['disk_pct']}%")
            except Exception as e:
                print(f"Frame error: {e}")
            mode = (mode + 1) % 4
            time.sleep(2) 
    except KeyboardInterrupt:
        print("Interrupted.")
    finally:
        print("Cleaning up.")
        disp.clear()
        disp.cleanup()

if __name__ == '__main__':
    main()
