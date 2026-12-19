# AI Writing Studio

A web-based AI writing assistant built with Streamlit and the Google Gemini API (gemini-3.5-flash-lite). It corrects spelling and grammar, rewrites sentences for clarity or brevity, converts Hinglish into natural English, and explains every change clearly.

## Features
- *4 Editing Modes:* Spelling & Grammar Fix, Rewrite Clearly, Make It Short & Concise, and Convert Hinglish to Proper English.
- *4 Tone Presets:* Standard, Professional, Casual & Friendly, and Academic.
- *Word-Level Diff Highlighting:* Shows removed words in red strikethrough and added words in green using Python's difflib.SequenceMatcher.
- *Change Explanations:* Generates concise bullet points explaining what changed using structured JSON prompting with regex fallback parsing.
- *Multi-Tab Dashboard:* Side-by-side comparison, live word/character counts, one-click copy, .txt download, and recent session history (up to 10 entries).
- *Quota & Secret Safety:* API credentials are loaded via Streamlit Secrets or environment variables with a 2,000-character input limit per request.

Live demo-https://prince-ai-writing-studio.streamlit.app

## Tech Stack
- Python
- Streamlit
- Google Gemini API (google-genai)
- HTML / CSS

## Run Locally
1. Install dependencies:
   ```bash
   python -m pip install -r requirements.txt
