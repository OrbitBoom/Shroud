"""Optional one-player, Mac-rendered Wi-Fi preview. No access to regular saves."""
import io
import ipaddress
import json
import math
import os
from pathlib import Path
import queue
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def touches(raw):
    records = json.loads(raw)
    if not isinstance(records, list) or len(records) > 64:
        raise ValueError
    for record in records:
        kind, finger, x, y = record
        if (kind not in ("down", "move", "up", "pause") or type(finger) is not int
                or not 0 <= finger <= 2147483647 or not all(type(n) in (int,float)
                and math.isfinite(n) and 0 <= n <= 1 for n in (x,y))):
            raise ValueError
    return records


class PhoneRequest(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 4
    disable_nagle_algorithm = True

    def handle(self):
        # Safari can cancel a response immediately when switching apps or rotating.
        try:
            super().handle()
        except ConnectionError:
            pass

    def log_message(self, *args):
        pass

    def reply(self, mime, body):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == self.server.route + "icon.png":
            self.reply("image/png", self.server.icon)
            return
        if self.path != self.server.route:
            self.send_error(404)
            return
        self.reply("text/html; charset=utf-8", self.server.page)

    def do_POST(self):
        if (self.path != self.server.route or self.headers.get("Origin") != self.server.origin
                or self.headers.get("Content-Type") != "application/json"):
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError
            inputs = touches(self.rfile.read(size))
        except (ValueError, TypeError, OverflowError, RecursionError):
            self.send_error(400)
            return
        result = queue.Queue(1)
        try:
            self.server.frames.put_nowait((inputs, result))
            frame, crop = result.get(timeout=4)
        except (queue.Full, queue.Empty):
            self.send_error(503)
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(frame)))
        self.send_header("X-Crop", str(crop))
        self.end_headers()
        self.wfile.write(frame)


def session(server, stop):
    os.environ.update(SDL_VIDEODRIVER="dummy", PYGAME_HIDE_SUPPORT_PROMPT="1")
    import pygame
    from shroud.game import Game
    from shroud.save_slots import PlayerSlots

    pygame.display.init()
    pygame.font.init()
    slots = PlayerSlots(":memory:" if server.server_address[0] == "127.0.0.1" else Path.home()/".shroud"/"phone-play.sqlite3")
    try:
        game = Game(title=True, desktop=True, slots=slots)
        game.select_profile(slots.names()[0][0] if slots.names() else slots.create("Ninja"))
        if game.delivery:
            raise RuntimeError("Phone play requires the ordinary offline build")
        game.menu.streaming = True
        game.menu.reduced_motion = slots.preference(0, "motion", True)
        game.desktop.window = pygame.display.set_mode((864, 540))
        game.desktop.layout()
        if pygame.mixer.get_init():
            pygame.mixer.pause()
        game.touch.visible = True
        game.touch.mobile_layout = (128,736,.55)
        game.touch.configure(game.menu.prefs)
        game.world.mobile_layout = game.touch.mobile_layout
        frames = game.frames(fps=60)
        kinds = dict(down=pygame.FINGERDOWN, up=pygame.FINGERUP, move=pygame.FINGERMOTION)
        last = None
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print("READY", flush=True)
        while not stop.is_set():
            try:
                inputs, result = server.frames.get(timeout=.15)
            except queue.Empty:
                if last and time.monotonic()-last > .65:
                    pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSLOST))
                    next(frames)
                    if pygame.mixer.get_init():
                        pygame.mixer.pause()
                    last = None
                continue
            if last is None:
                game.clock.tick()
                if pygame.mixer.get_init():
                    pygame.mixer.unpause()
            last = time.monotonic()
            for kind, finger, x, y in inputs:
                if kind == "pause":
                    pygame.event.post(pygame.event.Event(pygame.WINDOWFOCUSLOST))
                else:
                    pygame.event.post(pygame.event.Event(kinds[kind], finger_id=finger, x=x, y=y))
            next(frames)
            crop = int(not (game.menu_open or game.choice or game.map_open or game.selecting))
            surface = game.desktop.window
            if crop:
                w,h = surface.get_size()
                surface = surface.subsurface((0, round(h*.16), w, round(h*.76)))
            stream = io.BytesIO()
            pygame.image.save(surface,stream,"frame.jpg")
            result.put((stream.getvalue(), crop))
    finally:
        if "game" in locals():
            game.save_progress()
        slots.close()
        pygame.quit()


def main():
    host, code = sys.argv[1:]
    address = ipaddress.IPv4Address(host)
    if not address.is_private or not re.fullmatch("[0-9a-fA-F-]{36}", code):
        raise ValueError("Local preview address required")
    stop = threading.Event()
    def watch():
        try:
            sys.stdin.buffer.read(1)
        finally:
            stop.set()
    threading.Thread(target=watch, daemon=True).start()
    with ThreadingHTTPServer((host,8168), PhoneRequest) as server:
        server.frames = queue.Queue(1)
        server.origin = f"http://{host}:8168"
        server.route = f"/{code}/"
        server.page = Path(__file__).with_name("phone_play.html").read_bytes()
        icon = Path(__file__).with_name("icon-192.png")
        if not icon.exists():
            icon = Path(__file__).resolve().parents[1]/"mobile/web/icon-192.png"
        server.icon = icon.read_bytes()
        session(server, stop)


if __name__ == "__main__":
    main()
