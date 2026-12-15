"""Phone preview input validation and isolation from desktop profile menus."""
import json

import pytest

from shroud.interface import Menu
from tools.phone_play import touches


def test_accept_thumb_sequence_in_order():
    data = [["down", 1, .1, .8], ["move", 1, .2, .8], ["down", 2, .75, .7],
            ["up", 2, .75, .7], ["pause", 0, 0, 0]]
    assert touches(json.dumps(data)) == data


@pytest.mark.parametrize("bad", [[["down", 0, -1, 1]], [["move", 1, float("nan"), 0]],
                                 [["key", 1, 0, 1]], [["up", 1, 0, 0]] * 65])
def test_reject_bad_screen_packets(bad):
    with pytest.raises(ValueError):
        touches(json.dumps(bad))


def test_one_screen_cannot_browse_desktop_profiles():
    menu = Menu()
    menu.streaming = True
    menu.player_name = "Ninja"
    for page in ("title","pause","profile","settings","controls","finished"):
        menu.page = page
        assert not {"Switch profile","Save and switch profile","Export playtest data",
                    "Privacy and saves","Toggle fullscreen","Quit"}.intersection(menu.options())
