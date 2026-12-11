"""Questions on /pairs: groups, whether posts belong, what you notice, the odd one out."""

import json

import numpy as np
import pytest

from ytk.ui import questions as q
from ytk.ui import words as w

N = 480


def key(i):
    return f"{i:012x}"


@pytest.fixture
def root(tmp_path, monkeypatch):
    """Forty looks of twelve posts each; every model sees the same looks, plus noise."""
    rng = np.random.default_rng(0)
    centers = rng.normal(size=(N // 12, 16)) * 4
    look = centers[np.repeat(np.arange(N // 12), 12)]
    spaces = {s: look + rng.normal(size=(N, 16)) * 0.3 for s in w.ALL_SPACES}
    keys = [key(i) for i in range(N)]
    v = w.Views(keys, spaces, w._unit(spaces["siglip2"]), np.zeros((N, 1)))
    w.reset()
    q._clusters = None
    monkeypatch.setattr(w, "views", lambda *a, **k: v)
    monkeypatch.setattr(w, "creators", lambda root: {k: f"maker{i}" for i, k in enumerate(keys)})
    return tmp_path


def look_of(k):
    return int(k, 16) // 12


def test_a_group_is_one_look_by_different_makers_and_stays_on_reload(root):
    s = q.current(root)
    assert s["kind"] == "group" and len(s["posts"]) == q.SHOW
    assert len({look_of(k) for k in s["posts"]}) == 1
    assert q.current(root) == s


def test_naming_a_group_makes_a_word_and_the_next_screens_ask_what_belongs(root):
    s = q.current(root)
    # a post from another look slipped in, and is struck
    stray = next(k for k in map(key, range(N)) if look_of(k) != look_of(s["posts"][0]))
    s["posts"][0] = stray
    (root / "questions" / "current.json").write_text(json.dumps(s))
    nxt = q.answer({"id": s["id"], "struck": [stray], "name": "Glass rooms"}, root)
    word = w.load_word("glass-rooms", root)
    assert sorted(word["yes"]) == sorted(s["posts"][1:]) and word["no"] == [stray]
    assert nxt["kind"] == "belong" and nxt["word"] == "glass-rooms"
    assert set(nxt["guess"]) == set(nxt["posts"]) and not set(nxt["posts"]) & set(s["posts"])
    # before it has learned, the nearest lead: every post of that look not yet shown is asked
    rest = {k for k in map(key, range(N)) if look_of(k) == look_of(s["posts"][1])} - set(s["posts"])
    assert rest <= set(nxt["posts"])
    kinds = []
    for _ in range(q.BELONG):
        s = nxt
        if s["kind"] == "belong":
            far = [k for k in s["posts"] if look_of(k) != look_of(word["yes"][0])]
            nxt = q.answer({"id": s["id"], "struck": far}, root)
        else:
            nxt = q.answer({"id": s["id"], "skip": True}, root)
        kinds.append(s["kind"])
    assert kinds == ["belong"] * q.BELONG
    rows = q.log(root)
    assert all(r["answer"]["word"] == "glass-rooms" for r in rows if r["kind"] == "belong")
    assert len(w.load_word("glass-rooms", root)["yes"]) > len(word["yes"])


def test_a_screen_not_on_show_is_refused_and_a_skip_moves_on(root):
    s = q.current(root)
    with pytest.raises(ValueError):
        q.answer({"id": "nope", "skip": True}, root)
    nxt = q.answer({"id": s["id"], "skip": True}, root)
    assert nxt["id"] != s["id"] and q.log(root)[0]["answer"] == {"skipped": True}
    assert w.list_words(root) == []


def test_notice_and_odd_one_out_take_their_turns(root):
    s = q.current(root)
    q.answer({"id": s["id"], "struck": [], "name": "dunes"}, root)
    while len(q.log(root)) < 12:
        s = q.current(root)
        body = {"id": s["id"], "skip": True}
        if s["kind"] == "odd":
            assert len(s["posts"]) == 3 and set(s["posts"]) <= set(
                w.load_word(s["word"], root)["yes"]
            )
            body = {"id": s["id"], "odd": s["posts"][0], "text": "the only one at night"}
        if s["kind"] == "notice":
            assert len(s["posts"]) == 1
            body = {"id": s["id"], "text": "grain"}
        q.answer(body, root)
    kinds = [r["kind"] for r in q.log(root)]
    assert "notice" in kinds and "odd" in kinds
    odd = next(r for r in q.log(root) if r["kind"] == "odd")
    assert odd["answer"]["odd"] == odd["posts"][0]
