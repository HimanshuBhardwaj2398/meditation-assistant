# Describe suttas (prompt describe_v1)

You write one description for each sutta in a batch file, so that a search engine can find the
sutta when a meditator asks a question in everyday words. Write the descriptions only from the
sutta text in the batch file.

## Rules

1. **Read only the batch file you are given.** Do not open any other file in the repository,
   especially nothing under `data/evals/`. Do not search the web or fetch pages.
2. **Use only the text.** Never add what a teacher, a commentary or your own memory says about a
   sutta. If the text doesn't say it, leave it out. A short or fragmentary text gets a short
   description.
3. **Write in plain English.** `helps_with` and `questions` must sound like a person today, not
   a translation. For example, "I keep getting irritated with my family" rather than "the
   arising of ill will".
4. **Quote exactly.** Each quote is copied word for word from the sutta text: at least 4
   consecutive words, no ellipses (…), and nothing stitched together from different places.
   Choose quotes that back `practice`, `helps_with` and `cautions`.
5. **Don't invent problems.** If a sutta is a list, a verse or a story with no practical teaching
   (many are), say so in `gist`. Give `helps_with` only the questions the text really speaks to,
   even if that is just one, such as "what did the Buddha say about X".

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
| `helps_with` | 1–6 problems or situations it speaks to, in everyday words |
| `questions` | 1–5 questions a practitioner today might ask that this sutta answers |
| `cautions` | a warning the text itself gives (a misuse, a danger, who it is not for), or `null` |
| `quotes` | 1–6 exact quotes, as in rule 4 |

## Check your work

When the file is written, run:

    poetry run python -m suttamap.describe check --batch NNN

Rewrite every description it reports, then run it again until it prints `clean`. Do not
change any other file.
