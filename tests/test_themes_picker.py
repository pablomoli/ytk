"""The /themes picker's file side: media whitelist and the owner's bucket file."""

import json

import pytest
import yaml

from ytk.ui import themes

KEY = "0123456789ab"


def _post(root, key=KEY):
    d = root / key
    (d / "frames").mkdir(parents=True)
    (d / "video.mp4").write_bytes(b"v")
    (d / "frames" / "f-0.jpg").write_bytes(b"j")
    (d / "slide-1.webp").write_bytes(b"w")
    (d / "read.json").write_text("{}")
    return d


def test_media_serves_video_frames_and_slides(tmp_path):
    d = _post(tmp_path)
    assert themes.media_path(KEY, "video.mp4", tmp_path) == d / "video.mp4"
    assert themes.media_path(KEY, "f-0.jpg", tmp_path) == d / "frames" / "f-0.jpg"
    assert themes.media_path(KEY, "slide-1.webp", tmp_path) == d / "slide-1.webp"


@pytest.mark.parametrize(
    ("key", "name"),
    [
        (KEY, "read.json"),
        (KEY, "../read.json"),
        ("..", "video.mp4"),
        ("0123456789AB", "video.mp4"),
        (KEY, "f-9.jpg"),
    ],
)
def test_media_refuses_anything_else(tmp_path, key, name):
    _post(tmp_path)
    assert themes.media_path(key, name, tmp_path) is None


def test_buckets_round_trip_and_keep_keys(tmp_path):
    n = themes.save_buckets(
        [{"name": " Recipes ", "pieces": ["5.1", "5.3"], "keys": [KEY, "not-a-key"]}], tmp_path
    )
    assert n == 1
    assert themes.load_buckets(tmp_path) == [
        {"name": "Recipes", "pieces": ["5.1", "5.3"], "keys": [KEY]}
    ]
    assert yaml.safe_load((tmp_path / "buckets.yaml").read_text())["version"] == 1


@pytest.mark.parametrize(
    "bad",
    [None, [{"name": ""}], [{"name": "a"}, {"name": "a"}], ["x"]],
)
def test_bad_buckets_are_refused_and_nothing_is_written(tmp_path, bad):
    with pytest.raises(ValueError):
        themes.save_buckets(bad, tmp_path)
    assert not (tmp_path / "buckets.yaml").exists()


def test_load_joins_pieces_and_buckets(tmp_path):
    (tmp_path / "pieces.json").write_text(json.dumps({"shelves": [], "posts": {}}))
    themes.save_buckets([{"name": "a", "pieces": [], "keys": []}], tmp_path)
    assert themes.load(tmp_path)["buckets"][0]["name"] == "a"


def test_load_without_pieces_says_how_to_make_them(tmp_path):
    with pytest.raises(FileNotFoundError, match="--pieces"):
        themes.load(tmp_path)


def test_artsy_round_trip_dedupes_and_artsy_wins(tmp_path):
    other = "ba9876543210"
    assert themes.load_artsy(tmp_path) == {"artsy": [], "seen": []}
    n = themes.save_artsy({"artsy": [KEY, KEY, "bad"], "seen": [KEY, other]}, tmp_path)
    assert n == {"artsy": 1, "seen": 1}
    assert themes.load_artsy(tmp_path) == {"artsy": [KEY], "seen": [other]}


@pytest.mark.parametrize("bad", [None, [], {"artsy": []}, {"artsy": "x", "seen": []}])
def test_bad_artsy_is_refused_and_nothing_is_written(tmp_path, bad):
    with pytest.raises(ValueError):
        themes.save_artsy(bad, tmp_path)
    assert not (tmp_path / "artsy.yaml").exists()
