"""First callers arriving together share one model load."""

import sys
import threading
import time
import types


def _race(fn, n=4):
    start = threading.Barrier(n)
    out = []

    def run():
        start.wait()
        out.append(fn())

    threads = [threading.Thread(target=run) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return out


def test_concurrent_first_use_loads_the_model_once(monkeypatch):
    from ytk import store

    built = []

    class SlowModel:
        def __init__(self, *args, **kwargs):
            built.append(1)
            time.sleep(0.2)

    fake = types.ModuleType("sentence_transformers")
    fake.SentenceTransformer = SlowModel  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake)

    ef = store.InstructionAwareEF(model_name="m", query_prefix="q: ", fp16=False, max_seq=0)
    models = _race(ef._load)

    assert len(built) == 1
    assert all(m is models[0] for m in models)


def test_concurrent_first_request_builds_one_embedding_function(monkeypatch):
    from ytk import store

    built = []

    class SlowEF:
        def __init__(self, **kwargs):
            built.append(1)
            time.sleep(0.2)

    monkeypatch.setattr(store, "_efs", {})
    monkeypatch.setattr(store, "InstructionAwareEF", SlowEF)

    # The suite runs on v1; v2 is the epoch built from InstructionAwareEF.
    efs = _race(lambda: store._get_ef("v2"))

    assert len(built) == 1
    assert all(e is efs[0] for e in efs)
