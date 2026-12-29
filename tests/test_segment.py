"""The rules stage 1 rests on, checked on small drawn examples."""
import cv2
import numpy as np
import pytest
import yaml

from sanborn.segment import segment

CFG = yaml.safe_load(open("config/codes.yaml"))
YELLOW, PINK, INK = (247, 231, 132), (247, 198, 198), (70, 50, 45)


def sheet(split=None, x=False, right=YELLOW):
    im = np.full((400, 600, 3), (255, 239, 222), np.uint8)
    cv2.rectangle(im, (100, 100), (300, 300), YELLOW, -1)
    cv2.rectangle(im, (300, 100), (500, 300), right, -1)
    cv2.rectangle(im, (100, 100), (500, 300), INK, 5)
    if split == "solid":
        cv2.line(im, (300, 100), (300, 300), INK, 5)
    if split == "dashed":
        for y in range(100, 300, 50):
            cv2.line(im, (300, y), (300, y + 30), INK, 5)
    if x:
        cv2.line(im, (100, 100), (500, 300), INK, 5)
        cv2.line(im, (100, 300), (500, 100), INK, 5)
    return im


@pytest.mark.parametrize("kw,expected", [
    ({}, ["frame"]),
    ({"split": "dashed"}, ["frame"]),
    ({"split": "solid"}, ["frame", "frame"]),
    ({"x": True}, ["frame"]),
    ({"split": "solid", "right": PINK}, ["brick", "frame"]),
    ({"split": "solid", "x": True}, ["frame"]),      # one X over two rooms is one stable
])
def test_rules(kw, expected):
    assert sorted(b["material"] for b in segment(sheet(**kw), CFG)) == expected


def test_blank_paper_has_no_buildings():
    assert segment(np.full((300, 300, 3), (255, 239, 222), np.uint8), CFG) == []


def test_lettering_from_wall_to_wall_does_not_divide():
    im = np.full((400, 400, 3), (255, 239, 222), np.uint8)
    cv2.rectangle(im, (140, 60), (262, 340), YELLOW, -1)
    cv2.rectangle(im, (140, 60), (262, 340), INK, 5)
    # a low, joined-up scrawl right across, as in "Meat"
    xs = np.arange(140, 264, 4)
    ys = (200 + 9 * np.sin(xs / 5)).astype(int)
    cv2.polylines(im, [np.c_[xs, ys].astype(np.int32)], False, INK, 5)
    assert len(segment(im, CFG)) == 1
    cv2.line(im, (140, 270), (262, 270), INK, 5)     # a real wall still does
    assert len(segment(im, CFG)) == 2


def test_flat_x_with_two_faint_sides_is_found():
    from sanborn.segment import crosses
    ink = np.zeros((260, 700), np.uint8)
    a, b, c, d = (60, 60), (620, 60), (620, 180), (60, 180)
    for p, q in ((a, c), (b, d), (a, b), (d, a)):
        cv2.line(ink, p, q, 1, 4)
    for x in range(60, 620, 50):                         # dashed long side
        cv2.line(ink, (x, 180), (min(x + 26, 620), 180), 1, 4)
    cv2.line(ink, b, (620, 145), 1, 4)                   # lettering hides part of this one
    assert crosses(ink > 0, 60)
