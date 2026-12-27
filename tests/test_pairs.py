"""Pairs: the frozen queue, the answer log, the measures and the end-of-sitting readout."""

import json

import numpy as np
import pytest
from PIL import Image

from ytk.ui import pairs as p
from ytk.ui import words as w

N = 400
SIZES = (20, 8, 2)


def key(i):
    return f"{i:012x}"


def archive(seed=0):
    """Forty subjects of ten posts: close in picture and words, style unrelated to subject."""
    rng = np.random.default_rng(seed)
    centers = rng.normal(size=(N // 10, 16)) * 4
    subject = np.repeat(np.arange(N // 10), 10)
    near = centers[subject] + rng.normal(size=(N, 16)) * 0.3
    spaces = {"siglip2": near, "text": near + rng.normal(size=(N, 16)) * 0.1}
    spaces["csd"] = rng.normal(size=(N, 16))
    full = rng.normal(size=(N, 32))
    full /= np.linalg.norm(full, axis=1, keepdims=True)
    return [key(i) for i in range(N)], spaces, full, [f"maker{i}" for i in range(N)], subject


def test_the_queue_matches_subject_and_keeps_the_test_split_apart():
    keys, spaces, full, by, subject = archive()
    at = {k: i for i, k in enumerate(keys)}
    trials = p.draw(keys, spaces, full, by, ["video"] * N, 0, SIZES)
    firsts = [t for t in trials if t["repeat_of"] is None]
    assert len(firsts) == 28 and len(trials) == 30
    assert all(subject[at[t["left"]]] == subject[at[t["right"]]] for t in trials)
    shown = [k for t in firsts for k in (t["left"], t["right"])]
    assert len(shown) == len(set(shown))
    split = {s: [t for t in firsts if t["split"] == s] for s in ("train", "test")}
    assert [len(split[s]) for s in split] == [20, 8]
    for field in ("subject",):
        assert not {t[field] for t in split["train"]} & {t[field] for t in split["test"]}
    assert not {m for t in split["train"] for m in t["by"]} & {
        m for t in split["test"] for m in t["by"]
    }
    for s in split.values():
        assert sorted(t["arm"] for t in s).count("apart") == len(s) // 2
    assert all(min(t["scores"]["csd_rank"]) >= 40 for t in firsts if t["arm"] == "apart")
    ids = {t["id"]: t for t in trials}
    for t in trials:
        if t["repeat_of"]:
            first = ids[t["repeat_of"]]
            assert (t["left"], t["right"]) == (first["right"], first["left"])
            assert trials.index(t) > trials.index(first)
    assert sum(t["ask"] for t in trials) == 5
    assert all(t["split"] == "train" and not t["repeat_of"] for t in trials if t["ask"])
    assert p.draw(keys, spaces, full, by, ["video"] * N, 0, SIZES) == trials


def test_a_pair_never_mixes_formats_creators_or_one_upload():
    keys, spaces, full, by, _ = archive()
    kind = ["video" if i % 2 else "slides" for i in range(N)]
    by = [f"maker{i // 2}" for i in range(N)]
    full[1::4] = full[3::4]
    at = {k: i for i, k in enumerate(keys)}
    for t in p.draw(keys, spaces, full, by, kind, 1, SIZES):
        i, j = at[t["left"]], at[t["right"]]
        assert kind[i] == kind[j] and by[i] != by[j] and full[i] @ full[j] < p.SAME


@pytest.fixture
def root(tmp_path, monkeypatch):
    """A drawn queue on disk, with pictures: left posts gray and flat, right posts colorful."""
    keys, spaces, full, by, _ = archive()
    trials = p.draw(keys, spaces, full, by, ["video"] * N, 0, SIZES)
    (tmp_path / "pairs").mkdir()
    (tmp_path / "pairs" / "queue.json").write_text(json.dumps({"id": "q1", "trials": trials}))
    rng = np.random.default_rng(1)
    for t in trials:
        for side, gray in (
            (t["left"], t["repeat_of"] is None),
            (t["right"], t["repeat_of"] is not None),
        ):
            d = tmp_path / side / "frames"
            if d.exists():
                continue
            d.mkdir(parents=True)
            px = (
                np.full((64, 48, 3), 128, np.uint8)
                if gray
                else np.clip(rng.normal(128, 70, (8, 6, 3)), 0, 255)
                .astype(np.uint8)
                .repeat(8, 0)
                .repeat(8, 1)
            )
            Image.fromarray(px).save(d / "f-0.png".replace("png", "jpg"), quality=95)
    monkeypatch.setattr(w, "views", lambda *a, **k: None)
    return tmp_path


def test_answers_append_undo_takes_the_last_back_and_the_state_tells_nothing(root):
    s = p.state(root)
    assert s["done"] == 0 and set(s["next"]) == {"id", "left", "right", "ask"}
    first = s["next"]["id"]
    s = p.answer(
        {"trial": first, "queue": "q1", "choice": "left", "ms": 900, "reason": " calmer "}, root
    )
    assert s["done"] == 1 and s["next"]["id"] != first
    assert p.standing(root)[first]["reason"] == "calmer"
    assert p.answer({"choice": "undone"}, root)["next"]["id"] == first
    s = p.answer({"trial": first, "queue": "q1", "choice": "cant"}, root)
    assert s["done"] == 1 and s["first_cant"] == 1
    assert len((root / "pairs" / "answers.jsonl").read_text().splitlines()) == 3
    for bad in ({"choice": "maybe"}, {"choice": "left"}, {"choice": "left", "queue": "old"}):
        with pytest.raises(ValueError):
            p.answer(
                {"trial": first, "queue": "q1", **bad}
                if "queue" not in bad
                else {"trial": s["next"]["id"], **bad},
                root,
            )
    # a new drawing of the queue starts clean: old answers are about other pairs
    (root / "pairs" / "queue.json").write_text(
        json.dumps({"id": "q2", "trials": p.queue(root)["trials"]})
    )
    assert p.state(root)["done"] == 0


def test_the_measures_tell_a_gray_flat_picture_from_a_colorful_busy_one(root):
    t = p.queue(root)["trials"][0]
    gray, busy = p.describe(root / t["left"]), p.describe(root / t["right"])
    assert gray["neutral"] > 0.95 and gray["quiet"] > 0.95 and gray["colors"] < 1.2
    assert busy["neutral"] < 0.5 and busy["colors"] > 3 and busy["vivid"] > gray["vivid"]
    assert abs(sum(s["share"] for s in busy["swatches"]) - 1) < 0.02


def test_bars_at_the_edges_are_cut_before_measuring():
    px = np.zeros((80, 60, 3))
    px[20:60] = np.random.default_rng(0).random((40, 60, 3))
    assert p._trim(px).shape == (40, 60, 3)


def test_the_readout_counts_what_the_kept_one_had_more_of(root):
    trials = p.queue(root)["trials"]
    for t in trials:
        gray_side = "left" if t["repeat_of"] is None else "right"
        p.answer({"trial": t["id"], "queue": "q1", "choice": gray_side}, root)
    r = p.readout(root)
    assert r["complete"] and r["answered"] == 30 and r["repeats"] == {"same": 2, "of": 2}
    by = {m["measure"]: m for m in r["measures"]}
    assert by["neutral"]["all"] == {**by["neutral"]["all"], "more": 28, "of": 28}
    assert by["neutral"]["all"]["p"] < 0.001 and by["colors"]["all"]["more"] == 0
    assert by["neutral"]["apart"]["of"] == 14 and by["neutral"]["control"]["of"] == 14
    assert r["model"] == {"ready": False}


def test_a_fair_coin_is_never_surprised_by_an_even_split():
    assert p._binom(5, 10) == 1.0 and p._binom(0, 0) == 1.0
    assert p._binom(10, 10) == pytest.approx(2 / 1024)


def test_a_word_pair_is_two_unsure_posts_and_only_verdicts_change_answers(tmp_path, monkeypatch):
    keys, spaces, _, _, _ = archive()
    rng = np.random.default_rng(2)
    p_of = dict(zip(keys, rng.random(N).round(3).tolist(), strict=True))
    judged: list[tuple[str, str]] = []
    state = {"yes": [keys[0]], "no": [keys[1]]}
    monkeypatch.setattr(
        w,
        "scores",
        lambda s, root: {"name": "Artsy", "p": p_of, "yes": state["yes"], "no": state["no"]},
    )
    monkeypatch.setattr(
        w, "views", lambda *a, **k: w.Views(keys, spaces, spaces["siglip2"], np.zeros((N, 1)))
    )
    monkeypatch.setattr(
        w, "creators", lambda root: {k: f"maker{i % 50}" for i, k in enumerate(keys)}
    )
    monkeypatch.setattr(w, "load_word", lambda s, root: {"name": "Artsy"})
    monkeypatch.setattr(w, "judge", lambda s, k, verdict, root: judged.append((k, verdict)))
    monkeypatch.setattr(w, "_dir", lambda root: root)
    monkeypatch.setattr(p, "_kind", lambda post: "video")
    a = p.word_pair("artsy", tmp_path, seed=3)
    pair = (a["left"], a["right"])
    unsure = sorted(keys[2:], key=lambda k: abs(p_of[k] - 0.5))[: p.UNSURE]
    assert set(pair) <= set(unsure) and pair[0] != pair[1] and a["answered"] == 0
    nxt = p.word_answer("artsy", {"left": pair[0], "right": pair[1], "choice": "left"}, tmp_path)
    assert judged == [] and nxt["answered"] == 1 and not set(pair) & {nxt["left"], nxt["right"]}
    p.word_answer(
        "artsy", {"left": nxt["left"], "right": nxt["right"], "choice": "neither"}, tmp_path
    )
    assert judged == [(nxt["left"], "no"), (nxt["right"], "no")]
    assert (
        p.word_answer("artsy", {"left": keys[5], "right": keys[6], "choice": "cant"}, tmp_path)[
            "answered"
        ]
        == 2
    )
    for bad in ({"choice": "same"}, {"right": keys[5]}):
        with pytest.raises(ValueError):
            p.word_answer(
                "artsy", {"left": keys[5], "right": keys[6], "choice": "both", **bad}, tmp_path
            )
