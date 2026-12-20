import assert from "node:assert/strict";
import { test } from "node:test";
import { availableMethods, readAnswer, AskFailure } from "../src/askApi.ts";

function stream(events) {
  const bytes = new TextEncoder().encode(
    events.map((event) => JSON.stringify(event) + "\n").join(""),
  );
  return new Response(
    new ReadableStream({
      start(controller) {
        for (const byte of bytes) controller.enqueue(Uint8Array.of(byte));
        controller.close();
      },
    }),
    { headers: { "Content-Type": "application/x-ndjson" } },
  );
}

test("older servers keep Auto and JSON answers", async () => {
  assert.deepEqual(availableMethods(), ["auto"]);
  assert.deepEqual(availableMethods(["mmr", "hybrid", "sutta_map", "unknown"]), [
    "auto",
    "hybrid",
    "sutta_map",
  ]);
  const old = { question: "MN 10", answer: "test", citations: [] };
  assert.deepEqual(await readAnswer(Response.json(old), assert.fail), old);
});

test("step stream survives arbitrary UTF-8 boundaries", async () => {
  const steps = [];
  const reply = await readAnswer(
    stream([
      { type: "step", step: { id: 1, status: "started" } },
      { type: "step", step: { id: 1, status: "ok" } },
      { type: "done", answer: { answer: "Āhāra" } },
    ]),
    (s) => steps.push(s.status),
  );
  assert.deepEqual(steps, ["started", "ok"]);
  assert.equal(reply.answer, "Āhāra");
});

test("interrupted streams and model failures do not replace successful results", async () => {
  await assert.rejects(readAnswer(stream([]), assert.fail), AskFailure);
  await assert.rejects(
    readAnswer(
      stream([{ type: "error", detail: "Busy", execution: { outcome: "limited" } }]),
      assert.fail,
    ),
    (e) => e instanceof AskFailure && e.execution.outcome === "limited",
  );
});
