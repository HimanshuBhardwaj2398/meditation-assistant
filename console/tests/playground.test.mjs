import assert from "node:assert/strict";
import { test } from "node:test";
import { matches, passageKey, ranks, scoreLabel } from "../src/playgroundApi.ts";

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

test("distinguish missing scores from zero", () => {
  assert.equal(scoreLabel(null), "Unscored");
  assert.equal(scoreLabel(0), "Score 0.0000");
  assert.equal(scoreLabel(0.123456), "Score 0.1235");
});
