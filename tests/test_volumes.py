"""What the 1905 volume added: numbers under 100 that are real, corner maps, paint without an outline."""
import numpy as np
import yaml
from PIL import Image
from shapely.geometry import box

from sanborn import cli, numbers, town

CFG = yaml.safe_load(open("config/town-1905.yaml"))
INDEX = numbers.Index(yaml.safe_load(open(CFG["index"])))


def test_small_numbers_are_real_only_where_the_index_prints_them():
    assert not INDEX.arbitrary("44", [12])      # Atkins Ave. 1-60
    assert INDEX.arbitrary("21", [12])


def test_corner_map_shares_the_index_and_splits_the_scan():
    assert INDEX.streets("20b", 905) == INDEX.streets("20", 905) != []
    t = type("T", (), {"insets": {"9": [[0, 0], [9, 0], [9, 4], [0, 4]]}})()
    im = Image.new("RGB", (10, 10))
    main, corner = (np.array(town.split_inset(t, n, im.copy()))[..., 0] for n in ("9", "9b"))
    assert main[2, 2] == 253 and main[8, 8] == 0
    assert corner[2, 2] == 0 and corner[8, 8] == 253


def test_the_prompt_changes_match_the_prompt():
    r = yaml.safe_load(open("config/reader.yaml"))
    assert all(old in r["prompt"] + r["address_prompt"] for old, _ in CFG["prompts"])


def test_paint_without_ink_is_dropped():
    rgb = np.full((200, 200, 3), 240, np.uint8)
    shape = box(50, 50, 150, 100)
    assert not cli.is_drawn(rgb, shape, "frame", CFG["codes"]["drop"])
    rgb[48:53, 50:150] = rgb[98:103, 50:150] = 0
    assert cli.is_drawn(rgb, shape, "frame", CFG["codes"]["drop"])
