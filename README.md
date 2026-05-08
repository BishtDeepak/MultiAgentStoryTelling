# 🌙 Bedtime Story Machine

A multi-agent LLM pipeline that generates high-quality bedtime stories for ages 5–10, complete with an LLM judge loop and an interactive web UI.

---

## Architecture

```
User Request
     │
     ▼
┌─────────────┐
│  CLASSIFIER  │  → Extracts: category, themes, tone, story arc, target age
│  (GPT-4o)   │
└──────┬──────┘
       │ blueprint
       ▼
┌─────────────┐
│ STORYTELLER │  → Initial story (400-600 words, age-appropriate)
│  (GPT-4o)   │  Uses classification blueprint for tailored generation
└──────┬──────┘
       │ story draft
       ▼
┌─────────────┐    score < 7.5     ┌──────────────┐
│    JUDGE    │ ─────────────────→ │   REVISOR    │
│  (GPT-4o)   │                    │  (GPT-4o)    │
└──────┬──────┘ ←───────────────── └──────────────┘
       │ score ≥ 7.5 (or 3 attempts)   revised story
       ▼
  Final Story
       │
       ▼
┌─────────────┐
│  USER / UI  │  ← Optional feedback loop → REVISOR
└─────────────┘
```

### Components

| Component | Role | Temp |
|-----------|------|------|
| **Classifier** | Categorizes request; builds story blueprint (category, themes, tone, arc) | 0.3 |
| **Storyteller** | Writes story guided by blueprint; uses story arc structure | 0.8 |
| **Judge** | Scores 6 dimensions (age fit, engagement, structure, warmth, sleep-suitability, language); passes at ≥7.5/10 | 0.2 |
| **Revisor** | Targeted rewrite based on judge's critique; preserves strengths | 0.7 |
| **Feedback Handler** | Post-generation user-driven revisions | 0.7 |

### Key Design Decisions

1. **Classifier first** — Rather than a generic story prompt, we extract structured metadata and use it to guide the storyteller. A "magic" story gets a different arc hint than an "animals" or "bedtime_calm" story.

2. **LLM Judge with explicit rubric** — The judge scores 6 dimensions, with `sleep_suitability` and `age_appropriateness` weighted 1.5x (the most important for this use case). Critique is specific and actionable.

3. **Max 3 revisions** — Prevents infinite loops. In practice, GPT-4o stories pass in 0–1 revisions.

4. **Low judge temperature (0.2)** — Consistent, deterministic scoring. High storyteller temperature (0.8) for creative variation.

5. **User feedback loop** — After the judge approves the story, users/parents/children can request changes ("make it funnier", "add a talking cat").

6. **SSE streaming** — Web UI shows real-time pipeline progress (classify → write → judge → revise).

---

## Setup

```bash
pip install -r requirements.txt
export OPENAI_API_KEY=your_key_here
```

## Run

**CLI mode:**
```bash
cd src
python story_pipeline.py "A little dragon who can't fly but wants to reach the clouds"
```

**Web UI mode:**
```bash
cd src
python app.py
# Open http://localhost:5000
```

---

## Prompting Strategies Used

- **Role + Persona prompting**: Each agent has a distinct identity (master author, expert judge, etc.)
- **Structured output (JSON)**: Classifier and Judge return JSON for reliable parsing
- **Chain-of-thought via rubric**: Judge scores each dimension before an overall verdict
- **Critique-guided revision**: Revisor gets both critique (fix this) AND strengths (keep this) for targeted rewrites
- **Temperature tuning per role**: Low for scoring/classification, high for creative writing
- **Context injection**: Story blueprint flows downstream — the storyteller knows category, tone, arc before writing

---

## Story Categories

`adventure` | `friendship` | `animals` | `magic` | `family` | `educational` | `fantasy` | `bedtime_calm`

Each maps to a different arc suggestion from the classifier, subtly shaping the narrative without hard-coding story templates.
