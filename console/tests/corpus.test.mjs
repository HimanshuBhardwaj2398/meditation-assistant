import assert from "node:assert/strict";
import { test } from "node:test";
import { indexTexts, search } from "../src/corpus.ts";

const texts = indexTexts([
  { uid: "mn10", collection: "mn", title: "Mindfulness Meditation", body: "On the breath" },
  { uid: "mn1", collection: "mn", title: "The root", body: "Seven kinds of mindfulness" },
  { uid: "sn1.1", collection: "sn", title: "Crossing", body: "Sāvatthī" },
]);

test("natural order and exact identifiers", () => {
  assert.deepEqual(
    search(texts, "", "").map((t) => t.uid),
    ["mn1", "mn10", "sn1.1"],
  );
  assert.deepEqual(
    search(texts, "", "MN 1").map((t) => t.uid),
    ["mn1"],
  );
});

test("searches bodies, ignores accents, prioritizes titles and honors the collection", () => {
  assert.deepEqual(
    search(texts, "", "mindfulness").map((t) => t.uid),
    ["mn10", "mn1"],
  );
  assert.equal(search(texts, "", "savatthi")[0].uid, "sn1.1");
  assert.equal(search(texts, "mn", "savatthi").length, 0);
});
