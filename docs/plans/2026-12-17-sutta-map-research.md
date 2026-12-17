# Sutta map: research

Date: 2026-12-17. This research backs the [sutta map design](2026-12-17-sutta-map-design.md).

The question it answers: when a person brings a question or a difficulty, how do teachers decide
**which sutta to use, when, for whom, and how to read it**? And can a retrieval agent be given that
knowledge in a form it can search?

Every source below was opened or searched on 2026-12-17. Where a claim could not be checked, the
text says so.

---

## 1. The canon already matches teachings to needs

The suttas do not present one teaching for everyone. They show the Buddha, and senior disciples,
choosing a practice to suit a problem. This "prescription" pattern is the core of the design: a
need points to a text.

| Text | What it prescribes | Why it matters here |
|---|---|---|
| **Ud 4.1 / AN 9.3, Meghiya** | Four practices for four problems: the body's unattractiveness to abandon lust, goodwill to abandon ill will, mindfulness of breathing to cut off thinking, perception of impermanence to uproot the conceit "I am". | The clearest canonical "need → practice" table. ([dhammatalks.org](https://dhammatalks.org/suttas/KN/Ud/ud4_1.html), [Access to Insight](https://accesstoinsight.org/tipitaka/kn/ud/ud.4.01.than.html)) |
| **MN 62, Rāhula** | A sequence of meditations given to one student, each for a different purpose (elements, the brahmavihāras, foulness, impermanence, breathing). | One teacher, one student, several tools: the choice depends on what the mind needs. |
| **MN 20** | Five ways to deal with distracting thoughts, to be tried in order. | An ordered "if this fails, try that" structure. |
| **SN 46.51** | What feeds each hindrance, and what starves it. | A direct cause → antidote map for the first slice's theme. |
| **AN 6.13** | The "escapes": goodwill is the escape from ill will, and so on. | Another antidote table. |

The commentarial tradition makes this systematic. **Visuddhimagga III §74–102** matches six
temperaments to suitable meditation subjects from the forty: for example, foulness and
mindfulness of the body for a greedy temperament, and the brahmavihāras for a hating one.
([Visuddhimagga ch. III](https://www.wisdomlib.org/buddhism/book/visuddhimagga-the-pah-of-purification/d/doc1085024.html),
[Kammaṭṭhāna overview](https://en.wikipedia.org/wiki/Kamma%E1%B9%AD%E1%B9%ADh%C4%81na)). The full
table was not verified line by line here; check it against Ñāṇamoli's translation before
encoding it.

**Design consequence:** a fixed list of needs (restlessness, sleepiness, doubt, grief…), each
pointing to recommended suttas, mirrors how the tradition itself works. It is not an invented
taxonomy.

## 2. The tradition also says how to read a text

Choosing the right text is half the work. The other half is reading it the way it was meant.

- **AN 2.25, "a meaning to be inferred".** Some discourses state their meaning fully; for others
  the meaning must be drawn out. Presenting one kind as the other misrepresents the Buddha.
  ([Access to Insight](https://accesstoinsight.org/tipitaka/an/an02/an02.025.than.html))
- **AN 4.42, four ways of answering.** Some questions get a direct answer, some an analytical one
  (defining the terms first), some a counter-question, and some are set aside.
  ([dhammatalks.org](https://www.dhammatalks.org/suttas/AN/AN4_42.html)) Thanissaro Bhikkhu's
  *Skill in Questions* builds a whole reading of the suttas on this, arguing that a teaching makes
  sense only inside the question it answers. ([dhammatalks.org](https://www.dhammatalks.org/books/SkillInQuestions/))
- **The commentaries' four reasons a sutta was taught (suttanikkhepa).** The Buddha's own
  initiative, a listener's disposition, a question, or an incident. Knowing which one applies
  tells you who the text was for. ([Nidānavagga commentary, unofficial translation](https://brazilianmonk.github.io/assets/tipitaka-translations/Nid%C4%81navagga-a%E1%B9%AD%E1%B9%ADhakath%C4%81.html))
- **MN 22, the water-snake simile.** A teaching grasped the wrong way harms you, like a snake
  grabbed by the tail.
- **The Nettipakaraṇa ("The Guide").** A whole manual for commentators on how to interpret
  suttas: sixteen "modes of conveying" (hāras), five methods (nayas) and eighteen root terms.
  ([Wikipedia](https://en.wikipedia.org/wiki/Nettipakarana), [PTS: *The Guide*](https://palitextsociety.org/product/the-guide/))
  Its classification of sutta types was **not verified** in this research; check Ñāṇamoli's
  translation before using it.
- **"Befriending the Suttas"** (Access to Insight, CC BY 4.0, author anonymous). Practical reading
  advice: note the setting; ask who starts the teaching, who teaches and to whom; don't skip the
  repetitions; read widely, because no single sutta contains everything. It suggests starting
  points (AN 5.57, MN 61, SN 56.11, SN 22.59, SN 35.28, MN 118, DN 22, Snp 1.8, DN 31).
  ([Access to Insight](https://accesstoinsight.org/befriending.html))

**Design consequence:** each sutta card carries "how to read it" fields: occasion, audience,
explicit or inferred meaning, and attributed reading notes. These come *with* the text, rather
than being left to the answering model to guess.

## 3. When *not* to use a text

**SN 54.9, at Vesālī.** The Buddha taught foulness meditation and went into seclusion. Monks who
took it up became repelled by their own bodies, and many took their own lives. On his return he
taught mindfulness of breathing as "peaceful and exquisite".
([Access to Insight](https://accesstoinsight.org/tipitaka/sn/sn54/sn54.009.than.html); the
background story is in the Vinaya, Vin III 68–70.)

**Design consequence:** the right text for one person can be harmful for another. Every card has
a `cautions` field, and the map has a `caution` role. A question that looks like a crisis must
route to care, never to body-disgust or death contemplations. This matches the crisis rows
planned in the rumination plan's `behavior_v1`.

## 4. Maps people have already made, and whether we may use them

Several human-made indexes already map topics to suttas. Their licences decide what this project
may do with them, because the project plans a free public deployment.

| Source | What it gives | Licence or terms | Decision |
|---|---|---|---|
| **SuttaCentral** blurbs and parallels ([bilara-data](https://github.com/suttacentral/bilara-data), [parallels](https://github.com/suttacentral/suttacentral/wiki/Parallels-information)) | A human-written one-line summary of most suttas; parallels across collections | Translations and blurbs CC0; parallels are reference data | **Use. The free base layer for every card** |
| **Access to Insight** ([subject index](https://accesstoinsight.org/index-subject.html), [study guides](https://accesstoinsight.org/lib/study/index.html), Befriending the Suttas) | Topic → suttas; reading advice | CC BY 4.0 (check each page) | Use, with attribution |
| **dhammatalks.org** (Thanissaro Bhikkhu) | Study guides, *The Wings to Awakening*, *Skill in Questions*, recorded Q&A | CC BY-NC 4.0 | Usable for a non-commercial project, but **held out for the eval** (see §6) |
| **Nyanaponika Thera, *The Five Mental Hindrances and Their Conquest*** (Wheel 26) ([Access to Insight](https://accesstoinsight.org/lib/authors/nyanaponika/wheel026.html)) | Canonical and commentarial texts on each hindrance and its antidote | © Buddhist Publication Society, "for free distribution"; no clear licence | Store **references only**: need → sutta pairs and our own one-line notes, with attribution and a link |
| **Ajahn Thiradhammo, *Working with the Five Hindrances*** (Abhayagiri) | A practical guide to the hindrances | Free distribution; licence not checked | References only, as above |
| **Bhikkhu Bodhi, *In the Buddha's Words*** ([Wisdom](https://wisdomexperience.org/book/buddhas-words)); his thematic guide to the AN ([readingfaithfully.org](https://readingfaithfully.org/?p=1083)) | Ten themes, each with chosen suttas and introductions | Copyrighted book | A reference for the human curator only; don't ingest it |
| **Comprehensive Index of Pāli Suttas** ([index.readingfaithfully.org](https://index.readingfaithfully.org)) | An exhaustive index of topics, similes, names and titles | All rights reserved; "the use of this index for training, developing, testing, or improving any artificial intelligence system … is strictly prohibited" | **Excluded.** Do not use it in any part of this project, including evals |
| **Ajahn Pasanno Question and Story Archive** ([Abhayagiri](https://www.abhayagiri.org/questions/about/Introduction.html)) | About a hundred events of Q&A, tagged by topic, with SuttaCentral links | Teachings © Abhayagiri, non-commercial and unmodified; tag hierarchy CC BY-NC 4.0; site code CC0. Its licence page asks people not to build AI versions of Ajahn Pasanno | **Only with written permission** (questionsandstories@abhayagiri.org) |
| Sutta Friends [topics index](https://suttafriends.org/sutta-topics-index/), Digital Pāḷi Dictionary [sutta info](https://digitalpalidictionary.github.io/features/sutta_info) | Topic and metadata indexes | Not checked | Check before use |

## 5. What AI research says about this shape

No published knowledge graph of the Pali canon built for retrieval turned up. The closest
Buddhist-studies tool, [Dharmamitra](https://dharmamitra.github.io/dharmamitra-guides/), is about
translation and cross-language search, and its own guide warns that results are "a wide net".

General retrieval research supports **route first, then read**:

- **RDR2** (Findings of EMNLP 2025, [arXiv 2510.04293](https://arxiv.org/html/2510.04293)): an LLM
  router moves through document structure, then picks passages, like a person skimming a book's
  contents before reading.
- **LATTICE** ([arXiv 2510.13217](https://arxiv.org/html/2510.13217v1)): organises a collection into
  a tree offline, then has an LLM walk the tree at query time.
- **Keep text attached to graph nodes** ([arXiv 2511.05991](https://arxiv.org/html/2511.05991v1)):
  graphs that include text chunks beat graphs of entities and relations alone. Sutta cards
  therefore point to their chunks.
- **HippoRAG 2** ([arXiv 2502.14802](https://arxiv.org/html/2502.14802)) and Microsoft GraphRAG:
  heavier graph methods built for multi-hop questions. Defer them until the simple design shows a
  gap that needs them.
- A cheaper alternative to LLM-built graphs ([arXiv 2507.03226](https://arxiv.org/html/2507.03226v2)):
  a dependency-parsing pipeline reached 94% of an LLM-built graph's performance. This matters only
  if a full concept graph is ever built.

## 6. Two risks the research surfaced

**Grading the map on its own homework.** If the same source both builds the map and supplies the
eval's right answers, the eval measures agreement with itself. That includes the curator's own
picks. So every source sits on exactly one side, map or eval, and the build checks it. Thanissaro
Bhikkhu's material (dhammatalks.org, and later the teacher Q&A audio) is the eval side for the
first slice.

**Flattening disagreement.** Teachers read the suttas differently: how deep jhāna is, whether
not-self is a strategy or a doctrine, how to read dependent origination. The map stores every
"use when" and reading note with its source, and keeps disagreeing views side by side.

## 7. Evidence from this repo

These are the measurements that make the idea worth testing:

1. **The corpus does not form topic clusters.** 76–100% of chunks stay unassigned by HDBSCAN, and
   64% of every embedding is one shared direction (embedding atlas, 2026-08 and 2026-11).
2. **Keyword search gives up on conversational questions.** "how do I deal with restlessness while
   meditating" matched 0 chunks with all words required, and 1,031 with any word (2026-12-11).
3. **Real structure is in repeated formulas.** 45% of chunks belong to near-duplicate
   "pericope" families (703 families). These give cheap, trustworthy `same_formula` links.
