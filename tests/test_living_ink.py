import hashlib
from pathlib import Path
import json
import pygame

from shroud import ink
from shroud.atlas import Atlas, stage_status
from test_journeys import desktop, create_player, select


def test_art_is_local_and_atlas_pins_use_one_world():
    manifest=json.loads((ink.ROOT/"manifest.json").read_text())
    for row in manifest["assets"].values():
        for name,digest in row["files"].items():
            assert hashlib.sha256((ink.ROOT/name).read_bytes()).hexdigest()==digest
    atlas=Atlas()
    atlas.locate(1,True)
    assert atlas.offset==0
    def point(t,x):
        return pygame.event.Event(t,pos=(x,300),button=1)
    atlas.gesture(point(pygame.MOUSEBUTTONDOWN,600))
    atlas.gesture(point(pygame.MOUSEMOTION,-900))
    assert atlas.offset==atlas.limit
    assert atlas.gesture(point(pygame.MOUSEBUTTONUP,70)) is None
    atlas.locate(6,True)
    assert 0<atlas.pos(ink.REGIONS[-1])[0]<1280


def test_legacy_medal_and_stage_practice_leave_checkpoint_untouched(desktop):
    game=desktop()
    create_player(game,"Atlas")
    select(game,"Start journey")
    original=game.slots.read(game.player_id)
    game.slots.db.execute("INSERT INTO chapter_medals VALUES(?,?,?)",(game.player_id,1,2))
    game.slots.db.commit()
    game=desktop()
    select(game,"Play as Atlas")
    select(game,"Lantern trail")
    assert stage_status(game.menu,1,2)=="Cleared"
    select(game,"Stage 2")
    select(game,"Practice stage")
    assert game.world.reading.layout=="temple_01" and game.stage_visit
    assert not game.slot_active and game.world.study_id is None
    game.save_progress()
    assert game.slots.read(game.player_id)==original
