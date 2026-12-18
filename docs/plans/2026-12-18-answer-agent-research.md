# Research notes for the meditation answer agent

**18 December 2026** · [Read the architecture proposal](2026-12-18-answer-agent-design.md)

**Main finding.** A meditation answer can fail in three different ways even when the search finds the right discourse. It can miss the person’s question, misstate what a passage says, or offer an ill-fitting practice. This review looks for evidence about each problem separately. It combines project data, papers, public system descriptions and talks. It is a targeted review. No new benchmark or clinical study was run.

## What our own examples reveal

The [recorded retrieval run](../../data/evals/results/e9e7595-20260715T201935.json) scored 21 questions on a [frozen set of 20 documents and 124 chunks](../RETRIEVAL_EVALS.md). Hybrid search combines keyword and semantic rankings. Its average reciprocal rank for the first relevant result was 0.557, compared with 0.521 for semantic search alone. Both found a labeled result in the top five on the same 18 questions.

| Wording in that run | Hybrid hits in the first five | Mean reciprocal rank |
|---|---:|---:|
| Canonical | 9 of 9 | 0.759 |
| Everyday | 9 of 12 | 0.406 |

All three misses were synthetic practice questions. The [dataset](../../data/evals/retrieval_v1.jsonl) gives each one a single accepted passage.

| Row | Subject | What to investigate |
|---|---|---|
| syn_005 | Bringing teachings into daily life | Could several teachings answer such a broad question? |
| syn_049 | Letting go of anger and jealousy | Could different passages help with the two feelings? |
| syn_063 | Anxiety about desires and beliefs | Did the search miss relevant vocabulary, or does the reference overstate what the passage promises? |

These results suggest two competing explanations. The retriever may struggle with everyday language, and the labels may reject other valid answers. Have reviewers assess alternative passages before attributing every miss to retrieval. The [handwritten questions](../../data/evals/manual_seed.jsonl) about restlessness and mindfulness of breathing were absent from the scored rows. They make good design exercises precisely because the score says nothing about them.

The [corpus explorer study](2026-11-19-corpus-explorer-design.md) also reports repeated passage families and weak topical clusters in its earlier sample. Test whether grouping stock repetitions frees space for useful context. Avoid assuming those clusters reveal the right theme for a person.

## Systems worth studying

| System and evidence | What it demonstrates | What to borrow and where to be cautious |
|---|---|---|
| [Dhamma.Gift](https://dhamma.gift/docs/tech/mcp/) · product documentation | Literal and ID search, definitions ranked ahead of mentions, similes, segment links and edition comparison | Ask whether the request is for a term, a story or an exact line. Its documentation establishes capabilities, with no comparative accuracy claim here. |
| [pali-rag](https://github.com/jjberry/pali-rag) · public project | Dictionary glosses for Pāli terms, search over titles and bodies, follow-up rewriting, separate secondary sources | A terse repeated passage may have a distinctive title. Test title matches on remembered teachings and keep the person’s original terms. Make an independent source-use decision. |
| [Sahaya](https://buddhistcompanion.com/about) · reader | Separate layers for a translation, modern paraphrase and practice guidance | Make the boundaries legible in one natural answer. Its translations are described as experimental and AI-assisted. |
| [SabaiJai](https://sc01.tci-thaijo.org/index.php/tureview/article/view/241008) · Thai design study | Combines structured guidance and free conversation with input from Buddhist scholars and mental health professionals | Consider a reviewed set of practices. The user population and program differ from this assistant, so effectiveness here remains open. |
| [OpenScholar](https://www.nature.com/articles/s41586-025-10072-4) · Nature, 2026 · [method, §2.2](https://arxiv.org/html/2411.14199v1#S2.SS2) | Retrieves from 45 million open papers, reranks, drafts, then writes up to three critiques of the draft. A critique that names an omission can trigger a specific search. A last pass checks that claims carry citations. Experts preferred its answers to expert-written ones 51% of the time, or 70% with GPT-4o as its writer, against 32% for GPT-4o alone. | Identify the missing claim before spending another search. Our proposal checks essential needs before drafting so optional embellishments cannot drive the loop. Its ablations inform the notes below on reranking, citation checks, revision and scoring. Its trained retriever and paper store serve long literature reviews. An 8B model trained on the pipeline’s filtered answers beat an untrained 8B in the same pipeline, an option worth revisiting only once answers are good. |
| [Ai2 Scholar QA](https://arxiv.org/abs/2504.10861) · ACL 2025 system demo | Extracts exact quotes from each source, outlines sections, assigns quotes to them, then writes and displays one section at a time | Recording support per request before writing follows the same idea. Limited to its quotes, it discussed them instead of answering when retrieval was weak. The authors let it write from model memory, labeled as such. Here, state the gap instead. Its answers average about 2,400 words at $0.50 each. |
| [Anthropic Research](https://www.anthropic.com/research/multi-agent-research-system) · production report | Parallel agents helped with broad independent investigations. Shared context and tight dependencies made coordination harder. | A survey across collections could benefit. Ordinary conversation needs one consistent understanding of the person. Cost and accuracy findings are specific to their system. |

**The architectural choice.** A single search and writer remains a useful baseline for clear lookups. A [routed workflow](https://www.anthropic.com/research/building-effective-agents) gives the assistant discretion where uncertainty matters. Reserve several autonomous researchers for genuinely independent investigations. For example, comparing two named texts requires coverage of two sources, which two directed lookups can already provide.

## Where the retrieval research agrees and disagrees

### Preserve intent through rewrites

[CONQRR](https://aclanthology.org/2022.emnlp-main.679/) treats conversational rewriting as a retrieval task. Its practical lesson is to evaluate whether “the second one” resolves to a useful passage. [Weller et al.](https://aclanthology.org/2024.findings-eacl.134/) found that generated expansions could hurt stronger retrievers. Preserve a plain-language search and make variants compete. Check whether the rewrite changed the user’s meaning, especially negation, chosen tradition and named edition.

### Split independent questions, keep joint constraints together

[Question Decomposition for RAG](https://aclanthology.org/2025.acl-srw.32/) reports gains from retrieving per subquestion and reranking on multi-hop tasks. [Yin et al.](https://aclanthology.org/2026.findings-emnlp.1644/) found that splitting a query too early could dilute its meaning in multi-condition retrieval, while checking the conditions at reranking helped. The tasks differ.

- “Compare the use of mindfulness in MN 10 and MN 118” needs evidence from both texts. Search separately and compare on a shared question.
- “Which discourse links breathing with all four establishments?” needs the relationship in one source. Preserve the whole question. [MN 118](https://www.dhammatalks.org/suttas/MN/MN118.html) explicitly makes those connections.
- “Who gives the advice about tuning the strings, and where else does that teacher use fire to discuss effort?” requires the first identification to guide the second search. [IRCoT](https://aclanthology.org/2023.acl-long.557/) studies interleaving retrieval with intermediate findings. A factual bridge still needs verification.

[Adaptive-RAG](https://aclanthology.org/2024.naacl-long.389/) supports varying search effort by question complexity. The additional choice here is source authority. Even a simple exact quotation requires consulting the text.

### Choose new methods by the failure they address

| Observed failure | Method worth testing | Where it falls short |
|---|---|---|
| The right passage appears too far down | Rerank the best keyword and semantic matches against the full question. [BEIR](https://arxiv.org/abs/2104.08663) found strong cross-domain performance for reranking and late interaction, at higher cost. In OpenScholar, removing the reranker lowered correctness and citation accuracy more than removing its feedback or its final citation check. | Reordering cannot recover evidence that never entered the candidate set. On science questions, [Scholar QA](https://arxiv.org/abs/2504.10861) found eight rerankers within 0.021 of each other on a 0-to-1 ranking score (nDCG@10). mxbai-rerank-large-v1 scored 0.927 and bge-reranker-v2-m3 0.913. Only this corpus’s questions can choose between them. |
| A retrieved line starts mid-dialogue or omits a condition | Retrieve a precise match and read surrounding lines. Compare adding verified title, speaker and context during search, inspired by [Contextual Retrieval](https://www.anthropic.com/research/contextual-retrieval). | A generated description can misidentify the speaker. Keep it out of the quoted source. |
| Ordinary wording still misses the right topic | Test dictionary expansion first. [HyDE](https://aclanthology.org/2023.acl-long.99/) uses an imagined answer to find similar real documents. | Its imagined passage can be false. Never cite it or use it to verify a quotation. |
| A broad survey repeatedly misses whole themes | Compare explicit cross-references and a thematic index with [GraphRAG](https://arxiv.org/abs/2404.16130), which targets collection-wide summaries. | Theme summaries guide reading. They can hide disagreements, and a ranked sample cannot establish frequency across the canon. |

**Two limits to test from OpenScholar.** It keeps at most three passages from any one paper after reranking, so one long source cannot crowd out the rest. A cap can also drop a second passage the answer needs, so collapse stock repetitions first and measure the cap on the same questions. With an untrained 8B model, its answers improved from five passages to ten and declined beyond ten, in both correctness and citation accuracy. 70B models coped with more. If a small model assesses the evidence, start with a short list and find this corpus’s limit.

Keep primary texts available for inspection. [SuttaCentral’s comparison methodology](https://suttacentral.net/methodology?lang=en) makes an important distinction between full and partial parallels. A parallel can reveal a difference that matters to the answer. It should not be counted as a second vote by default.

## Answer quality needs more than relevance

**Did we get enough evidence?** [Xie et al.](https://aclanthology.org/2025.naacl-long.301/) distinguish core questions from background and follow-ups. [Joren et al.](https://arxiv.org/abs/2411.06037) examine whether retrieved context actually suffices for an answer. Together these suggest two checks for every essential request. Did we find adequate support? Did we use that support correctly? “A talk about effort” and “a ten-minute guided practice” need different proof even if the title looks perfect.

**Can the reader verify the claim?** [ALCE](https://aclanthology.org/2023.emnlp-main.398/) distinguishes whether claims are supported and whether each citation contributes. [Wallat et al.](https://arxiv.org/abs/2412.18004) show that citations can fit a claim even when the model did not rely on the source. Try removing the passage, changing the translation or replacing it with a similar passage from a different speaker. Expect the quote, location or attribution to follow the source. A paraphrase supported by both translations can stay. The [Soṇa discourse](https://www.dhammatalks.org/suttas/AN/AN6_55.html) and a [modern retelling](https://www.dhammatalks.org/audio/evening/2025/250827-tuning-your-lute.html) make a useful pair for testing attribution.

In OpenScholar, skipping the final citation check lowered both citation accuracy and correctness. Without retrieval, GPT-4o fabricated citations 78–90% of the time. That final check inserts a missing citation after writing. Our proposal narrows or removes the claim instead, because a citation added late can point to a passage that fits only loosely. The paper did not test that risk.

**When does revising stop helping?** OpenScholar compared each first draft with its final version when filtering training data, using the same 70B model as judge. The first draft won about 20% of the time, because later rounds over-edited or repeated material. Its feedback step still helped overall: removing it lowered scores, more for GPT-4o than for the trained 8B model. Allow one revision and keep the earlier draft when the revision fails more checks. Test zero and one revision the way the design tests follow-up searches.

**Does the response fit the moment?** [ESConv](https://aclanthology.org/2021.acl-long.269/) distinguishes exploration, comfort and action. [Sharma et al.](https://aclanthology.org/2020.emnlp-main.425/) separate emotional reaction, interpretation and exploration. These offer a vocabulary for reviewing whether an answer acknowledges the actual difficulty and whether advice was wanted. They do not establish clinical benefit or mandate a fixed order.

**When should practice advice stop?** [Lindahl and colleagues](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2020.01905/full) document how practitioners and teachers weigh distress, control, duration and effects on everyday life. [NCCIH](https://www.nccih.nih.gov/health/meditation-and-mindfulness-effectiveness-and-safety) highlights gaps in safety research and cautions against delaying care. These sources support a conservative boundary for an assistant. They offer no basis for certifying a person’s spiritual progress.

**How should a whole answer be scored?** OpenScholar’s main correctness score counts how many expert-written rubric items an answer satisfies. Human experts and an open judge model, Prometheus v2, rated relevance, coverage and organization on the same five-point rubrics. Its authors name two weaknesses. Rubric writers often asked for extras such as background, and models tend to supply them, which can inflate scores. Sentence-level citation scoring can be too strict when the support sits in a neighboring sentence. Write the must-have points for each test question before reading any answers, and report length separately.

**Are we getting better by answering fewer people?** [Peng’s 2026 study, public abstract](https://link.springer.com/article/10.1007/s12652-026-05147-7) describes five monastics assessing seven configurations on 308 questions in a Chinese Humanistic Buddhism setting. Ratings for accepted answers and the proportion withheld varied together. Report both the quality of answers given and the proportion of answerable requests left unanswered. Local practitioners and text specialists should define what counts as a good answer for this corpus.

## Talks and listening guide

| Resource | Where to focus | Question to bring back |
|---|---|---|
| [Jerry Liu, Building Production-Ready RAG Applications](https://ai.engineer/talks/TRjq7t2Ms5I-production-ready-rag) · AI Engineer 2023 | Around 6:29 on retrieval evaluation and 11:51 on expanding a small match to a larger passage | Would the speaker or qualification be visible if we read only the matched line? |
| [Douwe Kiela, Specialized RAG Agents](https://ai.engineer/talks/kPL-6-9MVyA-production-rag-agents) · AI Engineer 2025 | Around 13:24 on diagnosing production failures | Could we tell a bad search from a good passage used badly? |
| [Sebastian Nehrdich, MITRASearch](https://sebastian-nehrdich.github.io/talks/2025-03-13-ceal) · 2025 talk abstract | How scholars discover parallel passages across languages and scripts | When should a comparison preserve a difference in wording? |
| [Willoughby Britton, When Meditation Causes Harm](https://podcast.mindandlife.org/willoughby-britton/) · Mind & Life interview | How context changes the significance of an experience | What would make suggesting another meditation inappropriate? |

The time marks use the organizers’ chapter listings. The talks provide design context. The project’s own questions and independently reviewed answers should decide which techniques earn a place.
