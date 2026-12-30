"""Device I/O is isolated from the UI and has no desktop GPIO dependencies."""

import os
import socket
import threading
import time
from queue import SimpleQueue

from PIL import Image
import cv2
import numpy as np
from reading import ASSETS, READING_SECONDS

OFF = (0, 0, 0)
GOLD = (245, 220, 0)
GREEN = (64, 236, 0)
CARMINE = (247, 52, 34)


def lights(s, now):
    phase = s.phase
    age = now - s.entered
    green = phase == "home" or (phase == "live" and s.ready)
    pixels = [OFF] * 8
    if phase == "home":
        k = int(age * 3) % 14
        pixels[min(k, 14 - k)] = GOLD
    elif phase == "live":
        pixels = [GREEN] * 8 if s.ready else [CARMINE] * 8
    elif phase == "count":
        pixels = [GOLD if i >= int(age * 8 / 3) else OFF for i in range(8)]
    elif phase == "review":
        pixels = [GREEN, OFF] * 4
    elif phase == "reading":
        pixels = [GOLD if i <= int(age * 8 / READING_SECONDS) else OFF for i in range(8)]
    elif phase == "printing":
        pixels = [GREEN if (i - int(age * 9)) % 8 < 3 else OFF for i in range(8)]
    elif phase in ("camera_error", "fault", "unsure"):
        pixels = [CARMINE if int(age * 3) % 2 else OFF] * 8
    else:
        pixels = [GREEN] * 8
    return green, pixels


class Camera:
    def __init__(self, detector, pi, demo):
        self.started = time.monotonic()
        self.closed = threading.Event()
        self.latest = None
        self.error = False
        self.worker = threading.Thread(target=self.run, args=(detector, pi, demo), daemon=True)
        self.worker.start()

    def run(self, detector, pi, demo):
        camera = None
        try:
            if demo:
                sample = detector.inspect(cv2.imread(str(ASSETS / "sample.jpg")))
                while not self.closed.is_set():
                    self.latest = (time.monotonic(), *sample)
                    self.closed.wait(0.05)
                return
            elif pi:
                from picamera2 import Picamera2

                camera = Picamera2()
                config = camera.create_video_configuration(
                    main={"size": (640, 480), "format": "RGB888"}, buffer_count=3
                )
                camera.configure(config)
                camera.start()
            else:
                camera = cv2.VideoCapture(int(os.environ.get("POST_CAMERA", "0")))
                if not camera.isOpened():
                    raise OSError("Camera unavailable")
            while not self.closed.is_set():
                if pi:
                    frame = camera.capture_array()
                else:
                    ok, frame = camera.read()
                    if not ok:
                        raise OSError("Camera unavailable")
                h, w = frame.shape[:2]
                ch, cw = min(h, w * 3 // 4), min(w, h * 4 // 3)
                frame = frame[(h - ch) // 2 : (h + ch) // 2, (w - cw) // 2 : (w + cw) // 2]
                if os.environ.get("POST_FLIP") == "1":
                    frame = cv2.rotate(frame, cv2.ROTATE_180)
                timestamp = time.monotonic()
                self.latest = (timestamp, *detector.inspect(frame, mirror=not pi))
                self.closed.wait(0.015)
        except Exception as error:
            print("Camera:", type(error).__name__, flush=True)
            self.error = True
        finally:
            if camera is not None:
                if pi:
                    camera.close()
                else:
                    camera.release()
            self.latest = None

    def close(self):
        self.closed.set()
        self.worker.join(0.4)
        self.latest = None


class TFT:
    def __init__(self):
        from gpiozero import DigitalOutputDevice
        import spidev

        self.dc = DigitalOutputDevice(24)
        self.reset = DigitalOutputDevice(25)
        self.spi = spidev.SpiDev()
        self.spi.open(0, 0)
        self.spi.max_speed_hz = 2000000
        self.spi.mode = 0
        self.reset.on()
        time.sleep(0.04)
        self.reset.off()
        time.sleep(0.03)
        self.reset.on()
        time.sleep(0.15)
        self.command(0x11)
        time.sleep(0.13)
        self.command(0x3A, [0x55])
        self.command(0x36, [int(os.environ.get("POST_MADCTL", "0x70"), 0)])
        self.command(0x21 if os.environ.get("POST_INVERT", "1") == "1" else 0x20)
        self.command(0x29)
        self.x = int(os.environ.get("POST_X", "40"))
        self.y = int(os.environ.get("POST_Y", "53"))

    def command(self, instruction, data=None):
        self.dc.off()
        self.spi.writebytes([instruction])
        if data:
            self.dc.on()
            self.spi.writebytes(data)

    def draw(self, image):
        # The scanner's ST7789 uses landscape RAM addressing and is mounted upside down.
        if os.getenv("POST_ROTATE", "180") == "180":
            image = image.transpose(Image.Transpose.ROTATE_180)
        for code, offset, length in [(0x2A, self.x, 240), (0x2B, self.y, 135)]:
            end = offset + length - 1
            self.command(code, [offset >> 8, offset & 255, end >> 8, end & 255])
        self.command(0x2C)
        self.dc.on()
        r, g, b = np.asarray(image, dtype=np.uint16).transpose(2, 0, 1)
        pixels = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
        self.spi.writebytes2(pixels.astype(">u2").tobytes())

    def close(self):
        self.command(0x28)
        self.spi.close()
        self.dc.close()
        self.reset.close()


class Panel:
    def __init__(self):
        from gpiozero import Button, LED

        self.events = SimpleQueue()
        self.trigger = Button(17, pull_up=True, bounce_time=0.07)
        self.ok = Button(23, pull_up=True, bounce_time=0.07)
        self.trigger.when_pressed = lambda: self.events.put("trigger")
        self.ok.when_pressed = lambda: self.events.put("ok")
        self.green = LED(22)
        self.red = LED(27)
        self.strip = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.strip.setblocking(False)
        self.screen = TFT()
        self.pixel_socket = "/run/sdm-neopixel/pixels.sock" if os.path.exists("/run/sdm-neopixel/pixels.sock") else "/run/gwansang/pixels"
        self.previous_mini = None
        self.sent = None
        self.last = 0
        self.no_strip = False

    def display(self, mini, green, pixels):
        self.green.value = green
        self.red.value = not green
        data = bytes(v for color in pixels for v in color)
        if data != self.sent or time.monotonic() - self.last > 0.5:
            try:
                self.strip.sendto(data, self.pixel_socket)
                self.no_strip = False
            except OSError:
                if not self.no_strip:
                    print("NeoPixel service unavailable", flush=True)
                self.no_strip = True
            self.sent = data
            self.last = time.monotonic()
        if mini != self.previous_mini:
            self.screen.draw(mini)
            self.previous_mini = mini

    def close(self):
        for device in (self.trigger, self.ok, self.green, self.red, self.strip, self.screen):
            device.close()
