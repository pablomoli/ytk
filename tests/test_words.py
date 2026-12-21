"""Taught words: labels per word, the learner, the honest score, and the readback."""

import json
import os
import random

import numpy as np
import pytest
import yaml
from PIL import Image

from ytk.ui import words as w

DIMS = {"siglip2": 24, "dinov3": 32, "radio": 20, "csd": 16}
N = 160
PLANTED = 50  # posts 0..49 carry the look: a DINOv3 direction, dark frames, a SigLIP direction


def key(i):
    return f"{i:012x}"


@pytest.fixture
def root(tmp_path):
    rng = np.random.default_rng(0)
    for i in range(N):
        post = tmp_path / key(i)
        (post / "views").mkdir(parents=True)
        (post / "frames").mkdir()
        for f, k in w.SPACES.items():
            x = rng.normal(size=(2, DIMS[f])).astype(np.float32)
            if i < PLANTED and f == "dinov3":
                x[:, 0] += 6
            if i < PLANTED and f == "siglip2":
                x[:, 1] += 6
            np.savez(post / "views" / f"{f}.npz", **{k: x})
        np.savez(post / "vectors.npz", content=rng.normal(size=12).astype(np.float32))
        level = 20 if i < PLANTED else 170
        for j in range(2):
            px = np.clip(rng.normal(level, 30, (32, 32, 3)), 0, 255).astype(np.uint8)
            Image.fromarray(px).save(post / "frames" / f"f-{j}.jpg")
    words = np.zeros((3, DIMS["siglip2"]), np.float32)
    words[0, 1], words[1, 5], words[2, 9] = 1, 1, 1
    np.savez(
        tmp_path / "siglip2_look_words.npz",
        prompts=np.array(["glowing light on a black background", "pastel colors", "a map"]),
        text=words,
    )
    w.reset()
    w.views(tmp_path, wait=True)
    yield tmp_path
    w.reset()


def test_words_are_created_listed_and_saved_apart(root):
    assert w.create_word("Cozy Rooms", root) == "cozy-rooms"
    w.save_word("cozy-rooms", [key(1), key(1), "bad"], [key(1), key(2)], root)
    assert w.load_word("cozy-rooms", root) == {
        "name": "Cozy Rooms",
        "yes": [key(1)],
        "seen": [key(2)],
        "no": [],
        "seed": [],
        "rev": 1,
    }
    assert [x["slug"] for x in w.list_words(root)] == ["cozy-rooms"]
    with pytest.raises(KeyError):
        w.load_word("../etc", root)


def test_words_come_grouped_by_the_hand_written_fields(root):
    for name in ("cozy", "neon", "lift", "zebra"):
        w.create_word(name, root)
    (root / "words" / "_fields.yaml").write_text("Body: [lift]\nLooks: [neon, cozy]\n")
    got = [(x["slug"], x["field"]) for x in w.list_words(root)]
    assert got == [("lift", "Body"), ("neon", "Looks"), ("cozy", "Looks"), ("zebra", w.OTHER)]


def test_a_tab_reading_an_older_revision_cannot_undo_a_newer_save(root):
    w.create_word("lift", root)
    one = w.save_word("lift", [key(i) for i in range(10)], [], root, rev=0)
    assert one["rev"] == 1
    # A second tab still holds revision 0 and fewer labels: refused, and told what is saved.
    with pytest.raises(w.Stale) as got:
        w.save_word("lift", [key(1)], [], root, rev=0)
    assert got.value.current["yes"] == one["yes"] and got.value.current["rev"] == 1
    assert w.load_word("lift", root)["yes"] == one["yes"]
    # Ordering the stack by search keeps the revision a tab is holding.
    query = np.asarray(np.load(root / key(7) / "vectors.npz")["content"], np.float64)
    w.seed_by_search("lift", list(query), {}, root)
    assert w.save_word("lift", one["yes"] + [key(20)], [], root, rev=1)["rev"] == 2


def test_old_artsy_labels_move_into_a_word(tmp_path):
    (tmp_path / "artsy.yaml").write_text(yaml.safe_dump({"artsy": [key(1)], "seen": [key(2)]}))
    (tmp_path / "artsy_log.jsonl").write_text("{}\n")
    assert w.load_word("artsy", tmp_path)["yes"] == [key(1)]
    assert (tmp_path / "words" / "artsy.log.jsonl").exists()


def test_cache_holds_five_spaces_and_traits(root):
    v = w.views(root)
    assert v is not None and len(v.keys) == N
    assert set(v.spaces) == set(w.ALL_SPACES)
    assert v.traits.shape == (N, len(w.TRAITS))
    dark = list(w.TRAITS).index("dark")
    assert v.traits[:PLANTED, dark].mean() > v.traits[PLANTED:, dark].mean()


def test_before_warmup_pages_come_in_order(root):
    order = [key(i) for i in range(N)]
    picks = w.step("x", order, [order[0]], [order[1]], [order[2]], 4, root, random.Random(1))
    assert sorted(picks) == order[3:7]


def test_after_warmup_sure_picks_carry_the_look_and_retrains_are_counted(root):
    order = [key(i) for i in range(N)]
    yes, seen = order[:30], order[100:130]
    w.step("x", order, yes, seen, [], 40, root, random.Random(2))
    w.step("x", order, yes, seen, [], 1, root, random.Random(3))
    log = [json.loads(line) for line in (root / "words" / "x.log.jsonl").read_text().splitlines()]
    sure = [r["key"] for r in log if r["kind"] == "sure"]
    assert len(sure) >= 3 and sum(int(k, 16) < PLANTED for k in sure[:3]) >= 2
    assert w.stats("x", yes, seen, root)["fit"]["round"] == 2


def test_readback_names_the_planted_traits_and_phrase(root):
    yes = [key(i) for i in range(30)]
    seen = [key(i) for i in range(100, 140)]
    labels = {k: "cozy neon night" if int(k, 16) < PLANTED else "tax tips" for k in yes + seen}
    r = w.readback("x", yes, seen, labels, root)
    assert r["ready"]
    top = r["traits"][0]
    assert top["trait"] in {"dark", "brightness"} and top["clear"]
    assert r["phrases"][0]["phrase"] == "glowing light on a black background"
    assert r["phrases"][0]["clear"]
    # Relative scores sum to zero across phrases: the others may clear, but only as "unlike".
    assert not any(p["clear"] and p["auc"] > 0.5 for p in r["phrases"][1:])
    assert r["unlike"] and r["unlike"][0]["phrase"] != "glowing light on a black background"
    assert {c["word"] for c in r["captions"][:3]} >= {"cozy", "neon"}
    assert r["spaces"] and len(r["near_misses"]) == 12


def test_readback_on_random_labels_clears_at_about_the_null_rate(root):
    """Traits and phrases each hold a 5% family-wise rate; anything clear in ~10% of runs."""
    keys = [key(i) for i in range(PLANTED, N)]
    hits = 0
    for seed in range(20):
        random.Random(seed).shuffle(keys)
        r = w.readback("x", keys[:40], keys[40:100], {}, root)
        hits += any(x["clear"] for x in r["traits"] + r["phrases"])
    assert hits <= 5


def test_auc_orders_pairs_and_counts_ties_half():
    assert w._auc([0.9, 0.8], [0.1, 0.2]) == 1.0
    assert w._auc([0.5], [0.5]) == 0.5


def test_list_skips_finder_metadata_files(tmp_path):
    w.create_word("cozy", tmp_path)
    (tmp_path / "words" / "._cozy.yaml").write_bytes(b"\x00\x05\x16\x07")
    assert [x["slug"] for x in w.list_words(tmp_path)] == ["cozy"]


def test_readback_ranks_as_many_next_posts_as_asked(root):
    yes, seen = [key(i) for i in range(40)], [key(i) for i in range(60, 130)]
    r = w.readback("cozy", yes, seen, {}, root, top=25)
    assert len(r["next"]) == 25 and len(r["next_scores"]) == 25
    assert r["next_scores"] == sorted(r["next_scores"], reverse=True)
    assert not set(r["next"]) & (set(yes) | set(seen))
    assert 0 < r["likely"] <= r["unjudged"] == 160 - 110
    # The planted look is posts 0-49: the ten left unjudged lead the ranking.
    assert {key(i) for i in range(40, 50)} <= set(r["next"][:14])


def test_a_firm_no_is_kept_apart_from_a_skip_and_outranked_by_a_yes(root):
    w.create_word("cozy", root)
    w.save_word("cozy", [key(1)], [key(2), key(3)], root, no=[key(1), key(3), key(4)])
    d = w.load_word("cozy", root)
    assert (d["yes"], d["seen"], d["no"]) == ([key(1)], [key(2)], [key(3), key(4)])
    # A page that predates firm noes sends none: the stored ones stay.
    w.save_word("cozy", [key(1)], [key(2)], root)
    assert w.load_word("cozy", root)["no"] == [key(3), key(4)]


def test_a_firm_no_weighs_more_than_a_skip(root):
    v = w.views(root, wait=True)
    yes = [key(i) for i in range(30)]
    seen = [key(i) for i in range(100, 140)]
    wrong = [key(i) for i in range(30, 40)]  # carry the planted look, judged not the word
    rest = [v.index()[key(i)] for i in range(40, 50)]
    skipped = w.fit(v, yes, seen + wrong)
    firm = w.fit(v, yes, seen, wrong)
    assert skipped is not None and firm is not None
    assert firm.proba["all"][rest].mean() < skipped.proba["all"][rest].mean()


def test_near_misses_are_skips_only_and_firm_noes_leave_the_ranking(root):
    yes, seen = [key(i) for i in range(30)], [key(i) for i in range(100, 140)]
    no = [key(i) for i in range(30, 36)]
    r = w.readback("cozy", yes, seen + [key(36)], {}, root, top=200, no=no)
    assert key(36) in r["near_misses"] and not set(no) & set(r["near_misses"])
    assert not set(no) & set(r["next"])


def test_a_seeded_word_serves_its_seed_first_then_forgets_it(root):
    seed = [key(i) for i in (140, 7, 99)]
    assert w.create_word("nodes", root, seed) == "nodes"
    w.save_word("nodes", [], [key(99)], root)
    d = w.load_word("nodes", root)
    assert d["seed"] == seed  # saving labels keeps the seed
    order = [key(i) for i in range(160)]
    first = w.step("nodes", order, [], d["seen"], [], 4, root, random.Random(0), seed=seed)
    assert set(first) == {key(140), key(7), key(0), key(1)}
    # Once it has learned, the posts drawn at random come from the plain order.
    yes, seen = [key(i) for i in range(30)], [key(i) for i in range(100, 130)]
    for trial in range(5):
        w.step("nodes", order, yes, seen, [], 14, root, random.Random(trial), seed=seed)
    rows = [json.loads(x) for x in (root / "words" / "nodes.log.jsonl").read_text().splitlines()]
    assert not [r for r in rows if r["kind"] == "random" and r["key"] == key(140)]


def test_a_post_the_page_cannot_draw_is_never_served(root):
    order = [key(i) for i in range(1, 160)]  # key(0) has vectors but nothing to draw
    first = w.step("x", order, [], [], [], 4, root, random.Random(0), seed=[key(0), key(5)])
    assert key(0) not in first and key(5) in first
    yes, seen = [key(i) for i in range(1, 31)], [key(i) for i in range(100, 130)]
    for trial in range(5):
        assert key(0) not in w.step("x", order, yes, seen, [], 14, root, random.Random(trial))


def test_rank_like_puts_the_planted_look_first(root):
    v = w.views(root, wait=True)
    among = [key(i) for i in range(160)]
    top = w.rank_like(v, ["glowing light on a black background"], among, root)[:30]
    assert sum(int(k, 16) < PLANTED for k in top) >= 27


def test_a_readable_word_already_has_a_model_to_rank_with(root):
    # Reading back needs MIN_READ a side, more than the WARMUP the model starts from.
    assert w.MIN_READ >= w.WARMUP
    yes = [key(i) for i in range(30)]
    r = w.readback("cozy", yes, [key(i) for i in range(100, 108)], {}, root)
    assert (r["more_yes"], r["more_not"]) == (0, 0) and r["next"]


def test_looks_pair_posts_that_fit_with_skips_of_the_same_look_and_keep_notes(root):
    w.create_word("cozy", root)
    assert w.looks("cozy", root) == {"question": "", "looks": []}
    w.save_word("cozy", [key(i) for i in range(20)], [key(i) for i in range(100, 130)], root)
    file = root / "words" / "cozy.looks.json"
    file.write_text(
        json.dumps({"question": "Is it the light?", "looks": {"glow": [key(i) for i in range(8)]}})
    )
    d = w.looks("cozy", root, n=5)
    (look,) = d["looks"]
    assert d["question"] == "Is it the light?" and look["name"] == "glow"
    assert set(look["fits"]) == {key(i) for i in range(8)}  # every member, not a sample
    assert len(look["skipped"]) == 5 and set(look["skipped"]) <= {key(i) for i in range(100, 130)}
    w.save_look_note("cozy", "glow", False, "it is the object, not the light", root)
    note = w.looks("cozy", root)["looks"][0]["note"]
    assert (note["agree"], note["note"]) == (False, "it is the object, not the light")
    with pytest.raises(KeyError):
        w.save_look_note("cozy", "nope", True, "", root)
    # Taking a post out of a look leaves the word's labels alone, and can be undone.
    w.set_look_member("cozy", "glow", key(2), False, root)
    assert key(2) not in w.looks("cozy", root)["looks"][0]["fits"]
    assert key(2) in w.load_word("cozy", root)["yes"]
    assert json.loads(file.read_text())["removed"]["glow"] == [key(2)]
    w.set_look_member("cozy", "glow", key(2), True, root)
    assert key(2) in w.looks("cozy", root)["looks"][0]["fits"]
    assert json.loads(file.read_text())["removed"]["glow"] == []


def test_a_word_can_start_from_a_search_for_its_name(root):
    w.create_word("neon", root)
    w.save_word("neon", [key(3)], [key(4)], root)
    target = np.asarray(np.load(root / key(77) / "vectors.npz")["content"], np.float64)
    order = w.seed_by_search("neon", list(target), {key(120): "a NEON sign at night"}, root)
    assert order[:2] == [key(120), key(77)] and len(order) == N
    d = w.load_word("neon", root)
    assert d["seed"] == order and (d["yes"], d["seen"]) == ([key(3)], [key(4)])


def test_scores_and_one_post_verdicts(root):
    s = w.create_word("planted", root)
    w.judge(s, key(0), "yes", root)
    w.judge(s, key(1), "no", root)
    w.judge(s, key(0), "seen", root)
    d = w.load_word(s, root)
    assert (d["yes"], d["seen"], d["no"]) == ([], [key(0)], [key(1)])
    w.judge(s, key(0), "clear", root)
    assert w.load_word(s, root)["seen"] == []
    out = w.scores(s, root)
    assert out["p"] == {} and out["by"] == {} and out["more_yes"] == w.WARMUP
    with pytest.raises(ValueError):
        w.judge(s, key(0), "maybe", root)


def test_scores_carry_each_model_and_kin_follows_the_planted_look(root):
    s = w.create_word("planted", root)
    w.save_word(s, [key(i) for i in range(35)], [key(i) for i in range(60, 100)], root)
    out = w.scores(s, root)
    assert out["order"] == [key(i) for i in range(N)]
    assert set(out["by"]) == set(w.ALL_SPACES) and len(out["by"]["dinov3"]) == N
    # the look was planted in DINOv3 and SigLIP only: those read it, the text model cannot
    assert out["skill"]["dinov3"] > 0.9 > out["skill"]["text"]
    k = w.kin(root, k=4, among=10)
    assert k is not None and k["keys"] == out["order"]
    assert set(k["near"]) == set(w.KIN) and len(k["near"]["style"][0]) == 4
    planted = k["near"]["structure"][0]
    assert all(j < PLANTED for j in planted) and 0 not in planted
    assert all(0 <= a <= 1 for a in k["agree"])


def test_a_handful_of_planted_posts_reads_back_what_was_planted(root):
    out = w.shared([key(i) for i in range(12)], {}, root)
    assert out["ready"] and out["n"] == 12
    assert "glowing light on a black background" in out["phrases"]
    assert "more of the frame near black" in out["traits"] and "brightness" in out["traits_less"]
    # planted in the structure and subject models; the style and text vectors are noise
    assert {r["by"] for r in out["held"][:2]} == {"structure", "subject"}
    assert w.shared([key(0)], {}, root)["ready"] is False


def test_an_answer_pushes_its_unanswered_neighbors_and_never_an_answered_post(root):
    v = w.views(root, wait=True)
    index = v.index()
    yes = [key(i) for i in range(10)]
    seen = [key(i) for i in range(100, 110)]
    rows = np.array([index[k] for k in yes + seen])
    y = np.r_[np.ones(10), np.zeros(10)]
    at, label, share = w._spread(v, rows, y, np.ones(20))
    assert len(at) and not set(at.tolist()) & set(rows.tolist())
    assert share.max() <= w.SPREAD and set(label.tolist()) <= {0.0, 1.0}
    # the push thins once a word has more answers than FADE a side
    many = np.array([index[key(i)] for i in [*range(30), *range(100, 130)]])
    _, _, thin = w._spread(v, many, np.r_[np.ones(30), np.zeros(30)], np.ones(60))
    assert thin.max() <= w.SPREAD * w.FADE / 30 + 1e-9


def test_creators_come_from_the_download_and_the_hand_written_list(root):
    for i, who in ((0, "ana"), (1, "ana"), (2, "ana"), (3, "bo")):
        (root / key(i) / "read.json").write_text(json.dumps({"author": who}))
    w.reset()
    assert w.creators(root) == {key(0): "ana", key(1): "ana", key(2): "ana", key(3): "bo"}
    # two handles listed by hand under one person count as one creator
    (root / "creators.yaml").write_text("Ana B: [ana, bo]\n")
    assert set(w.creators(root).values()) == {"Ana B"}


def test_a_post_pulled_after_the_cache_joins_it_on_the_next_load(root, monkeypatch):
    post = root / key(N)
    (post / "views").mkdir(parents=True)
    for f, k in w.SPACES.items():
        np.savez(post / "views" / f"{f}.npz", **{k: np.ones((2, DIMS[f]), np.float32)})
    np.savez(post / "vectors.npz", content=np.ones(12, np.float32))
    old = (root / "words_views.npz").stat().st_mtime - 60
    os.utime(root / "words_views.npz", (old, old))
    w.reset()
    assert key(N) in w.views(root, wait=True).keys
    # a cache newer than every post is read, not rebuilt
    calls = []
    monkeypatch.setattr(w, "build_views", lambda r: calls.append(r))
    w.reset()
    assert key(N) in w.views(root, wait=True).keys and calls == []
