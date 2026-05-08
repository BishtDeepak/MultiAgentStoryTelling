"""
Bedtime Story Pipeline — Hippocratic AI Assignment
Architecture:
  User Request → Classifier → Storyteller → Judge → (loop) → Final Story
"""

import os
import json
from openai import OpenAI

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
MODEL = "gpt-4o"
MAX_REVISIONS = 3

# ─────────────────────────────────────────────────────────────────────────────
# SYSTEM PROMPTS
# ─────────────────────────────────────────────────────────────────────────────

CLASSIFIER_SYSTEM = """You are a story request classifier for a children's bedtime story app (ages 5-10).

Given a user's story request, extract:
1. category: one of [adventure, friendship, animals, magic, family, educational, fantasy, bedtime_calm]
2. themes: list of 2-4 core themes (e.g. courage, kindness, sharing)
3. tone: one of [exciting, gentle, funny, mysterious, heartwarming]
4. suggested_arc: a brief 1-sentence story arc hint (setup → conflict → resolution)
5. age_target: best age within 5-10 based on complexity of request

Respond ONLY with valid JSON, no markdown fences."""

STORYTELLER_SYSTEM = """You are a master children's bedtime story author. You write for ages 5-10.

Guidelines:
- Stories should be 400-600 words — long enough to be satisfying, short enough for bedtime
- Use vivid, age-appropriate language. Avoid scary or violent content.
- Structure: clear beginning (setup), middle (problem/adventure), end (resolution with a gentle lesson)
- End stories on a warm, sleepy note that helps children wind down
- Use dialogue to bring characters to life
- Incorporate sensory details (sounds, colors, textures)
- The lesson/moral should emerge naturally — never preachy

You will receive: the user's request + story category, themes, tone, and arc suggestion.
Write the story directly, no preamble."""

JUDGE_SYSTEM = """You are a children's literature expert and quality judge for bedtime stories (ages 5-10).

Evaluate the story on these criteria (score each 1-10):
1. age_appropriateness: vocabulary, concepts, and content suitable for 5-10
2. engagement: captivating opening, good pacing, interesting characters
3. structure: clear arc with setup, conflict, and satisfying resolution
4. emotional_warmth: leaves child feeling safe, happy, or gently thoughtful
5. sleep_suitability: calming ending that helps wind down for bedtime
6. language_quality: vivid yet simple language, good dialogue

Then provide:
- overall_score: weighted average (sleep_suitability and age_appropriateness weighted 1.5x)
- passed: true if overall_score >= 7.5
- critique: 2-3 sentences on what to improve (be specific and actionable)
- strengths: 1-2 sentences on what works well

Respond ONLY with valid JSON, no markdown fences."""

REVISION_SYSTEM = """You are a master children's bedtime story author revising your work based on expert feedback.

You will receive the original story and specific critique. Rewrite the story incorporating the feedback.
Keep what works. Fix what doesn't. Maintain the same characters and core plot.
Story should remain 400-600 words.
Write the revised story directly, no preamble."""

# ─────────────────────────────────────────────────────────────────────────────
# PIPELINE STEPS
# ─────────────────────────────────────────────────────────────────────────────

def classify_request(user_request: str) -> dict:
    """Step 1: Classify the story request to guide generation strategy."""
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": CLASSIFIER_SYSTEM},
            {"role": "user", "content": f"Story request: {user_request}"}
        ],
        temperature=0.3,
    )
    return json.loads(response.choices[0].message.content)


def generate_story(user_request: str, classification: dict) -> str:
    """Step 2: Generate initial story using classification metadata."""
    context = f"""User Request: {user_request}

Story Blueprint:
- Category: {classification['category']}
- Themes: {', '.join(classification['themes'])}
- Tone: {classification['tone']}
- Story Arc: {classification['suggested_arc']}
- Target Age: {classification['age_target']}

Write the story now."""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": STORYTELLER_SYSTEM},
            {"role": "user", "content": context}
        ],
        temperature=0.8,
    )
    return response.choices[0].message.content


def judge_story(story: str, classification: dict) -> dict:
    """Step 3: LLM judge evaluates story quality."""
    context = f"""Story Category: {classification['category']} | Target Age: {classification['age_target']}
Intended Tone: {classification['tone']}

STORY TO EVALUATE:
{story}"""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": JUDGE_SYSTEM},
            {"role": "user", "content": context}
        ],
        temperature=0.2,
    )
    return json.loads(response.choices[0].message.content)


def revise_story(story: str, critique: str, strengths: str) -> str:
    """Step 4: Revise story based on judge's critique."""
    context = f"""ORIGINAL STORY:
{story}

EXPERT CRITIQUE (fix these):
{critique}

STRENGTHS (preserve these):
{strengths}

Rewrite the story now."""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": REVISION_SYSTEM},
            {"role": "user", "content": context}
        ],
        temperature=0.7,
    )
    return response.choices[0].message.content


# ─────────────────────────────────────────────────────────────────────────────
# MAIN PIPELINE ORCHESTRATOR
# ─────────────────────────────────────────────────────────────────────────────

def run_pipeline(user_request: str, verbose: bool = False) -> dict:
    """
    Full pipeline: classify → generate → judge → revise (loop) → final story
    Returns dict with story, scores, and metadata.
    """
    results = {
        "request": user_request,
        "classification": None,
        "revisions": 0,
        "final_story": None,
        "final_scores": None,
        "history": []
    }

    # Step 1: Classify
    if verbose:
        print("🔍 Classifying request...")
    classification = classify_request(user_request)
    results["classification"] = classification
    if verbose:
        print(f"   → Category: {classification['category']} | Tone: {classification['tone']}")

    # Step 2: Initial generation
    if verbose:
        print("✍️  Generating story...")
    story = generate_story(user_request, classification)

    # Step 3: Judge-revise loop
    for attempt in range(MAX_REVISIONS + 1):
        if verbose:
            print(f"⚖️  Judging story (attempt {attempt + 1})...")
        
        evaluation = judge_story(story, classification)
        results["history"].append({
            "attempt": attempt + 1,
            "story": story,
            "evaluation": evaluation
        })

        if verbose:
            print(f"   → Score: {evaluation['overall_score']:.1f}/10 | Passed: {evaluation['passed']}")

        if evaluation["passed"] or attempt == MAX_REVISIONS:
            results["final_story"] = story
            results["final_scores"] = evaluation
            results["revisions"] = attempt
            break

        # Revise based on critique
        if verbose:
            print(f"   → Revising: {evaluation['critique'][:80]}...")
        story = revise_story(story, evaluation["critique"], evaluation["strengths"])

    return results


# ─────────────────────────────────────────────────────────────────────────────
# CLI ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        request = " ".join(sys.argv[1:])
    else:
        request = input("🌙 What story would you like tonight? > ")

    print("\n" + "─" * 60)
    result = run_pipeline(request, verbose=True)
    print("\n" + "═" * 60)
    print("📖 FINAL STORY")
    print("═" * 60)
    print(result["final_story"])
    print("\n" + "─" * 60)
    scores = result["final_scores"]
    print(f"✅ Quality Score: {scores['overall_score']:.1f}/10 after {result['revisions']} revision(s)")
    print(f"💪 Strengths: {scores['strengths']}")
