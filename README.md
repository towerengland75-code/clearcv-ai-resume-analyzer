
# ClearCV AI — Resume Analyzer

An AI-powered resume analyzer that helps job seekers improve their resumes using Google's Gemini AI.

## Features

- Upload PDF resumes
- Extract resume text
- Analyze resume content using AI
- Generate a resume score
- Identify strengths and weaknesses
- Find missing job-related keywords
- Suggest actionable improvements

## Tech Stack

- Python
- Flask
- Google Gemini API
- PyMuPDF
- HTML
- CSS
- JavaScript

## Project Structure

```text
ClearCV/
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
└── templates/
    └── index.html
```

## Setup

1. Install dependencies:

   pip install -r requirements.txt

2. Set your Gemini API key as an environment variable:

   GEMINI_API_KEY=your_api_key

3. Start the application:

   python app.py

4. Open the local address displayed by Flask.

## Security

Never commit your real API key to GitHub.

## Disclaimer

AI-generated resume feedback may contain errors. Review suggestions before using them.

## Author

Built as an AI application development portfolio project.
