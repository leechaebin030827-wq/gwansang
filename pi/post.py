"""관상우체국 kiosk. Space = trigger, Return = OK, D = demo/camera, Esc = exit."""

import argparse
from collections import deque
import os
import queue
import threading
import time


os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
import pygame
import hardware
import paper
import printer
from reading import Detector, TOPICS, read_face, READING_SECONDS


class Post:
    def __init__(self, pi=False, demo=False):
        self.pi = pi
        self.demo = demo
        self.recent = deque(maxlen=9)
        self.detector = Detector()
        self.camera = None
        self.jobs = queue.SimpleQueue()
        self.last_press = -1
        self.reset(time.monotonic())

    def reset(self, now):
        self.stop_camera()
        self.photo = self.face = self.letter = self.receipt = self.stamp = None
        self.ready = False
        self.stable = None
        self.topic = 0
        self.page = 0
        self.result_page = 0
        self.message = ""
        self.hint = "카메라를 준비하고 있어요"
        self.go("home", now)

    def go(self, phase, now):
        self.phase = phase
        self.entered = now

    def stop_camera(self):
        if self.camera:
            self.camera.close()
            self.camera = None

    def start_camera(self, now):
        self.stop_camera()
        self.photo = self.face = None
        self.stable = None
        self.ready = False
        self.hint = "카메라를 준비하고 있어요"
        self.camera = hardware.Camera(self.detector, self.pi, self.demo)
        self.go("live", now)

    def send(self):
        def progress(message):
            self.jobs.put(("printing", message))

        try:
            printer.print_one(self.receipt, progress)
            self.jobs.put(("printed", ""))
        except printer.PrinterFault as error:
            self.jobs.put(("fault", str(error)))
        except printer.Unconfirmed as error:
            self.jobs.put(("unsure", str(error)))
        except Exception:
            self.jobs.put(("unsure", "프린터의 연결과 출력물을 확인해 주세요."))

    def press(self, key, now):
        if now - self.last_press < 0.23 or self.phase in ("printing", "reading"):
            return
        self.last_press = now
        if key == "preview":
            if self.phase in ("result", "fault", "unsure"):
                self.page = 0
                self.go("paper", now)
            return
        if key == "switch" and not self.pi:
            self.reset(now)
            self.demo = not self.demo
            return
        ok = key == "ok"
        if self.phase in ("home", "live") and ok:
            self.topic = (self.topic + 1) % len(TOPICS)
            self.entered = now
        elif self.phase == "home":
            self.start_camera(now)
        elif self.phase == "live":
            last_frame = self.camera.latest
            if (
                self.ready
                and last_frame
                and last_frame[2] is not None
                and now - last_frame[0] < 0.6
            ):
                self.go("count", now)
        elif self.phase == "count":
            if ok:
                self.go("live", now)
        elif self.phase == "review":
            if ok:
                self.letter = read_face(self.photo, self.face, self.topic, recent=self.recent)
                self.recent.appendleft(self.letter.title)
                self.stamp = paper.stamp(self.letter.portrait)
                self.receipt = paper.receipt_image(self.letter)
                self.go("reading", now)
            else:
                self.start_camera(now)
        elif self.phase == "plans":
            if ok:
                self.go("result", now)
        elif self.phase == "result" and not ok and self.result_page < 2:
            self.result_page += 1
            self.entered = now
        elif self.phase in ("result", "fault") and ok:
            if self.demo:
                self.go("paper", now)
            else:
                self.message = "S1 프린터에 연결하고 있어요."
                self.go("printing", now)
                threading.Thread(target=self.send, daemon=True).start()
        elif self.phase == "unsure" and ok:
            self.go("result", now)
        elif self.phase == "paper" and ok and self.page == self.last_sheet and not self.demo:
            self.go("result", now)
        elif self.phase == "paper" and ok and self.page < self.last_sheet:
            self.page += 1
            self.entered = now
        elif self.phase == "camera_error" and ok:
            self.start_camera(now)
        else:
            self.reset(now)

    @property
    def last_sheet(self):
        if self.receipt is None:
            return 0
        return (self.receipt.height - 340 + 299) // 300

    def timeout(self):
        return {
            "home": float("inf"),
            "printed": 10,
            "printing": 90,
            "live": 75,
            "review": 40,
            "plans": 75,
            "result": 75,
            "paper": 45,
        }.get(self.phase, 30)

    def tick(self, now):
        age = now - self.entered
        if self.phase == "printing":
            while not self.jobs.empty():
                phase, self.message = self.jobs.get_nowait()
                if phase != "printing":
                    self.go(phase, now)
            return
        if age >= self.timeout():
            self.reset(now)
        elif self.phase in ("live", "count"):
            result = self.camera.latest
            if (
                self.camera.error
                or (result is None and now - self.camera.started > 12)
                or (result and now - result[0] > 3)
            ):
                self.stop_camera()
                self.photo = self.face = None
                self.ready = False
                self.message = "카메라 연결과 접근 권한을 확인하세요."
                self.go("camera_error", now)
                return
            if result is None:
                return
            timestamp, self.photo, self.face, self.hint = result
            if self.face is None or now - timestamp > 0.65:
                if now - timestamp > 0.65:
                    self.hint = "카메라 신호를 기다리고 있어요"
                self.stable = None
                self.ready = False
                if self.phase == "count":
                    self.go("live", now)
                return
            if self.stable is None:
                self.stable = timestamp
            self.ready = timestamp - self.stable >= 0.35
            if not self.ready:
                self.hint = "잠시 그대로 있어 주세요"
            if self.phase == "count" and timestamp >= self.entered + 3:
                self.stop_camera()
                self.ready = False
                self.go("review", now)
        elif self.phase == "reading" and age >= READING_SECONDS:
            self.go("plans", now)


def click(pos, pi, phase):
    x, y = pos
    if not pi:
        cx, cy = paper.OK_CENTER
        if (cx - x) ** 2 + (cy - y) ** 2 <= 47**2:
            return "ok"
        x -= paper.MAIN_X
        y -= paper.MAIN_Y
    if phase == "plans":
        left, top, right, bottom = paper.PLAN_OK
        return "ok" if left <= x <= right and top <= y <= bottom else None
    if phase in ("live", "count"):
        if 569 <= x <= 762 and 399 <= y <= 445:
            return "ok"
        if phase == "live" and 38 <= x <= 232 and 401 <= y <= 445:
            return "trigger"
    elif 0 <= x < 800 and 415 <= y < 480:
        return "trigger" if x < 400 else "ok"


def run(pi, demo):
    pygame.display.init()
    logical = (800, 480) if pi else paper.DESKTOP_SIZE
    flags = (pygame.FULLSCREEN | pygame.SCALED) if pi else 0
    screen = pygame.display.set_mode(logical, flags)
    pygame.display.set_caption("관상우체국   /   GWANSANG POST")
    pygame.mouse.set_visible(not pi)
    clock = pygame.time.Clock()
    state = Post(pi, demo)
    panel = hardware.Panel() if pi else None
    keys = {pygame.K_SPACE: "trigger", pygame.K_RETURN: "ok", pygame.K_KP_ENTER: "ok"}
    if not pi:
        keys[pygame.K_d] = "switch"
        keys[pygame.K_p] = "preview"
    last_mini = 0
    running = True
    try:
        while running:
            now = time.monotonic()
            state.tick(now)
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (
                    event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
                ):
                    if state.phase != "printing":
                        running = False
                elif event.type == pygame.KEYDOWN and event.key in keys:
                    state.press(keys[event.key], now)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    key = click(event.pos, pi, state.phase)
                    if key:
                        state.press(key, now)
            if panel:
                while not panel.events.empty():
                    state.press(panel.events.get(), now)
            main = paper.main_display(state, now)
            green, pixels = hardware.lights(state, now)
            if now - last_mini >= 0.1 or not pi:
                mini = paper.small_display(state, now)
                last_mini = now
                if panel:
                    panel.display(mini, green, pixels)
            image = main if pi else paper.desktop(main, mini, green, pixels, demo=state.demo)
            screen.blit(pygame.image.fromstring(image.tobytes(), logical, "RGB"), (0, 0))
            pygame.display.flip()
            clock.tick(20)
    finally:
        state.reset(time.monotonic())
        if panel:
            panel.close()
        pygame.display.quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pi", action="store_true")
    parser.add_argument("--demo", action="store_true")
    options = parser.parse_args()
    run(options.pi, options.demo)
