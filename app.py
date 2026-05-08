"""
Web server — serves the interactive bedtime story UI
and exposes the pipeline as a streaming API endpoint.
"""

import os
import json
from flask import Flask, request, jsonify, Response, send_from_directory
from story_pipeline import run_pipeline, classify_request, generate_story, judge_story, revise_story, MODEL
from openai import OpenAI

app = Flask(__name__, static_folder="../static")
client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

FEEDBACK_SYSTEM = """You are a children's bedtime story author revising a story based on a child's or parent's feedback.

Keep the core characters and plot. Adjust based on the feedback.
Story should remain 400-600 words.
Write the revised story directly, no preamble."""

@app.route("/")
def index():
    return send_from_directory("../static", "index.html")

@app.route("/api/story", methods=["POST"])
def create_story():
    """Run the full pipeline and stream progress back as SSE."""
    data = request.json
    user_request = data.get("request", "").strip()
    if not user_request:
        return jsonify({"error": "No request provided"}), 400

    def generate():
        MAX_REVISIONS = 3
        
        yield f"data: {json.dumps({'type': 'step', 'step': 'classify', 'message': 'Understanding your story request...'})}\n\n"
        classification = classify_request(user_request)
        yield f"data: {json.dumps({'type': 'classification', 'data': classification})}\n\n"

        yield f"data: {json.dumps({'type': 'step', 'step': 'generate', 'message': 'Writing your story...'})}\n\n"
        story = generate_story(user_request, classification)

        for attempt in range(MAX_REVISIONS + 1):
            yield f"data: {json.dumps({'type': 'step', 'step': 'judge', 'message': f'Reviewing story quality (pass {attempt + 1})...'})}\n\n"
            evaluation = judge_story(story, classification)
            yield f"data: {json.dumps({'type': 'evaluation', 'attempt': attempt + 1, 'data': evaluation})}\n\n"

            if evaluation["passed"] or attempt == MAX_REVISIONS:
                yield f"data: {json.dumps({'type': 'final', 'story': story, 'evaluation': evaluation, 'revisions': attempt, 'classification': classification})}\n\n"
                break

            yield f"data: {json.dumps({'type': 'step', 'step': 'revise', 'message': f'Polishing the story...'})}\n\n"
            story = revise_story(story, evaluation["critique"], evaluation["strengths"])

    return Response(generate(), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.route("/api/feedback", methods=["POST"])
def apply_feedback():
    """Apply user/child feedback to refine the story."""
    data = request.json
    story = data.get("story", "")
    feedback = data.get("feedback", "")
    classification = data.get("classification", {})

    if not story or not feedback:
        return jsonify({"error": "Missing story or feedback"}), 400

    context = f"""CURRENT STORY:
{story}

USER FEEDBACK:
{feedback}

Please revise the story based on this feedback."""

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": FEEDBACK_SYSTEM},
            {"role": "user", "content": context}
        ],
        temperature=0.7,
    )
    revised = response.choices[0].message.content

    # Re-judge the revised story
    evaluation = judge_story(revised, classification)

    return jsonify({
        "story": revised,
        "evaluation": evaluation
    })


if __name__ == "__main__":
    app.run(debug=True, port=5000)
