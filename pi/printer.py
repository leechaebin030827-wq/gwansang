"""S1 Classic Bluetooth transport. One job, one explicit confirmation."""

import os
from contextlib import suppress
import re
import socket
import subprocess
import sys
import time
from contextlib import contextmanager

STATUS = bytes.fromhex("10 ff 40")
START = bytes(12) + bytes.fromhex("10 ff f1 03")
STOP = bytes.fromhex("10 ff f1 45")
FEED = bytes.fromhex("1b 4a 50")


class PrinterFault(Exception):
    pass


class Unconfirmed(Exception):
    pass


def address():
    name = os.environ.get("POST_PRINTER", "PPS1_048F")
    if re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", name):
        return name
    result = subprocess.run(
        ["bluetoothctl", "devices", "Paired"], capture_output=True, text=True, timeout=5, check=True
    )
    for line in result.stdout.splitlines():
        parts = line.split(maxsplit=2)
        if len(parts) == 3 and parts[2] == name:
            return parts[1]
    raise PrinterFault("블루투스에서 " + name + " 페어링을 확인하세요.")


@contextmanager
def link():
    if sys.platform == "darwin":
        import serial

        with serial.Serial(
            os.environ.get("POST_PORT", "/dev/cu.PPS1_048F"), 115200, timeout=0.1, write_timeout=6
        ) as port:
            port.reset_input_buffer()

            def send(data):
                if port.write(data) != len(data):
                    raise OSError("incomplete write")

            def receive(timeout):
                port.timeout = timeout
                first = port.read(1)
                return first + port.read(port.in_waiting)

            yield send, receive
    else:
        with socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM) as bt:
            bt.settimeout(8)
            bt.connect((address(), int(os.environ.get("POST_CHANNEL", "1"))))

            def receive(timeout):
                bt.settimeout(timeout)
                try:
                    part = bt.recv(512)
                    if not part:
                        raise OSError("disconnected")
                    return part
                except (TimeoutError, BlockingIOError):
                    return b""
                finally:
                    bt.settimeout(8)

            yield bt.sendall, receive


def raster(image):
    if image.width != 384 or image.mode != "1":
        raise ValueError("S1 needs 384 dots in 1-bit mode")
    for y in range(0, image.height, 255):
        height = min(255, image.height - y)
        data = image.crop((0, y, 384, y + height)).tobytes()
        yield bytes([29, 118, 48, 0, 48, 0, height, 0]) + bytes(v ^ 255 for v in data)


def check(send, receive, wait_idle=False):
    send(STATUS)
    reply = receive(2)
    if not reply:
        raise PrinterFault("프린터 전원과 블루투스 연결을 확인하세요.")
    reply += receive(0.13)
    state = reply[-1]
    for bit, action in [
        (2, "뚜껑을 닫아 주세요."),
        (4, "감열지를 넣어 주세요."),
        (0x50, "프린터를 식혀 주세요."),
        (8, "프린터를 충전해 주세요."),
    ]:
        if state & bit:
            raise PrinterFault(action)
    if state & 1 and not wait_idle:
        raise PrinterFault("앞선 인쇄가 끝날 때까지 기다려 주세요.")
    return not (state & 1)


def job(image, send, receive, progress):
    check(send, receive)
    reply = b""

    def ingest(data):
        nonlocal reply
        reply = (reply + data)[-1024:]
        for code, reason in [(1, "용지"), (2, "뚜껑"), (3, "과열"), (19, "과열"), (4, "배터리")]:
            if bytes([255, code]) in reply:
                raise Unconfirmed(reason + " 상태와 이미 나온 용지를 확인하세요.")

    stopped = False
    try:
        send(START)
        sent = 0
        for block in raster(image):
            for start in range(0, len(block), 1024):
                send(block[start : start + 1024])
                ingest(receive(0.012))
            sent += block[6]
            progress(f"편지를 전송하고 있어요   {int(sent*100/image.height)}%")
        send(FEED)
        ingest(receive(0.12))
        early = b"OK" in reply or b"\xaa" in reply
        reply = b""
        send(STOP)
        stopped = True
        progress("프린터의 완료 응답을 기다리고 있어요.")
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            ingest(receive(2))
            if b"OK" in reply or b"\xaa" in reply or early:
                while time.monotonic() < deadline:
                    if check(send, receive, wait_idle=True):
                        return
                    time.sleep(0.4)
                break
        raise Unconfirmed("완료 응답이 없어요. 종이를 먼저 확인하세요.")
    except (OSError, PrinterFault) as exc:
        raise Unconfirmed("인쇄 중 연결이나 상태가 바뀌었어요. 용지를 확인하세요.") from exc
    finally:
        if not stopped:
            with suppress(OSError):
                send(STOP)


def print_one(image, progress):
    try:
        with link() as (send, receive):
            job(image, send, receive, progress)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise PrinterFault("S1 전원과 블루투스 연결을 확인하세요.") from exc
