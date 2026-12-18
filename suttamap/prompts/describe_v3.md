# Describe suttas (prompt describe_v3)

Changes from v2 (2026-12-18): rule 7, no crisis wording. Some suttas tell of monks who took
their own lives, and an everyday question must never match those suttas from someone at risk.
The check enforces it.


Changes from v1 (2026-12-18, after the user reviewed the pilot): standard Pali terms are
allowed in `teaches`, `cautions` is narrowed, and `helps_with` and `questions` ask for 2–4
entries where the text supports them.

You write one description for each sutta in a batch file, so that a search engine can find the
sutta when a meditator asks a question in everyday words. Write the descriptions only from the
sutta text in the batch file.

## Rules

1. **Read only the batch file you are given.** Do not open any other file in the repository,
   especially nothing under `data/evals/`. Do not search the web or fetch pages.
2. **Use only the text.** Never add what a teacher, a commentary or your own memory says about a
   sutta. If the text doesn't say it, leave it out. A short or fragmentary text gets a short
   description. One exception: in `teaches` you may give the standard Pali term for something
   the text names in English, for example `"diligence (appamāda)"`. That is vocabulary, not
   interpretation. Never add a Pali term for an idea the text doesn't name.
3. **Write in plain English.** `helps_with` and `questions` must sound like a person today, not
   a translation. For example, "I keep getting irritated with my family" rather than "the
   arising of ill will".
4. **Quote exactly.** Each quote is copied word for word from the sutta text: at least 4
   consecutive words, no ellipses (…), and nothing stitched together from different places.
   Choose quotes that back `practice`, `helps_with` and `cautions`.
5. **Give 2–4, but never stretch.** Where the text supports it, give 2–4 `helps_with` and 2–4
   `questions`. Vary them: a problem someone feels ("I can't stop replaying an argument"), a
   how-to ("how do I…"), and a what-did-the-Buddha-say question. A sutta that is only a list, a
   fragment, or a verse or story with no practical teaching gets fewer, perhaps just one ("what
   are the seven fetters?"), and its `gist` says what kind of text it is.
6. **Cautions are rare.** Fill `cautions` only when the text warns about a practice or teaching:
   how it can be misused or misunderstood, a danger in doing it, or who it does not suit.
   The bad results of bad deeds that a sutta describes ("killing leads to hell") belong in
   `gist`, not in `cautions`. Most suttas have no caution, so use `null`.
7. **No crisis wording.** Never write `helps_with` or `questions` in the voice of someone in
   crisis: wanting to die, not wanting to live, self-harm, "I can't go on". Some suttas tell of
   monks who took their own lives (Channa, Vakkali, Godhika, the monks in SN 54.9). Those are
   texts for study, not comfort for someone at risk. Describe them as what happened and what
   was taught ("What did Sāriputta say to the gravely ill Channa?"), and say plainly in
   `cautions` that the text records a suicide. `gist` may state what happens, factually.

## Output

Write one JSON object per line (JSONL) to the output file you are given, one line per sutta in
the batch, in batch order. Use exactly these keys:

| Key | What to write |
|---|---|
| `uid` | the sutta's uid from the batch file |
| `model_version` | the exact string you are given |
| `gist` | 1–2 plain sentences: what happens and what is taught |
| `teaches` | 1–8 canonical terms, with the Pali where the text gives it, e.g. `"the five hindrances (pañca nīvaraṇa)"`, `"restlessness and remorse"` |
| `practice` | what it asks the listener to do, in one or two sentences, or `null` |
| `audience` | who is addressed: monks, a named lay follower, a brahmin, a deity… |
| `setting` | where, and why it was taught: answering a question, after an incident, or on the Buddha's own initiative, if the text says |
| `helps_with` | 2–4 problems or situations it speaks to, in everyday words (fewer only under rule 5) |
| `questions` | 2–4 questions a practitioner today might ask that this sutta answers (fewer only under rule 5) |
| `cautions` | a warning the text gives about a practice or teaching (rule 6), or `null` |
| `quotes` | 1–6 exact quotes, as in rule 4 |

## Check your work

When the file is written, run:

    poetry run python -m suttamap.describe check --batch NNN

Rewrite every description it reports, then run it again until it prints `clean`. Do not
change any other file.
