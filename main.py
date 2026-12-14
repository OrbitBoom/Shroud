import argparse
import os
import sqlite3
import sys


def main() -> None:
    parser = argparse.ArgumentParser(description="SHROUD — Handcrafted Journeys")
    from shroud.campaign import LEVEL_IDS, BIOME_IDS, load_level
    from shroud.settings import RUN_LENGTH
    parser.add_argument("--level", choices=LEVEL_IDS, default=None, help="Start directly on this layout")
    parser.add_argument("--list-levels", action="store_true", help="List available layouts and exit")
    parser.add_argument("--levels", type=int, default=RUN_LENGTH, help="Layouts per run (1–18; default: %(default)s)")
    parser.add_argument("--biome", choices=BIOME_IDS, help="Pin the biome for testing, overriding adaptive terrain")
    parser.add_argument("--seed", type=int, help="Reproduce layout and biome choices")
    parser.add_argument("--headless", action="store_true", help="Use SDL's dummy display for smoke checks")
    parser.add_argument("--frames", type=int, help="Exit after this many rendered frames")
    parser.add_argument("--screenshot", help="Save the final rendered frame as a PNG")
    parser.add_argument("--profile", action="store_true", help="Record a local gameplay profile on this device")
    parser.add_argument("--profile-db", metavar="PATH", help="Use this profile database (requires --profile)")
    parser.add_argument("--developer", action="store_true", help="Display hidden journey traits and adaptation reasons")
    args = parser.parse_args()
    if args.profile_db and not args.profile:
        parser.error("--profile-db requires --profile")
    if args.list_levels:
        for index, level_id in enumerate(LEVEL_IDS, 1):
            data = load_level(level_id)
            print(f"{index:02}  {level_id:14}  {data['name']}")
        return
    if not 1 <= args.levels <= len(LEVEL_IDS):
        parser.error("--levels must be between 1 and 18")
    if args.frames is not None and args.frames < 1:
        parser.error("--frames must be positive")
    if args.headless:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
    import pygame
    from shroud.game import Game
    store = slots = game = None
    storage_message = ""
    if args.profile:
        from shroud.profile_store import DEFAULT_PATH, ProfileStore
        try:
            store = ProfileStore(args.profile_db or DEFAULT_PATH)
        except (OSError, ValueError, sqlite3.Error) as error:
            print(f"Local recording unavailable: {error}", file=sys.stderr)
    elif not args.headless and args.level is None:
        from shroud.save_slots import PlayerSlots
        try:
            slots = PlayerSlots()
        except (OSError, sqlite3.Error) as error:
            storage_message = "Local saves unavailable. This session is guest play."
            print(f"{storage_message} {error}", file=sys.stderr)
    try:
        pygame.display.init()
        pygame.font.init()
        game = Game(args.level, run_length=args.levels, seed=args.seed, biome=args.biome,
             title=not args.headless and args.level is None, desktop=not args.headless, profile_store=store, slots=slots, developer=args.developer)
        if storage_message:
            game.menu.message = storage_message
        if game.audio and game.audio.error:
            print(f"Audio unavailable: {game.audio.error}", file=sys.stderr)
        game.run(args.frames, args.screenshot)
    except (FileNotFoundError, ValueError, pygame.error) as error:
        parser.exit(1, f"SHROUD could not start: {error}\nCheck the named asset or level file and display availability.\n")
    finally:
        try:
            if game is not None and slots is not None and sys.exc_info()[0] is None:
                game.save_progress()
            if store is not None:
                if game is not None:
                    game.world.sample_area(force=True)
                store.close("quit" if store.enabled and sys.exc_info()[0] is None else "interrupted")
        except sqlite3.Error as error:
            print(f"Local recording could not finish: {error}", file=sys.stderr)
        finally:
            if slots is not None:
                slots.close()
            pygame.quit()


if __name__ == "__main__":
    main()
