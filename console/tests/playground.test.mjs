import assert from "node:assert/strict";
import { test } from "node:test";
import { matches, passageKey, ranks, scoreLabel, strategyName } from "../src/playgroundApi.ts";

function item(id, index, uuid = null) {
  return {
    headers: ["MN 10 > Breath"],
    result: {
      document_id: id,
      chunk_index: index,
      chunk_uuid: uuid,
      text: "Shared wording",
      source_title: "Mindfulness",
      rank: 3,
    },
  };
}

test("compare by UUID first, then by document and index, never by matching text alone", () => {
  const left = ranks([item(1, 0, "u"), item(2, 0), item(null, null)]);
  assert.equal(left.get(passageKey(item(1, 0, "u"))), 3);
  assert.equal(left.get(passageKey(item(1, 0, "stale"))), undefined);
  assert.equal(left.get(passageKey(item(2, 0))), 3);
  assert.equal(left.get(passageKey(item(3, 0))), undefined);
  assert.equal(left.size, 2);
});

test("match title, full text or header without changing ranks", () => {
  const passage = item(1, 0);
  for (const query of ["MINDFUL", " Wording ", "breath"]) assert(matches(passage, query));
  assert(!matches(passage, "unrelated"));
  assert.equal(passage.result.rank, 3);
});

test("filter by Pāli title or discourse reference", () => {
  const passage = item(1, 0);
  passage.result.metadata = { sutta_label: "MN 10 · Mindfulness Meditation · Satipaṭṭhānasutta" };
  assert(matches(passage, "MN 10"));
  assert(matches(passage, "Satipaṭṭhāna"));
});

test("distinguish missing scores from zero", () => {
  assert.equal(scoreLabel(null), "Unscored");
  assert.equal(scoreLabel(0), "Score 0.0000");
  assert.equal(scoreLabel(0.123456), "Score 0.1235");
});

test("labels the API's discourse and three-part strategies", () => {
  assert.equal(strategyName("sutta_map"), "SuttaMap");
  assert.equal(strategyName("three_part"), "Three-part search");
  assert.equal(strategyName("sutta_lookup"), "Specific sutta");
});
