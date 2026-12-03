import test from "node:test";
import assert from "node:assert/strict";
import { HUB, sendToHub } from "../src/hub.js";

const urls = ["https://www.youtube.com/watch?v=a", "https://www.youtube.com/watch?v=b"];

function fakeFetch(responses) {
  const calls = [];
  const impl = async (url, init) => {
    calls.push({ url, init });
    const r = responses[calls.length - 1];
    if (r instanceof Error) throw r;
    return {
      ok: r.status >= 200 && r.status < 300,
      status: r.status,
      json: async () => {
        if (r.body === undefined) throw new SyntaxError("no body");
        return r.body;
      },
    };
  };
  return { impl, calls };
}

test("success posts queue/add then ingest and returns started", async () => {
  const { impl, calls } = fakeFetch([
    { status: 200, body: { added: 2, pending: 2 } },
    { status: 200, body: { started: 3 } },
  ]);
  const res = await sendToHub(urls, "watch later", impl);
  assert.deepEqual(res, { ok: true, sentUrls: urls, started: 3 });
  assert.equal(calls.length, 2);
  assert.equal(calls[0].url, `${HUB}/api/queue/add`);
  assert.equal(calls[1].url, `${HUB}/api/ingest`);
  for (const c of calls) {
    assert.equal(c.init.method, "POST");
    assert.equal(c.init.headers["Content-Type"], "application/json");
  }
  assert.deepEqual(JSON.parse(calls[0].init.body), { urls });
  assert.deepEqual(JSON.parse(calls[1].init.body), { urls, tags: ["watch later"], thought: "" });
});

test("queue-add 500 makes no ingest call", async () => {
  const { impl, calls } = fakeFetch([{ status: 500 }]);
  const res = await sendToHub(urls, "t", impl);
  assert.deepEqual(res, { ok: false, error: "HTTP 500" });
  assert.equal(calls.length, 1);
});

test("ingest 400 returns the hub detail", async () => {
  const detail = "Not in the pending queue: ['x']";
  const { impl } = fakeFetch([
    { status: 200, body: { added: 2, pending: 2 } },
    { status: 400, body: { detail } },
  ]);
  const res = await sendToHub(urls, "t", impl);
  assert.deepEqual(res, { ok: false, error: detail });
});

test("rejected fetch returns the exception message", async () => {
  const msg = "NetworkError when attempting to fetch resource.";
  const { impl } = fakeFetch([new TypeError(msg)]);
  const res = await sendToHub(urls, "t", impl);
  assert.deepEqual(res, { ok: false, error: msg });
});

test("rejection on the ingest call is also reported", async () => {
  const { impl } = fakeFetch([{ status: 200, body: {} }, new TypeError("down")]);
  assert.deepEqual(await sendToHub(urls, "t", impl), { ok: false, error: "down" });
});

test("2xx with an unparseable body still counts as sent", async () => {
  const { impl } = fakeFetch([{ status: 200 }, { status: 200 }]);
  const res = await sendToHub(urls, "t", impl);
  assert.equal(res.ok, true);
  assert.equal(res.started, 0);
});
