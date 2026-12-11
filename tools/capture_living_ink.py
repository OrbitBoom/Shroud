"""Capture the playable menus and benchmark rendering with an isolated demo save."""

import argparse
import json
import os
from pathlib import Path
import sys
import statistics
from tempfile import TemporaryDirectory
from time import perf_counter


def capture(directory):
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import pygame
    from shroud.game import Game
    from shroud.save_slots import PlayerSlots

    directory.mkdir(parents=True, exist_ok=True)
    pygame.display.init()
    pygame.font.init()
    with TemporaryDirectory() as folder:
        slots = PlayerSlots(Path(folder) / "sample.db")
        game = Game(title=True, slots=slots, desktop=True, seed=31, biome="grounds")
        try:
            game.desktop.window = pygame.display.set_mode((1280, 800))
            game.desktop.layout()
            frames = game.frames(fps=0)

            def snap(name):
                next(frames)
                pygame.image.save(game.desktop.window, str(directory / (name + ".png")))

            def select(name):
                game.menu.focus = game.menu.options().index(name)
                game.menu_input(
                    [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)]
                )

            snap("desktop-opening")
            key = slots.create("Wanderer")
            game.select_profile(key)
            snap("desktop-home")
            select("Lantern trail")
            snap("desktop-atlas")
            select("Back")
            select("Relic caches")
            snap("desktop-caches")
            select("Back")
            select("Wardrobe")
            snap("desktop-wardrobe")
            select("Back")
            select("Start journey")
            snap("desktop-combat")
            times = []
            for _ in range(190):
                start = perf_counter()
                next(frames)
                times.append((perf_counter() - start) * 1000)
            times = sorted(times[10:])
            return {
                "frames": len(times),
                "desktop_resolution": [1280, 800],
                "median_ms": round(statistics.median(times), 2),
                "p95_ms": round(times[int(len(times) * 0.95)], 2),
                "p99_ms": round(times[int(len(times) * 0.99)], 2),
            }
        finally:
            slots.close()
            pygame.quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(capture(args.directory)))
