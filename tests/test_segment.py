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
])
def test_rules(kw, expected):
    assert sorted(b["material"] for b in segment(sheet(**kw), CFG)) == expected


def test_blank_paper_has_no_buildings():
    assert segment(np.full((300, 300, 3), (255, 239, 222), np.uint8), CFG) == []
