"""Tests for quick_herbalist.tools.sprite_inspect."""

import argparse
import json

import pytest
from PIL import Image, ImageDraw

from quick_herbalist.tools.sprite_inspect import (
    analyze,
    analyze_frames,
    build_frames,
    format_text,
    main,
    parse_dim,
    parse_region,
)


def make_image(path, size, rects):
    """Write an RGBA PNG with the given alpha-rects {x,y,w,h,alpha}."""
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    for rect in rects:
        draw.rectangle(
            (rect["x"], rect["y"], rect["x"] + rect["w"] - 1, rect["y"] + rect["h"] - 1),
            fill=(255, 0, 0, rect["alpha"]),
        )
    image.save(path)
    return path


def test_tight_box_and_counts(tmp_path):
    image = make_image(
        tmp_path / "sprite.png",
        (64, 64),
        [{"x": 8, "y": 10, "w": 32, "h": 24, "alpha": 255}],
    )
    result = analyze(str(image))
    frame = result["frames"][0]
    assert frame["tight_box"] == [8, 10, 32, 24]
    assert frame["visible_pixels"] == 32 * 24
    assert frame["row_counts"][10:34] == [32] * 24
    assert frame["row_counts"][0:10] == [0] * 10
    assert frame["col_counts"][8:40] == [24] * 32


def test_fully_transparent_frame(tmp_path):
    image = make_image(tmp_path / "empty.png", (16, 16), [])
    result = analyze(str(image))
    frame = result["frames"][0]
    assert frame["tight_box"] is None
    assert frame["visible_pixels"] == 0


def test_alpha_threshold(tmp_path):
    image = make_image(
        tmp_path / "faint.png",
        (32, 32),
        [
            {"x": 2, "y": 2, "w": 10, "h": 10, "alpha": 100},
            {"x": 20, "y": 20, "w": 10, "h": 10, "alpha": 200},
        ],
    )
    all_visible = analyze(str(image), threshold=0)["frames"][0]
    assert all_visible["visible_pixels"] == 200
    assert all_visible["tight_box"] == [2, 2, 28, 28]
    strong_only = analyze(str(image), threshold=150)["frames"][0]
    assert strong_only["visible_pixels"] == 100
    assert strong_only["tight_box"] == [20, 20, 10, 10]


def test_region_offsets_are_region_relative(tmp_path):
    image = make_image(
        tmp_path / "positioned.png",
        (128, 128),
        [{"x": 70, "y": 60, "w": 20, "h": 20, "alpha": 255}],
    )
    result = analyze(str(image), region=(64, 0, 64, 128))
    frame = result["frames"][0]
    assert frame["region"] == [64, 0, 64, 128]
    assert frame["tight_box"] == [6, 60, 20, 20]
    assert frame["col_counts"][0:6] == [0] * 6
    assert frame["col_counts"][6:26] == [20] * 20


def test_frame_grid_splits_row_major(tmp_path):
    image = make_image(
        tmp_path / "sheet.png",
        (64, 64),
        [{"x": 34, "y": 4, "w": 10, "h": 10, "alpha": 255}],
    )
    result = analyze(str(image), frame_size=(32, 32))
    assert [f["region"] for f in result["frames"]] == [
        [0, 0, 32, 32],
        [32, 0, 32, 32],
        [0, 32, 32, 32],
        [32, 32, 32, 32],
    ]
    second = result["frames"][1]
    assert second["tight_box"] == [2, 4, 10, 10]
    assert result["frames"][0]["tight_box"] is None


def test_json_output(tmp_path, capsys):
    image = make_image(
        tmp_path / "sprite.png",
        (16, 16),
        [{"x": 5, "y": 5, "w": 6, "h": 6, "alpha": 255}],
    )
    assert main([str(image), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["image"] == str(image)
    assert result["image_size"] == [16, 16]
    assert result["frames"][0]["tight_box"] == [5, 5, 6, 6]
    assert result["frames"][0]["row_counts"] == [0, 0, 0, 0, 0, 6, 6, 6, 6, 6, 6, 0, 0, 0, 0, 0]


def test_text_output_nonzero_only(tmp_path, capsys):
    image = make_image(
        tmp_path / "sprite.png",
        (16, 16),
        [{"x": 5, "y": 5, "w": 6, "h": 6, "alpha": 255}],
    )
    assert main([str(image), "--nonzero-only"]) == 0
    out = capsys.readouterr().out
    assert "frame 0: region [0,0 16x16] visible 36 px tight_box [5, 5, 6, 6]" in out
    assert "rows: 5:6 6:6 7:6 8:6 9:6 10:6" in out
    assert "cols: 5:6 6:6 7:6 8:6 9:6 10:6" in out
    assert "0:0" not in out


def test_main_errors(tmp_path, capsys):
    assert main([str(tmp_path / "missing.png")]) == 1
    assert "error:" in capsys.readouterr().err

    image = make_image(tmp_path / "sprite.png", (16, 16), [])
    assert main([str(image), "--region", "10,10,10,10"]) == 1
    assert main([str(image), "--frame-size", "8x7"]) == 1


def test_parse_errors():
    with pytest.raises(argparse.ArgumentTypeError):
        parse_dim("abc")
    with pytest.raises(argparse.ArgumentTypeError):
        parse_dim("2")
    with pytest.raises(argparse.ArgumentTypeError):
        parse_region("1,2")
    with pytest.raises(argparse.ArgumentTypeError):
        parse_region("1,2,0,3")


def test_build_frames_whole_image():
    frames = build_frames((10, 20), None, None)
    assert frames == [{"index": 0, "x": 0, "y": 0, "w": 10, "h": 20}]


def test_analyze_frames_counts_match(tmp_path):
    image = make_image(
        tmp_path / "sprite.png",
        (8, 8),
        [{"x": 1, "y": 2, "w": 3, "h": 4, "alpha": 255}],
    )
    alpha = Image.open(image).convert("RGBA").getchannel("A").tobytes()
    frames = build_frames((8, 8), None, None)
    frame = analyze_frames(alpha, (8, 8), 0, frames)[0]
    assert sum(frame["row_counts"]) == 12
    assert sum(frame["col_counts"]) == 12
    assert frame["row_counts"] == [0, 0, 3, 3, 3, 3, 0, 0]
    assert frame["col_counts"] == [0, 4, 4, 4, 0, 0, 0, 0]
    assert format_text(
        {"image_size": [8, 8], "image": "x.png", "alpha_threshold": 0, "frames": [frame]}
    )[0] == ("x.png: 8x8, alpha threshold 0")
