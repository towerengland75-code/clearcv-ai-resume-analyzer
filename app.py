
import os
import json
import re
import fitz
import requests

from flask import Flask, render_template, request, jsonify

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024


def extract_resume(file):
    document = fitz.open(
        stream=file.read(),
        filetype="pdf"
    )

    text = "\n".join(
        page.get_text() for page in document
    )

    document.close()
    return text.strip()


def analyze_with_gemini(resume, job_description):
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        return None

    url = (
        "https://generativelanguage.googleapis.com/"
        "v1beta/models/gemini-2.5-flash:generateContent"
        f"?key={api_key}"
    )

    prompt = f"""
Analyze this resume professionally.

Return JSON with:
score (0-100),
summary,
strengths (list),
improvements (list),
skills_found (list),
skills_to_review (list),
job_match (number or null),
disclaimer.

Do not guarantee employment or claim this is
an official ATS score.

RESUME:
{resume[:15000]}

JOB DESCRIPTION:
{job_description[:4000]}
"""

    response = requests.post(
        url,
        json={
            "contents": [{
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json"
            }
        },
        timeout=45
    )

    response.raise_for_status()

    data = response.json()

    result = data["candidates"][0]["content"]["parts"][0]["text"]

    return json.loads(result)


def demo_analysis(resume):
    skills = [
        "python", "javascript", "java", "sql",
        "html", "css", "react", "flask",
        "machine learning", "communication",
        "leadership", "data analysis", "git"
    ]

    found = [
        skill for skill in skills
        if skill in resume.lower()
    ]

    score = min(95, 45 + len(found) * 4)

    return {
        "score": score,
        "summary": "Local demo analysis completed.",
        "strengths": [
            f"Detected {len(found)} relevant skills.",
            "Resume text was extracted successfully."
        ],
        "improvements": [
            "Add measurable project achievements.",
            "Use clear section headings.",
            "Tailor your resume to the target role."
        ],
        "skills_found": found,
        "skills_to_review": [],
        "job_match": None,
        "disclaimer": "Illustrative score, not an official ATS score."
    }


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():

    file = request.files.get("resume")

    job_description = request.form.get(
        "job_description", ""
    )

    if not file:
        return jsonify({
            "error": "Please upload a PDF resume."
        }), 400

    if not file.filename.lower().endswith(".pdf"):
        return jsonify({
            "error": "Only PDF files are supported."
        }), 400

    try:
        resume = extract_resume(file)

        if len(resume) < 40:
            return jsonify({
                "error": "Unable to read enough text from this PDF."
            }), 400

        result = analyze_with_gemini(
            resume,
            job_description
        )

        mode = "Gemini AI"

        if result is None:
            result = demo_analysis(resume)
            mode = "Local Demo"

        result["mode"] = mode

        return jsonify(result)

    except requests.RequestException as e:
    response = getattr(e, "response", None)

    app.logger.error(
        "Gemini API failed. Status: %s, Details: %s",
        getattr(response, "status_code", "Unknown"),
        getattr(response, "text", "No response")[:1000]
    )

    return jsonify({
        "error": "Gemini API request failed. Check Render logs."
    }), 502

    except Exception:
        app.logger.exception("Resume analysis failed")

        return jsonify({
            "error": "Resume analysis failed."
        }), 500


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000))
    )
