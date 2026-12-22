import assert from "node:assert/strict";
import { test } from "node:test";
import { cleanExcerpt, splitPassage, translatorName } from "../src/passage.ts";

test("lifts breadcrumbs and the title out of a stored passage", () => {
  const text =
    "* Linked Discourses 36.6\n* 1. With Verses\n\n# An Arrow  \n“Mendicants, an unlearned ordinary person…”  \n“Our teachings are rooted in the Buddha. …”  \n";
  const passage = splitPassage(text);
  assert.deepEqual(passage.crumbs, ["Linked Discourses 36.6", "1. With Verses"]);
  assert.equal(passage.heading, "An Arrow");
  assert.equal(
    passage.body,
    "“Mendicants, an unlearned ordinary person…”\n\n“Our teachings are rooted in the Buddha. …”",
  );
});

test("a continuation passage keeps its text and has no heading", () => {
  const passage = splitPassage("It’s like a person who is struck with an arrow. >\n> A wise person");
  assert.deepEqual(passage.crumbs, []);
  assert.equal(passage.heading, null);
  assert.equal(passage.body, "It’s like a person who is struck with an arrow.\n> A wise person");
});

test("excerpts drop flattened breadcrumbs, heading marks and a repeated title", () => {
  assert.equal(
    cleanExcerpt(
      "* Numbered Discourses 10.53 * 6. Your Own Mind # Stagnation “Mendicants, I don’t praise stagnation…",
      "Stagnation",
    ),
    "“Mendicants, I don’t praise stagnation…",
  );
  assert.equal(
    cleanExcerpt("Furthermore, take an untrue person who receives robes…", "A True Person"),
    "Furthermore, take an untrue person who receives robes…",
  );
  assert.equal(cleanExcerpt("of pleasure and pain. > A learned person", null), "of pleasure and pain. A learned person");
});

test("names known translators and falls back to the identifier", () => {
  assert.equal(translatorName("sujato"), "Bhikkhu Sujato");
  assert.equal(translatorName("walton"), "Walton");
  assert.equal(translatorName(null), null);
});
