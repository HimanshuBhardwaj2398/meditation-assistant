import assert from "node:assert/strict";
import { test } from "node:test";
import { askAgent } from "../src/chatApi.ts";

function stream(...parts) {
  return new Response(
    new ReadableStream({
      start(controller) {
        for (const part of parts) controller.enqueue(part);
        controller.close();
      },
    }),
  );
}

test("handles split UTF-8, split lines and multiple events per read", async (t) => {
  const data = new TextEncoder().encode(
    '{"type":"delta","text":"Jhāna"}\n{"type":"delta","text":"."}\n{"type":"done","text":"Jhāna."}\n',
  );
  const split = data.indexOf(0xc4) + 1;
  assert.ok(split > 0);
  t.mock.method(globalThis, "fetch", () => stream(data.slice(0, split), data.slice(split)));
  const updates = [];
  const reply = await askAgent("Question", [], new AbortController().signal, (text) =>
    updates.push(text),
  );
  assert.deepEqual(updates, ["Jhāna", "Jhāna."]);
  assert.equal(reply.text, "Jhāna.");
});

test("only three completed exchanges precede the current question", async (t) => {
  const prior = [1, 2, 3, 4].map((n) => ({ question: "q" + n, text: "a" + n, reply: { type: "done" } }));
  prior.push({ question: "failed", text: "partial", error: "stopped" });
  const fetch = t.mock.method(globalThis, "fetch", () => new Response('{"type":"done","text":"ok"}\n'));
  await askAgent("new", prior, new AbortController().signal, () => {});
  assert.deepEqual(JSON.parse(fetch.mock.calls[0].arguments[1].body), {
    message: "new",
    history: [2, 3, 4].flatMap((n) => [
      { role: "user", content: "q" + n },
      { role: "assistant", content: "a" + n },
    ]),
  });
});

for (const terminal of ["", '{"type":"error"}\n']) {
  test("rejects a partial response on " + (terminal ? "agent failure" : "disconnect"), async (t) => {
    t.mock.method(
      globalThis,
      "fetch",
      () => new Response('{"type":"delta","text":"incomplete"}\n' + terminal),
    );
    const updates = [];
    await assert.rejects(
      askAgent("question", [], new AbortController().signal, (text) => updates.push(text)),
    );
    assert.deepEqual(updates, ["incomplete"]);
  });
}
