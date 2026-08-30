# Learning Assistant Plugin

A friendly, adaptive, polyglot tutor for Codex. It first gets to know the
learner—their goal, age context, education, prior knowledge, interests,
attention patterns, languages, and realistic study schedule—then adjusts its
teaching and mastery checks over time.

The assistant can teach across several languages in the same lesson. A learner
can, for example, discuss an idea in Armenian, use English technical terms, and
connect it to Russian terminology. The language set and the role of each
language are agreed during the interview.

Learning records are stored as learner-owned [Open Knowledge Format (OKF)
v0.2](https://github.com/GoogleCloudPlatform/open-knowledge-format) files. The
included OKF plugin maintains the knowledge map, learning schedule, evidence,
multilingual terms, sessions, and review queue. Tool calls and storage details
stay backstage so the learning conversation remains natural.

## Install in Codex

Add this repository as a marketplace, then install both entries:

```bash
codex plugin marketplace add lorsabyan/learning-assistant-plugin --ref main
codex plugin add okf-plugin@learning-assistant
codex plugin add learning-assistant-plugin@learning-assistant
```

Start a new Codex task after installation. Try:

- “Interview me and build a learning plan for distributed systems.”
- “Teach me linear algebra using Armenian explanations and English and Russian terminology.”
- “Resume my course using my knowledge map and the 25 minutes I have today.”

For a shared ChatGPT workspace, an admin can import
`https://github.com/lorsabyan/learning-assistant-plugin` as a GitHub marketplace
from **Admin settings → Plugins**.

## Included plugins

- `learning-assistant-plugin` — adaptive interviewing, teaching, multilingual
  terminology, engagement, mastery checks, and schedule-aware planning.
- `okf-plugin` — durable OKF v0.2 knowledge storage, validation, and browsing.

Both packages also contain a root `plugin.json` that follows the
[Agent Plugins 1.0 specification](https://agent-plugins.org/specification).

## Privacy

These plugins do not add an external service or account connection. Learning
records are ordinary files in the workspace chosen during the interview. The
learner can inspect, move, version, or delete them at any time.

## Development

Validate the packages and run the OKF tests:

```bash
python3 /path/to/plugin-creator/scripts/validate_plugin.py plugins/learning-assistant-plugin
python3 /path/to/plugin-creator/scripts/validate_plugin.py plugins/okf-plugin
python3 -m unittest discover -s plugins/okf-plugin/tests -v
```

Licensed under Apache-2.0. The bundled OKF plugin retains its own NOTICE and
upstream attribution.
