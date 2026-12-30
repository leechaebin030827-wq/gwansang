"""Run via systemd. Accept only eight RGB triples on a local GPIO-group socket."""

import grp
import os
import socket
from rpi_ws281x import PixelStrip, Color

path = "/run/gwansang/pixels"
strip = PixelStrip(8, 18, 800000, 10, False, 38, 0)
strip.begin()
with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as server:
    if os.path.exists(path):
        os.unlink(path)
    server.bind(path)
    os.chown(path, 0, grp.getgrnam("gpio").gr_gid)
    os.chmod(path, 0o660)
    server.settimeout(1.8)
    try:
        while True:
            try:
                data = server.recv(25)
            except socket.timeout:
                data = bytes(24)
            if len(data) == 24:
                for i in range(8):
                    strip.setPixelColor(i, Color(*data[i * 3 : i * 3 + 3]))
                strip.show()
    finally:
        for i in range(8):
            strip.setPixelColor(i, 0)
        strip.show()
