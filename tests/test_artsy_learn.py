"""The /artsy learner: vectors cache, warmup, model picks, and the out-of-sample score."""

import json
import random

import numpy as np
import pytest

from ytk.ui import artsy_learn as al

DIMS = {"siglip2": 24, "dinov3": 32, "radio": 20, "csd": 16}


@pytest.fixture
def root(tmp_path):
    """200 posts; the first 60 share one direction in DINOv3 only."""
    rng = np.random.default_rng(0)
    for i in range(200):
        d = tmp_path / f"{i:012x}" / "views"
        d.mkdir(parents=True)
        for f, k in al.SPACES.items():
            x = rng.normal(size=(3, DIMS[f])).astype(np.float32)
            if f == "dinov3" and i < 60:
                x[:, 0] += 6
            np.savez(d / f"{f}.npz", **{k: x})
    al.reset()
    yield tmp_path
    al.reset()


def keys(n):
    return [f"{i:012x}" for i in range(n)]


def test_views_cache_holds_every_post_per_space(root):
    v = al.views(root, wait=True)
    assert v is not None
    assert len(v.keys) == 200
    assert all(v.spaces[f].shape == (200, min(al.DIMS, DIMS[f])) for f in al.SPACES)
    assert (root / "artsy_views.npz").exists()


def test_order_is_fixed_whatever_the_input_order():
    assert al.stack_order(["b", "a", "c"]) == al.stack_order(["c", "b", "a"])


def test_before_warmup_pages_come_in_order_and_skip_labels(root):
    al.views(root, wait=True)
    order = keys(200)
    picks = al.step(order, [order[0]], [order[1]], [order[2]], 4, root, random.Random(1))
    assert sorted(picks) == order[3:7]
    assert not (root / "artsy_log.jsonl").exists()


def test_after_warmup_the_model_finds_the_planted_look(root):
    al.views(root, wait=True)
    order = keys(200)
    artsy, seen = keys(40), keys(200)[100:140]
    picks = al.step(order, artsy, seen, [], 60, root, random.Random(2))
    log = [json.loads(line) for line in (root / "artsy_log.jsonl").read_text().splitlines()]
    sure = [r["key"] for r in log if r["kind"] == "sure"]
    # Only 20 planted posts are left unlabeled: the first sure picks must be among them.
    assert len(sure) >= 5 and sum(int(k, 16) < 60 for k in sure[:5]) >= 4
    assert len(set(picks)) == len(picks)
    assert not set(picks) & set(artsy + seen)


def test_score_counts_only_random_picks_and_names_the_space_that_sees_it(root):
    al.views(root, wait=True)
    order = keys(200)
    artsy, seen = keys(40), keys(200)[100:140]
    rng, shown_so_far = random.Random(3), []
    for _ in range(4):
        shown_so_far += al.step(order, artsy, seen, shown_so_far, 30, root, rng)
    logged = [json.loads(line) for line in (root / "artsy_log.jsonl").read_text().splitlines()]
    shown = {r["key"] for r in logged if r["kind"] == "random"}
    # The owner labels what he was shown: planted posts are the ones he flags.
    s = al.stats(
        artsy + [k for k in shown if int(k, 16) < 60],
        seen + [k for k in shown if int(k, 16) >= 60],
        root,
    )
    assert s["tested"] == len(shown) >= al.MIN_EVAL
    assert s["score"] > 0.85
    assert s["spaces"][0]["name"] == "DINOv3"


def test_auc_orders_pairs_and_counts_ties_half():
    assert al._auc([0.9, 0.8], [0.1, 0.2]) == 1.0
    assert al._auc([0.5], [0.5]) == 0.5


def test_a_retrain_is_reported_with_its_round_and_labels(root):
    al.views(root, wait=True)
    order = keys(200)
    assert al.stats([], [], root)["fit"] is None
    artsy, seen = keys(40), keys(200)[100:140]
    al.step(order, artsy, seen, [], 1, root, random.Random(4))
    al.step(order, artsy, seen, [], 1, root, random.Random(5))
    fit = al.stats(artsy, seen, root)["fit"]
    assert fit["round"] == 2 and fit["artsy"] == 40 and fit["seen"] == 40
