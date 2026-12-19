
import os
import json
import logging
import requests

from flask import Flask, render_template, request, jsonify
import fitz

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

logging.basicConfig(level=logging.INFO)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-2.5-flash"

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    + GEMINI_MODEL
    + ":generateContent"
)


@app.route("/")
def home():
    return render_template("index.html")


def extract_pdf_text(file):
    try:
        document = fitz.open(stream=file.read(), filetype="pdf")

        if document.is_encrypted:
            raise ValueError("Password-protected PDFs are not supported.")

        text = "\n".join(page.get_text() for page in document)
        document.close()

        if not text.strip():
            raise ValueError(
                "No readable text found. Please upload a text-based PDF."
            )

        return text[:15000]

    except ValueError:
        raise
    except Exception:
        raise ValueError("Could not read this PDF. Please try another file.")


def analyze_with_gemini(resume_text, job_description):
    if not GEMINI_API_KEY:
        raise RuntimeError("Gemini API key is missing in Render settings.")

    prompt = f"""
You are a professional resume reviewer.

Analyze the resume against the job description.

Return ONLY valid JSON with these exact fields:

{{
  "score": 75,
  "summary": "Short overall assessment",
  "strengths": ["Strength 1", "Strength 2"],
  "improvements": ["Improvement 1", "Improvement 2"],
  "missing_keywords": ["Keyword 1", "Keyword 2"],
  "suggested_actions": ["Action 1", "Action 2"]
}}

Rules:
- Score must be between 0 and 100.
- Be honest and constructive.
- Do not invent qualifications or experience.
- If no job description is provided, give a general resume review.
- Keep each list concise.

RESUME:
{resume_text}

JOB DESCRIPTION:
{job_description or "Not provided"}
"""

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": GEMINI_API_KEY
    }

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt}
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json"
        }
    }

    try:
        response = requests.post(
            GEMINI_URL,
            headers=headers,
            json=payload,
            timeout=45
        )

        if response.status_code != 200:
            app.logger.error(
                "Gemini returned HTTP %s: %s",
                response.status_code,
                response.text[:1000]
            )

            if response.status_code == 400:
                raise RuntimeError("Gemini rejected the request.")
            elif response.status_code == 403:
                raise RuntimeError(
                    "Gemini API access denied. Check your API key."
                )
            elif response.status_code == 429:
                raise RuntimeError(
                    "Gemini API quota or rate limit reached."
                )
            elif response.status_code in (401,):
                raise RuntimeError("Gemini API key is invalid.")
            else:
                raise RuntimeError(
                    "Gemini service returned an error."
                )

        result = response.json()

        candidates = result.get("candidates", [])
        if not candidates:
            raise RuntimeError("Gemini returned no analysis.")

        parts = candidates[0].get("content", {}).get("parts", [])
        if not parts:
            raise RuntimeError("Gemini returned an empty response.")

        answer = parts[0].get("text", "").strip()

        if answer.startswith("```"):
            answer = answer.replace("```json", "", 1)
            answer = answer.replace("```", "").strip()

        analysis = json.loads(answer)

        score = int(analysis.get("score", 0))
        analysis["score"] = max(0, min(100, score))

        for field in [
            "strengths",
            "improvements",
            "missing_keywords",
            "suggested_actions"
        ]:
            if not isinstance(analysis.get(field), list):
                analysis[field] = []

        if not isinstance(analysis.get("summary"), str):
            analysis["summary"] = "Analysis completed."

        return analysis

    except requests.Timeout:
        raise RuntimeError("Gemini request timed out. Try again.")
    except requests.RequestException:
        app.logger.exception("Gemini connection error")
        raise RuntimeError("Could not connect to Gemini.")
    except json.JSONDecodeError:
        raise RuntimeError("Gemini returned an invalid analysis.")
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("Unexpected Gemini response format.")


@app.route("/analyze", methods=["POST"])
def analyze():
    try:
        if "resume" not in request.files:
            return jsonify({"error": "Please upload a resume."}), 400

        file = request.files["resume"]

        if not file.filename:
            return jsonify({"error": "No file selected."}), 400

        if not file.filename.lower().endswith(".pdf"):
            return jsonify({"error": "Only PDF files are supported."}), 400

        resume_text = extract_pdf_text(file)

        job_description = request.form.get(
            "job_description", ""
        ).strip()[:5000]

        analysis = analyze_with_gemini(
            resume_text,
            job_description
        )

        return jsonify(analysis), 200

    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    except RuntimeError as e:
        app.logger.error("Analysis failed: %s", str(e))
        return jsonify({"error": str(e)}), 502

    except Exception:
        app.logger.exception("Unexpected application error")
        return jsonify({
            "error": "Unexpected server error. Please try again."
        }), 500


@app.errorhandler(413)
def file_too_large(error):
    return jsonify({
        "error": "File too large. Maximum size is 5 MB."
    }), 413


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000))
    )
