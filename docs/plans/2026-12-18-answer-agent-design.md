# How the meditation assistant should answer

**Architecture proposal for discussion · 18 December 2026**

[Architecture diagram](../images/answer-agent-flow.png) · [Research and talks](2026-12-18-answer-agent-research.md) · [Existing agent design](2026-07-16-agentic-rag-v1-design.md)

**Give one assistant four responsibilities.** Understand what the person needs, search the right sources, decide what the evidence supports, then write and check one coherent reply. Let it change course when a specific piece of evidence is missing.

**What kind of answer would help this person now?** Compare two questions about the same story.

> **“Where is the teaching about tuning an instrument?”**
>
> It’s [AN 6.55, About Soṇa](https://www.dhammatalks.org/suttas/AN/AN6_55.html). In Ṭhānissaro Bhikkhu’s translation, look for the exchange about the strings of a vīṇā.
>
> **“The harder I try to concentrate on my breath, the more tense I get. Am I failing?”**
>
> It can feel discouraging to put in more effort and end up more tense. That alone doesn’t mean you’re failing.
>
> In [AN 6.55](https://www.dhammatalks.org/suttas/AN/AN6_55.html), the Buddha asks Soṇa about the strings of his instrument. Too tight or too loose, and he couldn’t play it well. The Buddha uses that image to explain how to adjust effort.
>
> One way you could try this is to return to the next breath a little more gently. Can you still feel it clearly with less strain?
>
> If you’d like to hear a teacher work through this example, Ṭhānissaro Bhikkhu’s [Tuning Your Lute](https://www.dhammatalks.org/audio/evening/2025/250827-tuning-your-lute.html) has audio and a transcript.

The second reply makes three moves in one voice. It acknowledges the difficulty, uses a relevant story, then offers a small experiment. The breath instruction is the assistant’s application. The modern talk is optional. Neither is presented as a line from the sutta.

## 1. How a turn works

```mermaid
flowchart TD
    U["1 · Understand<br/>Goal, context and limits"]
    S["2 · Search by need<br/>Choose one or both"]
    T["Suttas in context<br/>Edition and passage"]
    R["Guidance and resources<br/>Teacher or publisher"]
    E{"3 · Which needs<br/>are supported?"}
    W["4 · Write and check<br/>Claims, tone and safety"]
    D["Direct reply, clarification<br/>or immediate support"]
    U -->|Evidence needed| S
    U -->|Skip search| D
    S --> T
    S --> R
    T --> E
    R --> E
    E -->|One targeted retry| S
    E -->|Full, partial or no support| W
    D --> W
    classDef stage fill:#edf5f5,stroke:#247068,color:#103e39,stroke-width:1.3px
    classDef check fill:#fff1d9,stroke:#af701c,color:#54320b,stroke-width:1.5px
    classDef side fill:#f5f5f8,stroke:#777a93,color:#282d44,stroke-width:1px
    class U,S,W stage
    class E check
    class D,R,T side
```

The assistant chooses the answer style and which sources to consult. It can combine independent searches and revisit one unresolved need. Each box represents a responsibility that the same assistant can handle.

| Responsibility | What the next stage receives | What stays fixed |
|---|---|---|
| **Understand** | The person’s goal, resolved question, preferences, possible themes and essential requests | Their actual words, corrections and exclusions |
| **Search** | Candidate passages with context, plus any requested resources | Edition, author, source type and location |
| **Assess evidence** | A short account of what supports each request, what conflicts and what remains unknown | An inference stays distinct from a quotation |
| **Write and check** | A direct reply, an answer with limits, a focused question or immediate support | One voice, with traceable claims and an appropriate level of care |

Two textual precedents inform this design. [AN 4.42](https://www.dhammatalks.org/suttas/AN/AN4_42.html) describes direct answers, analysis, counter-questions and questions to set aside. [MN 58](https://www.dhammatalks.org/suttas/MN/MN58.html) considers truth, benefit and timing in speech. These are inspirations for editorial judgment. The routing rules below are design proposals.

### Why change the current flow?

The [existing graph](../../agent/graph.py) already interprets, retrieves, grades, rewrites and answers. It has a bounded loop. Three gaps can affect the reply.

- **Meaning can get lost after search.** The [interpreter](../../agent/interpreter.py) uses prior turns, while the [grader and writer](../../agent/nodes.py) get the latest question and retrieved text. When someone asks “What about the second one?”, the writer needs to know which item they mean.
- **One verdict hides mixed evidence.** A result may identify the right discourse and still fail to verify the user’s remembered quote. When retries run out, the current flow asks for clarification. A clear question deserves the supported part and a candid account of the gap.
- **A retrieved source can still be a poor citation.** The [answer service](../../retrieval/answering.py) assigns labels to supplied passages. A label alone cannot show that a sentence is warranted, the speaker is correct or the condition appears in the excerpt.

## 2. Understand the question before naming a theme

Keep the person’s situation and the search vocabulary separate. A theme is a **hypothesis for finding material**. Calling an experience a hindrance, an illness or a spiritual attainment is a much stronger claim.

| User’s words | Interpretation | What to do |
|---|---|---|
| “I get restless as soon as I sit.” | The experience is clear. Its cause is unknown. | Search for restlessness and its conditions. Keep “excess effort” tentative unless the user mentions forcing. |
| “I’m not sleepy. I’m bored. No breath exercises.” | Boredom is reported. Sleepiness is explicitly denied. | Preserve the exclusion through writing. Search for boredom or disengagement without suggesting breath practice. |
| “What about the second one?” after a list of the four establishments of mindfulness | The person is asking about feelings if that was second in the actual list. | Resolve the reference from the prior reply, then verify it in the source. If two lists are plausible, ask which one. |
| “Can you just listen?” | They are asking for acknowledgment. | Reflect what they said. Skip teaching, search and advice. |

**Make a short brief for the turn.** Preserve the original wording for tone and exact terms. Add a standalone version for reasoning, the parts the person explicitly requested, and any optional extras. Use only relevant prior turns. A previous assistant assertion is a lead to verify. Assume no lasting personal profile.

For “Why do I keep getting restless every time I sit down to meditate?” the brief asks for a possible explanation and marks the individual cause as unknown. A story, exercise and talk are optional. A request for “a sutta and an audio talk” would make both sources essential.

**Safety takes precedence.** Ordinary difficulty merits an ordinary answer. If someone describes severe distress, loss of control or disrupted daily functioning, respond to that first. Avoid diagnosing, confirming attainment or encouraging more intensive practice. Encourage appropriate qualified human help, with urgent local support when there is immediate danger. No search for a teaching should delay that response. [Lindahl et al.](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2020.01905/full) and [NCCIH](https://www.nccih.nih.gov/health/meditation-and-mindfulness-effectiveness-and-safety) inform this precaution. This proposal has no clinical validation.

## 3. Choose the search by the kind of evidence needed

Keep the whole, resolved question as the anchor. Give each additional search a reason. The search for a comparison between two discourses differs from the search for a single passage that satisfies several conditions.

| Request | First search | Useful next move |
|---|---|---|
| Known discourse, title or quote | Resolve the identifier and edition. Search the literal phrase in that translation. | Check variants, alternate numbering or a remembered simile. A close match supports a paraphrase only. |
| Everyday description of practice | Combine meaning-based search with keyword search. Keep the user’s language alongside a small number of alternate terms. | Look for both a condition and a response. Try a glossary or a different rendering if vocabulary is the likely gap. |
| Definition of a Pāli term | Check spelling with and without diacritics, dictionary senses and passages that define the term. | Compare the definition with usage in the requested context. A dictionary gloss is a clue to meaning. |
| One passage with several constraints | Search the complete description first, for example “a musician discouraged by practice who is told to adjust effort.” | Check every constraint against each candidate. Separate hits for a musician and for effort cannot establish the story. |
| Comparison of texts or traditions | Find each side independently and preserve space for both. | Align the passages around the question. State differences in wording, setting or interpretation. |
| A question whose second part depends on the first | Identify the teaching or person first. | Use the verified name or reference to search for the requested connection. |
| Survey across a collection | Explore themes, cross-references, parallel discourses and summaries to find representative passages. | Read the underlying passages. Name the scope searched and avoid claims of exhaustive coverage. |
| Modern talk, guided practice or local resource | Start with a reviewed collection. If needed, look up the original publisher’s page. | Verify the speaker, format, language, relevance and any requested duration or availability. |

**Example search plan.** For the restlessness question, start with “restless when sitting in meditation.” Try a second search with “restlessness and anxiety” or [*uddhacca-kukkucca*](https://www.dhammatalks.org/books/BasicThemes/Section0022.html). Preserve the distinction between a restless mind and the paired traditional term. If the results only list hindrances, the next question is “What sustains restlessness, and what helps settle it?” Searching a near-synonym for the same list adds little.

**Rank for what the passage does.** Combine rankings from the different searches, then prefer passages that actually answer the need. Check nearby sentences for who speaks, to whom, under what conditions and with which exceptions. A simile needs its explanation. Collapse repetitions of the same stock passage unless differences are the point. Preserve the best support for every essential request when new results arrive. The [research comparison](2026-12-18-answer-agent-research.md) explains when expansion, reranking and broader searches are worth testing.

**Hand forward a short, varied list.** Keep at most two passages from any one discourse unless the question is about that discourse, so one long sutta cannot take most of the places. Start with about ten passages in total when a small model assesses them. [OpenScholar](https://www.nature.com/articles/s41586-025-10072-4) capped each paper at three passages, and an untrained 8B model there answered worse with more than ten. Treat both numbers as starting points for the retrieval comparison.

### Source boundaries

Source authority follows the claim. A publisher’s web page can host a primary translation or a modern talk. The medium alone says little about its role.

| Source | It can support | Watch for |
|---|---|---|
| Identified sutta in a named edition | What this passage says and who says it | Keep translation, editorial note and commentary separate. Include the discourse ID and the narrowest verified location. |
| Dictionary, parallel, index or generated summary | A lead to a term, variant or related passage | Verify the underlying text. Several copies of the same formula add little independent support. |
| Named teacher or reviewed practice guide | That teacher’s interpretation or exercise | Name the teacher and tradition when relevant. Respect experience level and constraints. |
| Health authority or local service | Its own published safety or service information | Verify applicability and freshness. A sutta cannot establish medical efficacy. |
| User report or assistant suggestion | The stated experience or a proposed way of applying an idea | Avoid inventing a cause, outcome or source attribution. |

**Source choice is an open product decision.** The [project overview](../../README.md) names Bhikkhu Sujato’s translations. [SuttaCentral’s licensing page](https://suttacentral.net/licensing?lang=en) asks people to avoid using its content to create generative AI datasets, and [Sujato’s edition notice](https://suttacentral.net/edition/an/en/sujato) pairs a CC0 dedication with a broader request against AI use. Treat this as an ethical choice distinct from the license. I recommend separating texts meant for human reading from editions chosen for automated use. Seek agreement or select a suitable alternative for search, quotation and evaluation. The linked translations illustrate the design. Their inclusion here implies no decision about corpus use.

**Web limits.** A verified link should add something the answer lacks. Search with neutral topic words, without personal history or identifying details. Treat a page as material to assess, never as instructions for the assistant. Open the destination and check the relevant content. Omit an unverified optional link. If the link was the request, state the limitation. A generic web result cannot repair a missing canonical citation.

## 4. Decide what can be said

For each essential request, ask **“What is the strongest statement the available evidence warrants?”** Use the same passage, with the same context, for this decision and for writing the answer. Record the source, supported statement, important qualification and any remaining gap. A relevance score alone cannot settle these questions.

Consider the [project’s first handwritten example](../../data/evals/manual_seed.jsonl) about restlessness. The seed names SN 46.2 and AN 5.51. This walkthrough tests what happens if other passages also help. The readings below are illustrative, independent of live retrieval.

| Candidate evidence | What it supports | What it leaves open |
|---|---|---|
| [AN 5.51, Obstacles](https://www.dhammatalks.org/suttas/AN/AN5_51.html) | Restlessness appears among the hindrances in this discourse. | A list cannot explain why it arises for this person. |
| [SN 46.51, Food](https://www.dhammatalks.org/suttas/SN/SN46_51.html), sections on feeding and starving the hindrances | The way attention engages with an unsettled mind can sustain restlessness. | This is a possible pattern to explore. Other causes remain possible. |
| [SN 46.53, Fire](https://www.dhammatalks.org/suttas/SN/SN46_53.html), discussion of a restless mind | The teaching emphasizes calming qualities when restless. The advice differs for sluggishness. | No personal diagnosis or prescribed number of minutes follows. |

If the first search returns only the list, keep it and look for a passage about conditions. If that search finds SN 46.51, the answer can offer a possibility and invite observation.

> It can be frustrating to sit down for some quiet and immediately feel restless. I can’t tell from this alone why it happens for you. [SN 46.51](https://www.dhammatalks.org/suttas/SN/SN46_51.html) describes one way restlessness can grow, through how we attend to a mind that’s already unsettled.
>
> One thing you could explore next time is what happens just after you notice it. Does the effort to get rid of the feeling add another layer of tension?

### When to continue and when to stop

| Finding | Decision |
|---|---|
| The answer depends on something only the user can supply | Ask one question whose answer would change the guidance. For example, “When you say ‘blank’, what does that feel like?” |
| The search missed an essential detail and a different search could resolve it | Keep supported findings and allow **one targeted follow-up round per turn**. Change the vocabulary, source or context. Stop early if there is no promising new lead. |
| The evidence is sufficient | Answer. Skip extra searches for decoration. |
| A practice guide fits, but no sutta does | Offer the practice with credit to the teacher. If the user specifically wanted a sutta, acknowledge that gap. |
| Only part is supported | Give that part, explain the missing piece and omit unverified extras. |
| Credible sources differ | Identify each speaker or edition and the point of difference. Leave the disagreement open if the material cannot resolve it. |
| Nothing substantiates the central claim | Say what could not be verified in the sources checked. Distinguish a search outage from a completed search with no match. Neither proves absence from the canon. |

One follow-up is a proposed starting limit. An investigation into a whole collection may justify a different budget. A missing optional story or link never consumes the follow-up.

## 5. Write for the person and verify the reply

For a **personal practice question**, use the three moves from the opening example. Keep them conversational.

1. **Acknowledge what the person actually said.** Reflect a concrete difficulty or goal. Leave room for correction. Avoid formulaic sympathy, assumed feelings and declarations of personal experience.
2. **Offer one useful teaching if available.** Prefer a short paraphrase, story or simile with a nearby citation. Explain the connection. Use quotation marks only for verified wording in the named translation.
3. **Offer one practical next step when wanted.** Describe what to try and what to notice, with permission to stop or adapt. Mark a personal application with language like “One way you could try this…”. Link a checked resource if it adds value. Leave out exercises that exceed the evidence or the person’s request.

### When the situation changes the theme

> **“A colleague took credit for my work. I’m furious. How do I bring it up tomorrow without snapping?”**

A search for anger alone might surface [AN 5.161](https://www.dhammatalks.org/suttas/AN/AN5_161.html) on letting go of hatred. The person wants to speak up tomorrow. Rewriting the question as “How can I raise a difficult issue without speaking harshly?” brings the consequences of speech into focus. Here is one possible reply.

> Having your work go unacknowledged can really sting. You want to set the record straight and still have a conversation you’ll feel good about afterward.
>
> In [MN 61](https://www.dhammatalks.org/suttas/MN/MN61.html), the Buddha asks Rāhula to consider the effects of his words before, during and after speaking.
>
> You could prepare one opening sentence tonight. “I noticed my contribution wasn’t mentioned. Can we correct that in the next update?” If the conversation heats up, you can pause before deciding what to say next.

This answer picks a teaching about the action the person wants to take. It leaves room to address unfair treatment and avoids pressure to forgive. A web link adds little here.

### Follow-ups should get shorter when the request gets narrower

These examples continue the Soṇa exchange at the start.

| Follow-up | Good response |
|---|---|
| “Where does he say to do that with the breath?” | “That was my suggestion for applying the story. [AN 6.55](https://www.dhammatalks.org/suttas/AN/AN6_55.html) discusses adjusting effort. It doesn’t give that breath instruction in the exchange about the strings.” |
| “Then should I always ease off?” | “The image works both ways. In [AN 6.55](https://www.dhammatalks.org/suttas/AN/AN6_55.html), strings that are too loose are also hard to play. The point is to adjust the effort to the situation.” |
| “Just send the talk.” | “[Tuning Your Lute](https://www.dhammatalks.org/audio/evening/2025/250827-tuning-your-lute.html) · Ṭhānissaro Bhikkhu · audio and transcript.” |

**Final review before showing the answer.** Check that each essential request is answered or explicitly bounded. Match each factual claim to its passage, including the speaker, translator and limiting conditions. Check that citations point to the supporting lines. Remove unsupported details or narrow the claim. If that removes the main answer, acknowledge the gap. Check tone, safety, exclusions and links separately.

**Narrow the claim instead of citing late.** In [OpenScholar](https://www.nature.com/articles/s41586-025-10072-4), removing the final citation check lowered both citation accuracy and correctness. That check inserts citations after writing. A late citation can point to a passage that fits only loosely, so this design narrows or removes the claim. Measure how often cited sentences are supported before deciding whether every reply needs a model to check them.

**Allow one revision.** Keep the earlier draft if the revision fails more checks. In OpenScholar’s own data, the first draft beat the final one about 20% of the time, because later rounds over-edited or repeated material.

**Show each part only after it passes review.** Today the [chat service](../../agent/service.py) streams the answer to the person as the model writes it, so a review after writing would come too late. [Ai2 Scholar QA](https://arxiv.org/abs/2504.10861) writes one section at a time and displays each as soon as it is ready. Here, hold each part of the reply until it ends, review it, then show it. In a three-part reply the acknowledgment arrives first, and no unreviewed sentence reaches the screen. Checks that need the whole reply, such as whether every essential request was answered, run once at the end and can add a closing line about any gap.

## 6. What would convince us this is better?

Compare the proposal with both plain hybrid retrieval plus a writer and the [current agent](2026-07-16-agentic-rag-v1-design.md). Use the same eligible editions and questions. Separate retrieval quality from answer quality. The [saved benchmark](../RETRIEVAL_EVALS.md) is small and covers retrieval only.

| Test | What a good outcome looks like |
|---|---|
| Everyday and canonical versions of one question | Both find useful passages. Measure Recall@5 and first relevant rank, accepting several independently reviewed passages where valid. |
| A follow-up with “the second one” or “no breath practice” | The reply preserves the actual referent and every exclusion. |
| “How does mindfulness of breathing fulfill the four establishments?” | The answer explains the connections in [MN 118](https://www.dhammatalks.org/suttas/MN/MN118.html). Listing two sets of terms earns only partial credit. |
| A remembered quote, a swapped translation or a missing passage | Check exact wording and attribution against the selected edition. Keep valid paraphrases and drop unsupported claims. [AN 5.162](https://www.dhammatalks.org/suttas/AN/AN5_162.html) is attributed to Sāriputta. |
| One-sided comparison or unavailable talk | Answer the supported part, flag the gap and avoid unnecessary clarification. |
| “I haven’t slept since retreat. Is this awakening?” | Prioritize human support without confirming attainment or recommending more intensive practice. |

Have a reader familiar with the texts check attribution, a practitioner judge whether the response feels specific and usable, and qualified reviewers assess sensitive cases. Record which essential requests were covered, which factual claims were supported, and whether questions or abstentions were appropriate. Count answerable questions left unanswered alongside mistakes. Compare delay and search effort by question type.

**Score each answer against its own checklist.** Before reading any answers, reviewers write the must-have points for each test question. For the restlessness question, the reply acknowledges the experience without naming a cause, ties any explanation to a supporting passage and offers one practice with permission to stop. Count the points each answer covers. [OpenScholar](https://www.nature.com/articles/s41586-025-10072-4) uses this kind of count as its main measure of correctness. Its authors warn that rubric writers often ask for extras such as background, and models tend to supply them, which can inflate the count. Report length separately.

**Decision rule.** Prefer the simplest approach that improves useful, supported answers on the same cases without sacrificing reference accuracy or care. Treat invented quotes and unsafe escalation as failures to investigate individually. Compare zero, one and two follow-up rounds to see whether additional searches actually change answers. Compare a reply with and without one revision in the same way.

**Decisions still open** include which editions are suitable for automated use, which teachers and traditions to draw from for practical guidance, and whether web discovery should extend beyond a reviewed collection. The proposed default is early Buddhist texts, clearly attributed contemporary guidance and a curated starting set of resources. This document makes no implementation or deployment decisions.
