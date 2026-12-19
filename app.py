import difflib
import html
import json
import os
import re
import time
import streamlit as st
from google import genai

DEFAULT_MODEL = "gemini-3.5-flash-lite"

MODE_INSTRUCTIONS = {
    "Spelling & Grammar Fix": (
        "Fix spelling, grammar, punctuation, and capitalization only. "
        "Keep the original meaning and sentence structure as close as possible."
    ),
    "Rewrite Clearly": (
        "Rewrite the text for better clarity, flow, and natural phrasing "
        "while preserving the original meaning."
    ),
    "Make It Short & Concise": (
        "Remove filler words and unnecessary repetition. Make the text brief, "
        "direct, and easy to read while keeping the key message."
    ),
    "Convert Hinglish to Proper English": (
        "Convert any Hindi or Hinglish words into fluent, natural English "
        "and fix all spelling and grammar mistakes."
    ),
}

TONE_INSTRUCTIONS = {
    "Standard": "Use a clear, neutral, everyday tone.",
    "Professional": "Use a polite, formal, workplace-appropriate tone.",
    "Casual & Friendly": "Use a warm, relaxed, conversational tone.",
    "Academic": "Use a formal, objective, well-structured academic tone.",
}

# 1. Page Setup
st.set_page_config(
    page_title="AI Writing Studio",
    page_icon="✨",
    layout="wide",
)

# 2. Custom Styling
st.markdown(
    """
    <style>
    .hero-box {
        padding: 1.4rem 1.8rem;
        border-radius: 16px;
        background: linear-gradient(135deg, rgba(124, 92, 252, 0.22), rgba(0, 200, 150, 0.14));
        border: 1px solid rgba(124, 92, 252, 0.35);
        margin-bottom: 1.2rem;
    }
    .hero-box h1 {
        margin: 0;
        font-size: 2rem;
        font-weight: 700;
    }
    .hero-box p {
        margin: 0.35rem 0 0 0;
        opacity: 0.88;
        font-size: 1rem;
    }
    .diff-box {
        padding: 1rem 1.2rem;
        border-radius: 12px;
        border: 1px solid rgba(128, 128, 128, 0.35);
        line-height: 1.9;
        font-size: 1.05rem;
    }
    .diff-del {
        background-color: rgba(255, 82, 82, 0.25);
        color: #ff9a9a;
        text-decoration: line-through;
        padding: 2px 5px;
        border-radius: 5px;
    }
    .diff-add {
        background-color: rgba(0, 200, 83, 0.25);
        color: #86f5b0;
        padding: 2px 5px;
        border-radius: 5px;
        font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_config(name: str, default: str = "") -> str:
    try:
        if name in st.secrets:
            val = str(st.secrets[name]).strip()
            if val:
                return val
    except Exception:
        pass
    return os.getenv(name, default).strip()


# 3. Session State Initialization
if "history" not in st.session_state:
    st.session_state.history = []
if "input_text" not in st.session_state:
    st.session_state.input_text = ""
if "last_result" not in st.session_state:
    st.session_state.last_result = None


def set_example(sample: str) -> None:
    st.session_state.input_text = sample


def make_diff_html(original: str, corrected: str) -> tuple[str, int]:
    orig_words = original.split()
    corr_words = corrected.split()
    matcher = difflib.SequenceMatcher(None, orig_words, corr_words)
    parts = []
    changes = 0

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            parts.append(html.escape(" ".join(orig_words[i1:i2])))
        elif tag == "delete":
            changes += i2 - i1
            deleted = html.escape(" ".join(orig_words[i1:i2]))
            parts.append(f'<span class="diff-del">{deleted}</span>')
        elif tag == "insert":
            changes += j2 - j1
            added = html.escape(" ".join(corr_words[j1:j2]))
            parts.append(f'<span class="diff-add">{added}</span>')
        elif tag == "replace":
            changes += max(i2 - i1, j2 - j1)
            deleted = html.escape(" ".join(orig_words[i1:i2]))
            added = html.escape(" ".join(corr_words[j1:j2]))
            parts.append(f'<span class="diff-del">{deleted}</span>')
            parts.append(f'<span class="diff-add">{added}</span>')

    return " ".join(parts), changes


def parse_ai_response(raw: str) -> tuple[str, list[str]]:
    text = (raw or "").strip()
    if not text:
        return "", []

    fenced = re.search(r"(?:json)?\s*(\{.*\})\s*", text, flags=re.DOTALL)
    candidate = fenced.group(1) if fenced else text

    if not candidate.startswith("{"):
        brace_match = re.search(r"(\{.*\})", candidate, flags=re.DOTALL)
        if brace_match:
            candidate = brace_match.group(1)

    try:
        data = json.loads(candidate)
        corrected = str(data.get("corrected_text", "")).strip()
        explanations = data.get("explanations", [])
        if not isinstance(explanations, list):
            explanations = [str(explanations)]
        explanations = [str(item).strip() for item in explanations if str(item).strip()]
        if corrected:
            return corrected, explanations
    except (json.JSONDecodeError, AttributeError, TypeError, ValueError):
        pass

    return text, []


# 4. Sidebar Controls (No API key exposed to visitors)
with st.sidebar:
    st.header("Settings")
    mode = st.selectbox("Mode", list(MODE_INSTRUCTIONS.keys()))
    tone = st.selectbox("Tone", list(TONE_INSTRUCTIONS.keys()))

    st.divider()
    if st.button("Clear History", use_container_width=True):
        st.session_state.history = []
        st.session_state.last_result = None
        st.rerun()

    st.caption("Powered by Google Gemini • Max 2,000 characters per request.")

# 5. Hero Banner
st.markdown(
    """
    <div class="hero-box">
        <h1>✨ AI Writing Studio</h1>
        <p>Spelling, grammar, tone polishing, and Hinglish-to-English — with highlighted changes and explanations.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# 6. Quick Sample Buttons
st.caption("Quick try:")
ex1, ex2, ex3 = st.columns(3)
ex1.button(
    "Grammar Example",
    on_click=set_example,
    args=("she go to school everyday and she dont like rain",),
    use_container_width=True,
)
ex2.button(
    "Email Example",
    on_click=set_example,
    args=("sir i am not coming college today because i have fever pls give me leave",),
    use_container_width=True,
)
ex3.button(
    "Hinglish Example",
    on_click=set_example,
    args=("kal mujhe submission karna hai but mera project abhi complete nahi hua",),
    use_container_width=True,
)

# 7. Input Area
user_text = st.text_area(
    "Enter Your Text",
    key="input_text",
    height=150,
    max_chars=2000,
    placeholder="Type or paste your text here, or try an example above...",
)

live_words = len(user_text.split())
st.caption(f"Words: {live_words} | Characters: {len(user_text)} / 2000")

if st.button("✨ Improve Text", type="primary", use_container_width=True):
    api_key = get_config("GEMINI_API_KEY")
    model_name = get_config("GEMINI_MODEL", DEFAULT_MODEL)

    if not api_key:
        st.error("API key is not configured yet. Add GEMINI_API_KEY in app Secrets.")
    elif not user_text.strip():
        st.warning("Please enter some text first.")
    else:
        try:
            with st.spinner("Improving your text..."):
                client = genai.Client(api_key=api_key)
                prompt = (
                    "You are an expert English editor.\n"
                    f"Mode: {mode} — {MODE_INSTRUCTIONS[mode]}\n"
                    f"Tone: {tone} — {TONE_INSTRUCTIONS[tone]}\n\n"
                    "Return ONLY valid JSON with this exact structure (no extra text outside JSON):\n"
                    "{\n"
                    '  "corrected_text": "final improved text here",\n'
                    '  "explanations": ["short point explaining change 1", "short point 2"]\n'
                    "}\n\n"
                    "If no changes are needed, return the original text and an empty explanations list.\n\n"
                    f"Text:\n{user_text.strip()}"
                )
                response = None
                for attempt in range(3):
                    try:
                        response = client.models.generate_content(
                            model=model_name,
                            contents=prompt,
                        )
                        break
                    except Exception as api_err:
                        err_text = str(api_err)
                        if ("503" in err_text or "UNAVAILABLE" in err_text) and attempt < 2:
                            time.sleep(2 * (attempt + 1))
                        else:
                            raise

                corrected_text, explanations = parse_ai_response(response.text or "")

                if not corrected_text:
                    st.warning("No output received from Gemini. Please try again.")
                else:
                    diff_html, change_count = make_diff_html(user_text.strip(), corrected_text)
                    result = {
                        "original": user_text.strip(),
                        "corrected": corrected_text,
                        "explanations": explanations,
                        "diff_html": diff_html,
                        "changes": change_count,
                        "mode": mode,
                        "tone": tone,
                    }
                    st.session_state.last_result = result
                    st.session_state.history.insert(0, result)
                    st.session_state.history = st.session_state.history[:10]
        except Exception as e:
            err_text = str(e)
            if "503" in err_text or "UNAVAILABLE" in err_text:
                st.warning("Gemini is temporarily busy right now. Please try again in a few seconds.")
            elif "429" in err_text or "RESOURCE_EXHAUSTED" in err_text:
                st.warning("Too many requests right now. Please wait a moment and try again.")
            else:
                st.error(f"Something went wrong: {e}")

# 8. Output Dashboard
if st.session_state.last_result:
    res = st.session_state.last_result
    st.divider()

    m1, m2, m3 = st.columns(3)
    m1.metric("Original Words", len(res["original"].split()))
    m2.metric("Updated Words", len(res["corrected"].split()))
    m3.metric("Word Changes", res["changes"])

    tab_compare, tab_diff, tab_explain, tab_export = st.tabs(
        ["Compare", "Highlight Changes", "Explanations", "Copy & Download"]
    )

    with tab_compare:
        left, right = st.columns(2)
        with left:
            with st.container(border=True):
                st.subheader("Original Text")
                st.write(res["original"])
        with right:
            with st.container(border=True):
                st.subheader("Improved Text")
                st.success(res["corrected"])

    with tab_diff:
        st.caption("Red = removed/changed, Green = added")
        st.markdown(f'<div class="diff-box">{res["diff_html"]}</div>', unsafe_allow_html=True)

    with tab_explain:
        if res["explanations"]:
            for point in res["explanations"]:
                st.markdown(f"- {point}")
        else:
            st.info("No major changes or explanations were needed.")

    with tab_export:
        st.caption("Use the copy icon in the top-right corner of the box:")
        st.code(res["corrected"], language=None)
        st.download_button(
            "Download as .txt",
            data=res["corrected"],
            file_name="corrected_text.txt",
            mime="text/plain",
            use_container_width=True,
        )

# 9. Recent History
if st.session_state.history:
    st.divider()
    with st.expander(f"Recent History ({len(st.session_state.history)})"):
        for idx, item in enumerate(st.session_state.history, start=1):
            st.markdown(f"*#{idx} — {item['mode']} ({item['tone']})*")
            st.caption(f"Original: {item['original']}")
            st.write(f"Updated: {item['corrected']}")
            if idx < len(st.session_state.history):
                st.divider()