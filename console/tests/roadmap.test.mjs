import assert from "node:assert/strict";
import { test } from "node:test";
import { roadmapUrl, suggestionUrl } from "../src/roadmap.ts";

test("only a Linear HTTPS link with a path enables the roadmap", () => {
  const link = "https://linear.app/example/document/roadmap";
  assert.equal(roadmapUrl(link), link);
  for (const input of [
    undefined,
    "",
    "invalid",
    "https://linear.app/",
    "http://linear.app/a",
    "https://linear.app.example.com/doc",
    "https://user@linear.app/doc",
  ]) {
    assert.equal(roadmapUrl(input), undefined);
  }
});

test("suggestions open a topic-specific draft without adding extra fields", () => {
  const url = new URL(suggestionUrl("Reading & search #2"));
  assert.equal(url.pathname, "/HimanshuBhardwaj2398/meditation-assistant/issues/new");
  assert.equal(url.searchParams.get("title"), "Suggestion for Reading & search #2");
  assert.match(url.searchParams.get("body"), /omit personal details/);
  assert.equal(url.searchParams.size, 2);
});
