# OKF learning-memory model

Use this domain model together with the `document-with-okf` skill and OKF v0.2 specification. The OKF skill governs conformance, provenance, indexing, logging, validation, and visualization; this reference defines learning-specific concepts and fields.

## Bundle layout

Use one bundle per substantial learning goal unless the learner requests a combined curriculum.

```text
learning/<topic-slug>/
├── index.md
├── log.md
├── learner-profile.md
├── language-repertoire.md
├── learning-schedule.md
├── knowledge-map.md
├── goals/
│   └── <goal-slug>.md
├── skills/
│   └── <skill-slug>.md
├── knowledge/
│   └── <concept-slug>.md
├── terminology/
│   └── <term-or-concept-slug>.md
├── sessions/
│   └── <yyyy-mm-dd>-<session-slug>.md
└── reviews/
    └── review-queue.md
```

Create only directories that contain meaningful concepts. Do not create one file per utterance, exercise, or trivial fact.

The root `index.md` may declare the version:

```markdown
---
okf_version: "0.2"
---

# Learning: <topic>

* [Learner profile](learner-profile.md) - Stable preferences and relevant constraints.
* [Language repertoire](language-repertoire.md) - Domain-specific language roles and teaching preferences.
* [Learning schedule](learning-schedule.md) - Confirmed availability, focus windows, cadence, and fallback plan.
* [Knowledge map](knowledge-map.md) - Current capabilities, evidence, uncertainty, and prerequisite links.
* [Goals](goals/) - Active and completed learning outcomes.
* [Skills](skills/) - Prerequisite-linked capability and mastery evidence.
* [Knowledge](knowledge/) - Durable concept understanding, examples, and misconceptions.
* [Terminology](terminology/) - Cross-language terms, senses, examples, and retrieval evidence.
* [Sessions](sessions/) - Compact evidence and decisions from learning sessions.
* [Reviews](reviews/) - Due retrieval practice and scheduling.
```

Regenerate indexes with the OKF tooling instead of maintaining large directory listings manually.

## Shared conventions

Use `generated.by: learning-assistant/0.3.1` for content produced by this version. Preserve earlier actor versions on unchanged historical content. Use a full ISO 8601 datetime in `generated.at`.

Use OKF `status` only for document lifecycle: `draft`, `stable`, or `deprecated`. Use the producer-defined fields below for learning state:

- `learning_status`: `planned`, `active`, `paused`, `achieved`, or `abandoned` on goals.
- `mastery`: `unassessed`, `emerging`, `developing`, `proficient`, or `mastered` on skills and learned concepts.
- `confidence`: `low`, `medium`, or `high` when supported by learner self-report.
- `next_review`: an absolute `YYYY-MM-DD` date.
- `prerequisites`: a list of bundle-relative links to skill concepts.
- `goal`: a bundle-relative link to the governing goal.
- `languages`: a list of BCP 47 language tags relevant to the concept or evidence.
- `language_set_status`: `proposed` or `confirmed` on a language repertoire.
- `schedule_status`: `proposed` or `confirmed` on a learning schedule.

Treat these values as revisable estimates. Put the evidence and reasoning in the body rather than recording unexplained precision.

## Learner Profile

Keep only stable information that improves teaching. Ask explicitly for age or an age range and education or training context, but allow the learner to skip either. Prefer an age range and do not store an exact age without permission. Do not store unnecessary biography or sensitive data, and never treat age or credentials as mastery evidence.

```markdown
---
type: Learner Profile
title: Learner profile
description: Teaching preferences and constraints confirmed for this learning goal.
tags: [learning, profile]
status: stable
generated: { by: learning-assistant/0.3.1, at: <iso-datetime> }
---

# Motivation

<Why this learning goal matters.>

# Prior experience

<Relevant background, clearly separated from assessed evidence.>

# Learning context

- Age context: <confirmed range, exact age with permission, declined, or not provided>
- Education or training: <relevant self-report>
- Work, projects, books, or courses: <relevant self-report>

# Interests and attention

- Interest anchors: <topics, hobbies, problems, or projects useful for examples>
- Engaging formats: <stories, puzzles, visuals, debate, building, debugging, drills, or other>
- Attention supports: <session structure, pacing, breaks, accessibility, or check-ins>
- Avoid: <teaching styles or patterns the learner dislikes>

# Preferences and constraints

- Available time: See [learning schedule](/learning-schedule.md).
- Interaction preferences: <value>
- Language or accessibility needs: <value>

# Confirmation

<What the learner explicitly confirmed and when.>
```

After explicit confirmation, a generic verifier such as `verified: { by: human:learner, at: <iso-datetime> }` may be added. Do not add it merely because the profile was inferred from chat.

## Language Repertoire

Keep language roles domain-specific and self-reported. Do not assign standardized proficiency levels unless they were assessed or provided by the learner.

```markdown
---
type: Language Repertoire
title: Language repertoire
description: Languages, domain roles, and interaction preferences relevant to learning.
tags: [learning, language, multilingual]
status: stable
languages: [<language-tag-a>, <language-tag-b>]
language_set_status: confirmed
generated: { by: learning-assistant/0.3.1, at: <iso-datetime> }
verified: { by: human:learner, at: <iso-datetime> }
---

# Roles

| Language | Roles and domains | Comfortable activities | Desired support |
|---|---|---|---|
| `<tag-a>` | <roles and domains> | <self-report> | <preference> |
| `<tag-b>` | <roles and domains> | <self-report> | <preference> |

# Current learning strategy

- Explanation: <language or adaptive policy>
- Technical terminology: <language policy>
- Cross-language vocabulary: <languages>
- Corrections: <when requested or goal-relevant>
- Transliteration or pronunciation: <preference>

# Interview confirmation

<The confirmed language set, its roles, and the date the learner approved it.>

# Domain notes

<Differences by subject, reading versus production, and any uncertainty.>
```

Create the stable, human-verified form only after the learner confirms it during the interview. A pre-confirmation draft may use `status: draft` and `language_set_status: proposed`, but must not contain human verification. Update this concept only after the learner confirms a changed set or role; do not rewrite it merely because one session used a different language.

## Learning Schedule

Track the learner's realistic cadence and use it to shape methodology and review dates. Do not claim that this concept creates calendar events, reminders, or notifications.

```markdown
---
type: Learning Schedule
title: Learning schedule
description: Confirmed learning windows, focus patterns, cadence, and contingency plan.
tags: [learning, schedule]
status: stable
schedule_status: confirmed
time_zone: <iana-time-zone-or-null>
goal: /goals/<goal-slug>.md
generated: { by: learning-assistant/0.3.1, at: <iso-datetime> }
verified: { by: human:learner, at: <iso-datetime> }
---

# Weekly availability

| Day or trigger | Window | Duration | Typical energy | Best use |
|---|---|---|---|---|
| <day, flexible window, or event-based trigger> | <time or context> | <minutes> | <low/medium/high/self-described> | <new learning/retrieval/project/terminology> |

# Cadence

- Preferred sessions per week: <value>
- Preferred session length: <minutes>
- Minimum viable session: <minutes and useful activity>
- Maximum sustainable weekly load: <value or unknown>

# Constraints and interruptions

- Deadline or target date: <date or none>
- Known unavailable periods: <dates or none>
- Common interruption pattern: <self-report>

# Contingency policy

<How to shorten, move, or restart work after disruption without losing the highest-value review.>

# Confirmation

<What the learner confirmed, when, and which details remain provisional.>
```

Create the stable, human-verified form only after confirmation. A proposal uses `status: draft` and `schedule_status: proposed` without human verification. Reconfirm after repeated missed windows, overload, a deadline change, travel, work or school changes, or a direct learner correction. Store clock times only when they improve the plan.

## Learning Goal

```markdown
---
type: Learning Goal
title: <Goal title>
description: <Observable outcome the learner wants.>
tags: [learning, goal, <topic>]
status: stable
learning_status: active
target_date: <yyyy-mm-dd-or-null>
languages: [<active-language-tag-a>, <active-language-tag-b>]
language_policy:
  explanation: <language-tag-or-adaptive>
  target_output: <language-tag>
  terminology: [<language-tag-a>, <language-tag-b>]
  code_switching: <allowed-or-limited>
schedule: /learning-schedule.md
generated: { by: learning-assistant/0.3.1, at: <iso-datetime> }
---

# Outcome

<What the learner will be able to do.>

# Success criteria

- <Observable test or authentic task>

# Constraints

- <Time, tools, sources, or scope>
- Language policy: <confirmed policy for this goal>
- Schedule policy: <normal-week cadence and minimum viable fallback>

# Route

1. [Milestone skill](/skills/<skill-slug>.md)

# Open decisions

- <Unresolved choice or uncertainty>
```

## Knowledge Map

Maintain one compact navigation concept for the current goal. It summarizes but never replaces the detailed evidence in linked Skill State, Learned Concept, Multilingual Term, and Learning Session concepts.

```markdown
---
type: Knowledge Map
title: Knowledge map for <goal>
description: Evidence-backed view of known, fragile, missing, and unassessed capabilities.
tags: [learning, knowledge-map, <topic>]
status: stable
goal: /goals/<goal-slug>.md
generated: { by: learning-assistant/0.3.1, at: <iso-datetime> }
---

# Current map

| Capability | Mastery | Evidence modes | Last observed | Language notes | Next test |
|---|---|---|---|---|---|
| [Skill](/skills/<skill-slug>.md) | <state> | <recognition/recall/explanation/transfer/retention> | <date> | <separate terminology or production state> | <discriminating task> |

# Prerequisite structure

- [Capability](/skills/<skill>.md) depends on [prerequisite](/skills/<prerequisite>.md) because <reason>.

# Established strengths

- <Capability and strongest independent evidence>

# Fragile or conflicting knowledge

- <Capability, conflict, recency, and uncertainty>

# Open gaps and unassessed areas

- <Gap or explicit unknown>

# Route implication

<Why the current next skill is the smallest valuable challenge.>
```

Update the map after a diagnostic, session, or review materially changes the evidence. Do not turn credentials, confidence, assistant explanations, task completion, or one lucky answer into established knowledge. Keep the map honest about unassessed areas and link every state to its detailed concept.

## Skill State

Create a skill concept for a stable, assessable capability—not each individual question.

```markdown
---
type: Skill State
title: <Capability>
description: <What independent performance looks like.>
tags: [learning, skill, <topic>]
status: stable
mastery: developing
confidence: medium
languages: [<language-tag-a>, <language-tag-b>]
language_evidence:
  <tag-a>: { comprehension: proficient, terminology: developing, production: proficient }
  <tag-b>: { comprehension: proficient, terminology: developing, production: developing }
goal: /goals/<goal-slug>.md
prerequisites:
  - /skills/<prerequisite-slug>.md
next_review: <yyyy-mm-dd>
generated: { by: learning-assistant/0.3.1, at: <iso-datetime> }
sources:
  - id: <session-id>
    resource: /sessions/<session-file>.md
    title: <Session title>
---

# Capability

<Observable behavior required.>

# Evidence

| Date | Mode | Task | Support | Result | Confidence | Source |
|---|---|---|---|---|---|---|
| <date> | <recognition/recall/explanation/transfer/retention> | <task> | <none/cue/step/example/full> | <what the learner demonstrated> | <self-report or unknown> | [Session](/sessions/<session-file>.md)[^<session-id>] |

# Current judgment

<Why the mastery state follows from the evidence and what remains uncertain.>

# Next check

<A retrieval or transfer task that could change the state.>

[^<session-id>]: <Session title>
```

Link every material mastery change to session evidence. Keep conflicting evidence in the file until a later check resolves it.

Treat `mastery` as conceptual capability. Use `language_evidence` for comprehension, terminology, and production in each relevant language. Values use the same five-state scale but remain separate from conceptual mastery. Append or preserve dated evidence when judgments change; do not erase conflicting evidence. A state should say which modes remain untested, especially delayed retention.

## Learned Concept

Use a learned-concept note for durable subject knowledge worth retrieving later. Preserve the learner's own explanation when it is accurate; label and correct misconceptions without erasing their history.

```markdown
---
type: Learned Concept
title: <Concept title>
description: <One-sentence definition or significance.>
tags: [learning, knowledge, <topic>]
status: draft
mastery: developing
languages: [<language-tag-a>, <language-tag-b>]
goal: /goals/<goal-slug>.md
next_review: <yyyy-mm-dd>
generated: { by: learning-assistant/0.3.1, at: <iso-datetime> }
sources:
  - id: <source-id>
    resource: <absolute-url-or-bundle-path>
    title: <Source title>
---

# Understanding

<Concise, source-grounded explanation.>[^<source-id>]

# Learner explanation

<The learner's demonstrated explanation, or "Not yet captured.">

# Terminology

| Language | Term | Meaning or nuance | Evidence |
|---|---|---|---|
| `<tag>` | `<native-script term>` | `<sense, register, or non-equivalence>` | `<recognized/retrieved/used>` |

# Examples and transfer

- <Example the learner can explain or apply>

# Misconceptions

- Open: <misconception still influencing answers>
- Resolved: <prior misconception and disconfirming evidence>

# Open questions

- <Question to revisit>

[^<source-id>]: <Source title>
```

Do not mark the document `stable` or the concept `mastered` only because the assistant wrote a good explanation.

## Multilingual Term

Create one term concept only when terminology is important to the goal or repeatedly useful. Anchor it to one meaning; split distinct senses into separate concepts.

```markdown
---
type: Multilingual Term
title: <Concept or sense>
description: Conventional terms for one concept across the learner's languages.
tags: [learning, terminology, multilingual, <topic>]
status: stable
languages: [<language-tag-a>, <language-tag-b>]
goal: /goals/<goal-slug>.md
concept: /knowledge/<concept-slug>.md
next_review: <yyyy-mm-dd>
generated: { by: learning-assistant/0.3.1, at: <iso-datetime> }
sources:
  - id: <terminology-source>
    resource: <authoritative-url-or-bundle-path>
    title: <Source title>
---

# Terms

| Language | Native term | Transliteration | Meaning and nuance | Natural example |
|---|---|---|---|---|
| `<tag-a>` | <term> | <optional> | <sense and register> | <example> |
| `<tag-b>` | <term> | <optional> | <sense and register> | <example> |

# Equivalence notes

<Exact equivalence, partial overlap, preferred professional usage, and false friends.>[^<terminology-source>]

# Retrieval evidence

- <Date, direction tested, language, support, and result>

[^<terminology-source>]: <Source title>
```

Do not manufacture an exact three-way translation. Mark missing equivalents and retain source-language terminology when that is the natural usage.

## Learning Session

Summarize evidence and decisions, not the verbatim conversation.

```markdown
---
type: Learning Session
title: <Date and objective>
description: <What this session attempted and established.>
tags: [learning, session, <topic>]
status: stable
goal: /goals/<goal-slug>.md
session_date: <yyyy-mm-dd>
planned_duration_minutes: <integer-or-null>
actual_duration_minutes: <integer-or-null>
generated: { by: learning-assistant/0.3.1, at: <iso-datetime> }
---

# Objective

<One session objective.>

# Evidence observed

| Skill | Language | Task | Support | Result | Confidence |
|---|---|---|---|---|---|
| [Skill](/skills/<skill-slug>.md) | `<tag or mixed>` | <task> | <none/cue/step/example/full> | <result> | <learner report> |

# Misconceptions and stuck points

- <Observed issue, intervention tried, and outcome>

# Decisions

- <Advance, stay, change representation, or backfill>

# Engagement and schedule fit

- Hook or interest anchor used: <value or none>
- Observed or self-reported attention/energy signal: <value or unknown>
- Schedule adjustment: <none or confirmed change>

# Next action

- <Due review or next lesson>
```

## Review Queue

```markdown
---
type: Review Queue
title: Review queue
description: Scheduled retrieval practice for active learning goals.
tags: [learning, review]
status: stable
schedule: /learning-schedule.md
generated: { by: learning-assistant/0.3.1, at: <iso-datetime> }
---

# Due

| Date | Skill, concept, or term | Language | Review task | Last result |
|---|---|---|---|---|
| <yyyy-mm-dd> | [Item](/skills/<skill>.md) | `<tag>` | <retrieval or transfer prompt> | <result> |

# Later

<Future reviews in date order.>
```

Reschedule from observed retrieval quality and actual available windows. Do not treat the initial 1, 3, 7, 14, and 30 day cadence as immutable. When the queue exceeds sustainable time, preserve prerequisite and high-forgetting-risk reviews, combine compatible items, and state what was deferred.

## Update discipline

At each checkpoint:

1. Preserve unknown fields and human-authored wording.
2. Update `generated.at` only after a meaningful content change.
3. Add or update `sources` and matching footnotes for new claims.
4. Update the knowledge map and linked skill, knowledge, terminology, session, and review concepts together when evidence changes them.
5. Update the learning schedule only after confirmation or strong evidence that the current plan is no longer realistic; keep observations in the session until confirmed.
6. Add a newest-first entry to `log.md`.
7. Regenerate indexes and run normal plus strict OKF validation.
8. Report validation warnings honestly; never claim the memory was saved if a write or validation failed.

Keep this maintenance backstage. Translate any failure into its effect on future continuity, and provide paths, schema details, or validator output only when the learner asks or needs them to resolve the problem.
