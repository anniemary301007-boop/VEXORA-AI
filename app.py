
import streamlit as st
import uuid
import html
import os
import time
from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv
from google import genai
from supabase import create_client


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="VEXORA AI",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =========================================================
# ENVIRONMENT CONFIGURATION
# =========================================================

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = "gemini-3.5-flash-lite"

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")


# =========================================================
# GEMINI CONFIGURATION
# =========================================================

gemini_client = None

if GEMINI_API_KEY:
    try:
        gemini_client = genai.Client(
            api_key=GEMINI_API_KEY,
            http_options={"timeout": 60000}
        )
    except Exception:
        gemini_client = None


# =========================================================
# SUPABASE CONFIGURATION
# =========================================================

supabase = None
supabase_error = None

if SUPABASE_URL and SUPABASE_KEY:
    try:
        supabase = create_client(
            SUPABASE_URL.strip(),
            SUPABASE_KEY.strip()
        )
    except Exception as error:
        supabase_error = str(error)
else:
    supabase_error = (
        "SUPABASE_URL or SUPABASE_KEY is missing in .env."
    )


# =========================================================
# SESSION STATE
# =========================================================

defaults = {
    "authenticated": False,
    "user_id": None,
    "user_email": None,
    "access_token": None,
    "refresh_token": None,
    "chats": {},
    "active_chat": None,
    "page": "home",
    "auth_error": None,
    "auth_success": None,
    "auth_mode": "login"
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# =========================================================
# RESTORE AUTHENTICATION SESSION
# =========================================================

if (
    supabase is not None
    and st.session_state.access_token
    and st.session_state.refresh_token
):
    try:
        auth_response = supabase.auth.set_session(
            st.session_state.access_token,
            st.session_state.refresh_token
        )

        if (
            auth_response
            and auth_response.user
            and auth_response.session
        ):
            st.session_state.authenticated = True
            st.session_state.user_id = str(
                auth_response.user.id
            )
            st.session_state.user_email = (
                auth_response.user.email
            )
            st.session_state.access_token = (
                auth_response.session.access_token
            )
            st.session_state.refresh_token = (
                auth_response.session.refresh_token
            )

    except Exception:
        st.session_state.authenticated = False
        st.session_state.user_id = None
        st.session_state.user_email = None
        st.session_state.access_token = None
        st.session_state.refresh_token = None
        st.session_state.chats = {}


# =========================================================
# CHAT HISTORY STORAGE
# =========================================================

def load_cloud_chats():

    if (
        supabase is None
        or not st.session_state.authenticated
        or not st.session_state.user_id
    ):
        return {}

    try:
        response = (
            supabase.table("chats")
            .select("*")
            .eq("user_id", st.session_state.user_id)
            .order("updated_at", desc=True)
            .execute()
        )

        cloud_chats = {}

        for item in response.data or []:

            chat_id = str(item["id"])

            try:
                updated = datetime.fromisoformat(
                    item["updated_at"].replace("Z", "+00:00")
                ).timestamp()
            except Exception:
                updated = datetime.now().timestamp()

            cloud_chats[chat_id] = {
                "title": item.get(
                    "title", "New conversation"
                ),
                "messages": item.get("messages") or [],
                "pinned": item.get("pinned", False),
                "updated": updated
            }

        return cloud_chats

    except Exception as error:
        st.error(f"Unable to load chat history: {error}")
        return {}


def save_chats():

    if (
        supabase is None
        or not st.session_state.authenticated
        or not st.session_state.user_id
    ):
        return False

    try:
        records = []

        for chat_id, chat in st.session_state.chats.items():

            records.append({
                "id": chat_id,
                "user_id": st.session_state.user_id,
                "title": chat.get(
                    "title", "New conversation"
                ),
                "messages": chat.get("messages", []),
                "pinned": chat.get("pinned", False),
                "updated_at": datetime.now(
                    timezone.utc
                ).isoformat()
            })

        if records:
            (
                supabase.table("chats")
                .upsert(records, on_conflict="id")
                .execute()
            )

        return True

    except Exception as error:
        st.error(f"Chat synchronization failed: {error}")
        return False


def delete_cloud_chat(chat_id):

    if supabase is None or not st.session_state.user_id:
        return False

    try:
        (
            supabase.table("chats")
            .delete()
            .eq("id", chat_id)
            .eq("user_id", st.session_state.user_id)
            .execute()
        )

        return True

    except Exception as error:
        st.error(f"Unable to delete cloud chat: {error}")
        return False


# =========================================================
# AUTHENTICATION FUNCTIONS
# =========================================================

def activate_user(response):

    session = getattr(response, "session", None)
    user = getattr(response, "user", None)

    if not session or not user:
        return False

    st.session_state.authenticated = True
    st.session_state.user_id = str(user.id)
    st.session_state.user_email = user.email
    st.session_state.access_token = session.access_token
    st.session_state.refresh_token = session.refresh_token

    st.session_state.chats = load_cloud_chats()
    st.session_state.active_chat = None
    st.session_state.page = "home"

    return True


def logout_user():

    try:
        if supabase is not None:
            supabase.auth.sign_out()
    except Exception:
        pass

    st.session_state.authenticated = False
    st.session_state.user_id = None
    st.session_state.user_email = None
    st.session_state.access_token = None
    st.session_state.refresh_token = None
    st.session_state.chats = {}
    st.session_state.active_chat = None
    st.session_state.page = "home"
    st.session_state.auth_mode = "login"

    st.rerun()


def explain_auth_error(error):

    message = str(error)
    lower_message = message.lower()

    if "invalid login credentials" in lower_message:
        return (
            "Email or password is incorrect. "
            "Please check and try again."
        )

    if "email not confirmed" in lower_message:
        return (
            "Please confirm your email address "
            "before signing in."
        )

    if "user already registered" in lower_message:
        return (
            "An account already exists. "
            "Please sign in instead."
        )

    if "password should be at least" in lower_message:
        return "Your password does not meet the minimum requirement."

    if (
        "rate limit" in lower_message
        or "too many requests" in lower_message
    ):
        return "Too many attempts. Please wait and try again."

    if "fetch" in lower_message or "network" in lower_message:
        return (
            "Unable to connect. "
            "Please check your internet connection."
        )

    return f"Authentication error: {message}"


# =========================================================
# CHAT FUNCTIONS
# =========================================================

def new_chat():

    chat_id = str(uuid.uuid4())

    st.session_state.chats[chat_id] = {
        "title": "New conversation",
        "messages": [],
        "pinned": False,
        "updated": datetime.now().timestamp()
    }

    st.session_state.active_chat = chat_id
    st.session_state.page = "chat"

    save_chats()


def get_chat():
    return st.session_state.chats.get(
        st.session_state.active_chat
    )


# =========================================================
# GEMINI AI RESPONSE
# =========================================================

import re
from difflib import SequenceMatcher


def get_faq_answer(user_question):
    try:
        response = (
            supabase
            .table("faqs")
            .select("question, answer")
            .execute()
        )

        faqs = response.data or []

        def normalize(text):
            return re.sub(
                r"[^a-z0-9\s]",
                "",
                text.lower()
            ).strip()

        user_text = normalize(user_question)

        best_answer = None
        best_score = 0

        for faq in faqs:
            faq_question = normalize(faq["question"])

            score = SequenceMatcher(
                None,
                user_text,
                faq_question
            ).ratio()

            if score > best_score:
                best_score = score
                best_answer = faq["answer"]

        if best_score >= 0.72:
            return best_answer

        return None

    except Exception as e:
        print("FAQ Search Error:", e)
        return None

def get_response(chat):

    if gemini_client is None:
        raise ValueError(
            "Gemini API key is missing or invalid."
        )

    contents = []

    for message in chat["messages"]:

        role = (
            "model"
            if message["role"] == "assistant"
            else "user"
        )

        contents.append({
            "role": role,
            "parts": [
                {"text": message["content"]}
            ]
        })

    for attempt in range(3):

        try:
            response = gemini_client.models.generate_content(
                model=GEMINI_MODEL,
                contents=contents,
                config={
                    "system_instruction": """
You are VEXORA AI, a helpful, intelligent and friendly AI assistant.

Your purpose is to help users with:
- Education and learning
- Programming and technology
- Artificial Intelligence
- Career guidance
- General knowledge
- Creative ideas
- Problem solving

Guidelines:
1. Give accurate and useful answers.
2. Explain difficult concepts in simple language.
3. Use headings and bullet points when useful.
4. Provide code examples when requested.
5. Keep answers clear and professional.
6. Understand conversation context.
7. Avoid unnecessary repetition.

Your identity is VEXORA AI.
"""
                }
            )

            if not response.text:
                raise ValueError(
                    "Gemini returned an empty response."
                )

            return response.text.strip()

        except Exception as error:

            error_text = str(error)

            temporary_error = any(
                code in error_text
                for code in ["503", "504", "429"]
            )

            if temporary_error and attempt < 2:
                time.sleep(2 ** (attempt + 1))
                continue

            raise


# =========================================================
# SEND MESSAGE
# =========================================================


def send_message(chat, prompt):

    if not prompt or not prompt.strip():
        return

    prompt = prompt.strip()

    chat["messages"].append({
        "role": "user",
        "content": prompt
    })

    if chat["title"] == "New conversation":
        chat["title"] = prompt[:30]

    chat["updated"] = datetime.now().timestamp()

    save_chats()

    try:
        with st.spinner("VEXORA AI is thinking..."):

            faq_answer = get_faq_answer(prompt)

            if faq_answer:
                answer = faq_answer
                answer_source = "FAQ Knowledge Base"

            else:
                answer = get_response(chat)
                answer_source = "Gemini AI"

        chat["messages"].append({
            "role": "assistant",
            "content": answer,
            "source": answer_source
        })

    except Exception as error:

        error_text = str(error)

        if any(
            code in error_text
            for code in ["503", "504", "429"]
        ):
            friendly_message = (
                "VEXORA AI is experiencing high demand right now. "
                "Please wait a little and try again."
            )

        elif "Gemini API key" in error_text:
            friendly_message = (
                "Gemini API key is missing or unavailable. "
                "Please check your .env configuration."
            )

        else:
            friendly_message = (
                "Something went wrong while generating your response. "
                "Please check your configuration."
            )

        chat["messages"].append({
            "role": "assistant",
            "content": friendly_message,
            "source": "System"
        })

    chat["updated"] = datetime.now().timestamp()

    save_chats()


# =========================================================
# MESSAGE RENDERING
# =========================================================


def render_message(msg):

    if msg["role"] == "user":

        content = html.escape(
            msg["content"]
        ).replace("\n", "<br>")

        st.html(f"""
        <div class="message-row user-row">
            <div class="message user-message">
                <div class="message-label">YOU</div>
                {content}
            </div>
        </div>
        """)

    else:

        source = msg.get("source", "Previous Response")

        if source == "FAQ Knowledge Base":
            source_color = "#A6C9A8"
        elif source == "Gemini AI":
            source_color = "#D6B779"
        else:
            source_color = "#99979A"

        st.markdown(
            f"""
            <div class="message-row ai-row">
                <div class="message ai-message">
                    <div class="message-label">✦ VEXORA AI</div>
                    <div style="
                        display:inline-block;
                        padding:4px 9px;
                        margin-bottom:10px;
                        border:1px solid {source_color};
                        border-radius:20px;
                        color:{source_color};
                        font-size:9px;
                        font-weight:700;
                        letter-spacing:1px;
                    ">
                        {html.escape(source)}
                    </div>
            """,
            unsafe_allow_html=True
        )

        st.markdown(msg["content"])

        st.markdown(
            """
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )


# =========================================================
# MIDNIGHT BLACK + CHAMPAGNE GOLD THEME
# =========================================================

st.markdown("""
<style>

@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');

:root {
    --bg: #080808;
    --surface: #151515;
    --surface2: #202020;
    --gold: #D6B779;
    --gold-light: #F6E6B8;
    --gold-dark: #A98445;
    --text: #F4F0E8;
    --muted: #99979A;
    --border: #343239;
}

.stApp {
    background: var(--bg);
    color: var(--text);
    font-family: 'DM Sans', sans-serif;
}

header[data-testid="stHeader"] {
    background: transparent;
}

#MainMenu,
footer {
    visibility: hidden;
}

.block-container {
    max-width: 1080px;
    padding-top: 1.5rem;
    padding-bottom: 2rem;
}

/* SIDEBAR */

section[data-testid="stSidebar"] {
    background: #121212;
    border-right: 1px solid #292929;
}

section[data-testid="stSidebar"] > div {
    padding: 1rem .9rem;
}


/* PREMIUM VEXORA LOGIN */

.st-key-auth_card {
    width: 100%;
    max-width: 430px;
    margin: 7vh auto 0 !important;
    padding: 30px 32px 24px !important;
    background:
        radial-gradient(
            ellipse at top,
            rgba(214,183,121,.12),
            transparent 65%
        ),
        linear-gradient(145deg,#191712,#0B0B0A) !important;
    border: 1px solid #665438 !important;
    border-radius: 18px !important;
    box-shadow:
        0 15px 55px rgba(0,0,0,.65),
        0 0 25px rgba(214,183,121,.07);
}

.auth-logo {
    text-align: center;
    margin-bottom: 25px;
}

.auth-logo-symbol {
    width: 58px;
    height: 58px;
    margin: 0 auto 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    border: 1px solid #D6B779;
    border-radius: 17px;
    background: linear-gradient(145deg,#E9D4A5,#A98445);
    color: #17120A;
    font-size: 32px;
    font-weight: 800;
    box-shadow: 0 0 25px rgba(214,183,121,.15);
}

.auth-logo-name {
    color: #F6E6B8;
    font-family: 'Manrope',sans-serif;
    font-size: 21px;
    font-weight: 800;
    letter-spacing: 3px;
}

.auth-logo-tag {
    color: #B99B63;
    font-size: 9px;
    letter-spacing: 2.5px;
    margin-top: 7px;
}

.auth-heading {
    text-align: center;
    margin-bottom: 22px;
}

.auth-heading h2 {
    color: #F6E6B8;
    font-family: 'Manrope',sans-serif;
    font-size: 25px;
    font-weight: 800;
    margin-bottom: 7px;
}

.auth-heading p {
    color: #AAA39A;
    font-size: 12px;
}

.st-key-auth_card label {
    color: #E8DCC5 !important;
    font-size: 12px !important;
}

.st-key-auth_card input {
    min-height: 45px !important;
    background: #11110F !important;
    color: #F6F0E5 !important;
    border: 1px solid #494234 !important;
    border-radius: 10px !important;
    font-size: 13px !important;
}

.st-key-auth_card input:focus {
    border-color: #D6B779 !important;
    box-shadow: 0 0 0 1px #D6B779 !important;
}

/* ALL AUTH BUTTONS GOLD */

.st-key-auth_card button,
.st-key-auth_card [data-testid="stFormSubmitButton"] button {
    width: 100%;
    min-height: 44px !important;
    background: linear-gradient(110deg,#F6E6B8,#D6B779,#A98445) !important;
    color: #17130B !important;
    border: 1px solid #E8CE91 !important;
    border-radius: 10px !important;
    font-size: 12px !important;
    font-weight: 800 !important;
    letter-spacing: 1px !important;
    transition: .2s ease;
}

.st-key-auth_card button:hover {
    background: #FFF0C6 !important;
    border-color: #FFF0C6 !important;
    transform: translateY(-1px);
}

.auth-or {
    display: flex;
    align-items: center;
    gap: 12px;
    color: #A99B7F;
    font-size: 10px;
    margin: 16px 0;
}

.auth-or::before,
.auth-or::after {
    content: "";
    height: 1px;
    flex: 1;
    background: #494234;
}

.auth-footer {
    color: #8D877B;
    text-align: center;
    font-size: 9px;
    margin-top: 22px;
    letter-spacing: 1px;
}

.auth-footer span {
    color: #D6B779;
}

@media(max-width:700px) {
    .st-key-auth_card {
        max-width: 370px;
        padding: 23px 19px !important;
        margin-top: 3vh !important;
    }
}


/* ALL VEXORA BUTTONS - GOLD THEME */

.stButton > button,
.stFormSubmitButton > button {
    background: linear-gradient(
        115deg,
        #F6E6B8,
        #D6B779,
        #A98445
    ) !important;
    color: #17130B !important;
    border: 1px solid #D6B779 !important;
    border-radius: 10px !important;
    font-family: 'DM Sans',sans-serif;
    font-size: 12px;
    font-weight: 700;
    min-height: 40px;
    transition: all .2s ease;
}

.stButton > button:hover,
.stFormSubmitButton > button:hover {
    background: #FFF0C6 !important;
    color: #17130B !important;
    border-color: #FFF0C6 !important;
    transform: translateY(-1px);
}



/* =========================================
   SIDEBAR BRAND
   ========================================= */

.brand {
    display: flex;
    align-items: center;
    gap: 12px;
    margin: 5px 0 25px;
}

.brand-icon {
    width: 42px;
    height: 42px;
    border-radius: 11px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: linear-gradient(145deg, #E9D4A5, #B89556);
    color: #171717;
    font-size: 22px;
    font-weight: 800;
}

.brand-name {
    color: var(--text);
    font-family: 'Manrope', sans-serif;
    font-size: 18px;
    font-weight: 800;
    letter-spacing: 1px;
}

.brand-tag {
    color: var(--gold);
    font-size: 9px;
    letter-spacing: 1.5px;
    margin-top: 3px;
}

.side-label {
    color: var(--muted);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.7px;
    margin: 20px 0 10px;
}

/* =========================================
   HOME PAGE
   ========================================= */

.hero {
    text-align: center;
    padding: 75px 15px 35px;
}

.eyebrow {
    display: inline-block;
    color: var(--gold);
    background: rgba(214,183,121,.09);
    border: 1px solid rgba(214,183,121,.22);
    padding: 9px 17px;
    border-radius: 30px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 2px;
}

.hero h1 {
    font-family: 'Manrope', sans-serif;
    color: var(--text);
    font-size: clamp(40px, 6vw, 62px);
    font-weight: 800;
    letter-spacing: -2px;
    line-height: 1.15;
    margin: 22px 0 15px;
}

.hero h1 span,
.welcome-title span {
    background: linear-gradient(
        120deg,
        #E9D4A5,
        #B89556
    );
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}

.hero p {
    max-width: 540px;
    margin: auto;
    color: var(--muted);
    font-size: 13px;
    line-height: 1.9;
}

.status {
    display: inline-block;
    margin-top: 22px;
    padding: 9px 16px;
    background: #191A1F;
    border: 1px solid #303036;
    border-radius: 30px;
    color: #A6C9A8;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 1px;
}

.section-title {
    text-align: center;
    color: var(--gold);
    font-size: 10px;
    letter-spacing: 2.5px;
    font-weight: 700;
    margin: 28px 0 17px;
}

.feature {
    background: linear-gradient(145deg, #1D1E23, #17181C);
    border: 1px solid #303036;
    border-radius: 14px;
    padding: 22px;
    min-height: 150px;
    transition: all .25s ease;
}

.feature:hover {
    border-color: rgba(214,183,121,.55);
    transform: translateY(-3px);
}

.feature-icon {
    width: 38px;
    height: 38px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(214,183,121,.12);
    color: var(--gold);
    border-radius: 10px;
    font-size: 20px;
    margin-bottom: 13px;
}

.feature h3 {
    color: var(--text);
    font-size: 14px;
    font-weight: 700;
    margin: 0 0 8px;
}

.feature p {
    color: var(--muted);
    font-size: 12px;
    line-height: 1.8;
    margin: 0;
}

/* =========================================
   CHAT PAGE
   ========================================= */

.chat-header {
    padding: 5px 0 17px;
    border-bottom: 1px solid var(--border);
    margin-bottom: 20px;
}

.chat-header h3 {
    font-family: 'Manrope', sans-serif;
    color: var(--text);
    font-size: 21px;
    margin: 0;
}

.chat-header p {
    color: var(--muted);
    font-size: 11px;
    margin: 5px 0 0;
}

.welcome-section {
    max-width: 760px;
    margin: 0 auto;
    padding: 75px 15px 25px;
    text-align: center;
}

.welcome-label {
    display: inline-flex;
    align-items: center;
    gap: 9px;
    color: var(--gold);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 2.5px;
    margin-bottom: 20px;
}

.welcome-label .line {
    width: 24px;
    height: 1px;
    background: var(--gold);
}

.welcome-title {
    font-family: 'Manrope', sans-serif;
    font-size: clamp(35px, 5vw, 53px);
    font-weight: 800;
    line-height: 1.2;
    letter-spacing: -1.8px;
    color: var(--text);
    margin: 0;
}

.welcome-description {
    color: #96949A;
    font-size: 13px;
    line-height: 1.9;
    max-width: 480px;
    margin: 16px auto 0;
}

.welcome-divider {
    width: 45px;
    height: 2px;
    background: linear-gradient(90deg, #B89556, #E9D4A5);
    margin: 23px auto 20px;
    border-radius: 5px;
}

.suggestion-heading {
    color: #AAA5A0;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 2px;
    text-align: center;
    margin: 8px 0 13px;
}

/* CHAT MESSAGES */

.message-row {
    display: flex;
    width: 100%;
    margin: 17px 0;
}

.user-row {
    justify-content: flex-end;
}

.ai-row {
    justify-content: flex-start;
}

.message {
    max-width: 76%;
    padding: 13px 17px;
    border-radius: 14px;
    font-size: 13px;
    line-height: 1.85;
    overflow-wrap: anywhere;
}

.user-message {
    background: linear-gradient(135deg, #D6B779, #B89556);
    color: #171717;
    border-bottom-right-radius: 4px;
    font-weight: 500;
}

.ai-message {
    background: #1C1D22;
    color: #F0EDE6;
    border: 1px solid #34343B;
    border-bottom-left-radius: 4px;
}

.message-label {
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 1.4px;
    margin-bottom: 7px;
}

.ai-message .message-label {
    color: var(--gold);
}

/* =========================================
   CHAT INPUT
   ========================================= */

div[data-testid="stBottom"],
div[data-testid="stBottom"] > div {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}

div[data-testid="stChatInput"] {
    background: #202127 !important;
    border: 1px solid #3A3940 !important;
    border-radius: 13px !important;
}

div[data-testid="stChatInput"]:focus-within {
    border-color: var(--gold) !important;
}

div[data-testid="stChatInput"] textarea {
    color: var(--text) !important;
    background: transparent !important;
}

div[data-testid="stChatInput"] textarea::placeholder {
    color: #89868B !important;
}

div[data-testid="stChatInput"] button {
    color: var(--gold) !important;
    background: transparent !important;
}

/* =========================================
   SIDEBAR FOOTER
   ========================================= */

.sidebar-footer {
    border-top: 1px solid var(--border);
    padding: 16px 5px;
    margin-top: 25px;
}

.sidebar-footer strong {
    color: var(--gold);
    font-size: 11px;
    letter-spacing: 1.6px;
}

.sidebar-footer p {
    color: var(--muted);
    font-size: 10px;
    margin-top: 6px;
}

/* =========================================
   ALERTS AND INPUTS
   ========================================= */

div[data-testid="stAlert"] {
    background: #1D1E23;
    border: 1px solid #49413A;
    border-radius: 9px;
    color: #F4F0E8;
}

div[data-testid="stTextInput"] input {
    background: #202127 !important;
    color: var(--text) !important;
    border: 1px solid var(--border) !important;
    border-radius: 9px !important;
}

/* =========================================
   RESPONSIVE DESIGN
   ========================================= */

@media(max-width: 700px) {

    .auth-page {
        min-height: 76vh;
        padding: 12px;
    }

    .st-key-auth_card {
        max-width: 370px;
        padding: 21px 19px 18px !important;
    }

    .hero {
        padding-top: 45px;
    }

    .welcome-section {
        padding-top: 45px;
    }

    .message {
        max-width: 92%;
    }
}

/* SCROLLBAR */

::-webkit-scrollbar {
    width: 6px;
}

::-webkit-scrollbar-track {
    background: #101114;
}

::-webkit-scrollbar-thumb {
    background: #49413A;
    border-radius: 10px;
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# LOGIN / SIGNUP SCREEN
# =========================================================

if not st.session_state.authenticated:

    if supabase is None:

        st.markdown("""
        <div class="auth-page">
            <div style="text-align:center;">
                <h2 style="color:#E9D4A5;">VEXORA AI</h2>
                <p style="color:#999;">
                    Your intelligent companion
                </p>
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.error(
            "Supabase is not configured. Check SUPABASE_URL "
            "and SUPABASE_KEY in your .env file."
        )

        if supabase_error:
            st.code(supabase_error)

        st.stop()

    st.markdown(
        '<div class="auth-page">',
        unsafe_allow_html=True
    )

    with st.container(key="auth_card"):

        st.html("""
        <div class="auth-logo">
            <div class="auth-logo-symbol">V</div>
            <div class="auth-logo-name">VEXORA AI</div>
            <div class="auth-logo-tag">
                INTELLIGENCE REIMAGINED
            </div>
        </div>
        """)

        # LOGIN MODE

        if st.session_state.auth_mode == "login":

            st.markdown("""
            <div class="auth-heading">
                <h2>Welcome Back</h2>
                <p>Sign in to continue your journey.</p>
            </div>
            """, unsafe_allow_html=True)

            with st.form("vexora_login_form"):

                email = st.text_input(
                    "Email Address",
                    placeholder="Enter your email"
                )

                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password"
                )

                login_button = st.form_submit_button(
                    "LOGIN",
                    type="primary",
                    use_container_width=True
                )

            if login_button:

                if not email.strip() or not password:
                    st.warning(
                        "Please enter your email and password."
                    )

                else:
                    try:
                        response = (
                            supabase.auth.sign_in_with_password({
                                "email": email.strip(),
                                "password": password
                            })
                        )

                        if activate_user(response):

                            st.session_state.auth_success = (
                                "Welcome back to VEXORA AI!"
                            )

                            st.rerun()

                        else:
                            st.warning(
                                "Sign-in did not return an active session. "
                                "Please confirm your email if this is "
                                "a new account."
                            )

                    except Exception as error:
                        st.error(explain_auth_error(error))

            st.html('<div class="auth-or">OR</div>')

            if st.button(
                "SIGN UP",
                type="secondary",
                use_container_width=True,
                key="open_signup"
            ):
                st.session_state.auth_mode = "signup"
                st.rerun()

        # SIGNUP MODE

        else:

            st.markdown("""
            <div class="auth-heading">
                <h2>Create Account</h2>
                <p>Start your journey with VEXORA AI.</p>
            </div>
            """, unsafe_allow_html=True)

            with st.form("vexora_signup_form"):

                new_email = st.text_input(
                    "Email Address",
                    placeholder="Enter your email",
                    key="signup_email"
                )

                new_password = st.text_input(
                    "Create Password",
                    type="password",
                    placeholder="Create a password",
                    key="signup_password"
                )

                confirm_password = st.text_input(
                    "Confirm Password",
                    type="password",
                    placeholder="Confirm your password",
                    key="confirm_password"
                )

                signup_button = st.form_submit_button(
                    "CREATE ACCOUNT",
                    type="primary",
                    use_container_width=True
                )

            if signup_button:

                if not new_email.strip():
                    st.warning(
                        "Please enter your email address."
                    )

                elif (
                    "@" not in new_email
                    or "." not in new_email
                ):
                    st.warning(
                        "Please enter a valid email address."
                    )

                elif len(new_password) < 8:
                    st.warning(
                        "Password must contain at least 8 characters."
                    )

                elif new_password != confirm_password:
                    st.warning("Passwords do not match.")

                else:
                    try:
                        response = supabase.auth.sign_up({
    "email": new_email.strip(),
    "password": new_password,
    "options": {
        "email_redirect_to": "https://vexora-ai-37vgc4ss6kctb6qykerig5.streamlit.app"
    }
})

                        if activate_user(response):

                            st.success(
                                "Your account has been created!"
                            )

                            st.rerun()

                        else:

                            st.success(
                                "Your registration request was submitted."
                            )

                            st.info(
                                "Check your email for the Supabase "
                                "confirmation link. Verify your email, "
                                "then return here and sign in."
                            )

                    except Exception as error:
                        st.error(explain_auth_error(error))

            st.html('<div class="auth-or">OR</div>')

            if st.button(
                "BACK TO LOGIN",
                type="secondary",
                use_container_width=True,
                key="back_to_login"
            ):
                st.session_state.auth_mode = "login"
                st.rerun()

        st.html("""
        <div class="auth-footer">
            <span>✦</span> &nbsp;
            YOUR PERSONAL AI WORKSPACE
        </div>
        """)

    st.markdown('</div>', unsafe_allow_html=True)

    st.stop()


# =========================================================
# POST-LOGIN SUCCESS MESSAGE
# =========================================================

if st.session_state.auth_success:

    st.success(st.session_state.auth_success)
    st.session_state.auth_success = None


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    st.html("""
    <div class="brand">
        <div class="brand-icon">V</div>
        <div>
            <div class="brand-name">VEXORA AI</div>
            <div class="brand-tag">
                INTELLIGENCE REIMAGINED
            </div>
        </div>
    </div>
    """)

    if st.button(
        "＋  New conversation",
        type="primary",
        use_container_width=True
    ):
        new_chat()
        st.rerun()

    if st.button(
        "⌂  Home",
        use_container_width=True
    ):
        st.session_state.page = "home"
        st.session_state.active_chat = None
        st.rerun()

    st.markdown(
        '<div class="side-label">CONVERSATIONS</div>',
        unsafe_allow_html=True
    )

    search = st.text_input(
        "Search",
        placeholder="Search conversations...",
        label_visibility="collapsed"
    )

    chats = sorted(
        st.session_state.chats.items(),
        key=lambda item: (
            item[1].get("pinned", False),
            item[1].get("updated", 0)
        ),
        reverse=True
    )

    if search:
        chats = [
            item for item in chats
            if search.lower() in
            item[1].get("title", "").lower()
        ]

    if not chats:
        st.caption("No conversations yet.")

    for chat_id, chat_item in chats:

        col1, col2 = st.columns(
            [5, 1],
            gap="small"
        )

        with col1:

            title = chat_item.get(
                "title",
                "New conversation"
            )[:23]

            if chat_item.get("pinned", False):
                title = "📌 " + title

            if st.button(
                title,
                key=f"open_{chat_id}",
                use_container_width=True,
                type=(
                    "primary"
                    if st.session_state.active_chat == chat_id
                    else "secondary"
                )
            ):
                st.session_state.active_chat = chat_id
                st.session_state.page = "chat"
                st.rerun()

        with col2:

            with st.popover("⋮"):

                if st.button(
                    (
                        "Unpin"
                        if chat_item.get("pinned", False)
                        else "Pin"
                    ),
                    key=f"pin_{chat_id}",
                    use_container_width=True
                ):
                    chat_item["pinned"] = not chat_item.get(
                        "pinned", False
                    )

                    chat_item["updated"] = (
                        datetime.now().timestamp()
                    )

                    save_chats()
                    st.rerun()

                if st.button(
                    "Clear conversation",
                    key=f"clear_{chat_id}",
                    use_container_width=True
                ):
                    chat_item["messages"] = []
                    chat_item["title"] = "New conversation"
                    chat_item["updated"] = (
                        datetime.now().timestamp()
                    )

                    save_chats()
                    st.rerun()

                if st.button(
                    "Delete conversation",
                    key=f"delete_{chat_id}",
                    use_container_width=True
                ):
                    delete_cloud_chat(chat_id)

                    del st.session_state.chats[chat_id]

                    if st.session_state.active_chat == chat_id:
                        st.session_state.active_chat = None
                        st.session_state.page = "home"

                    save_chats()
                    st.rerun()

    st.markdown("---")

    st.caption(
        f"Signed in: {st.session_state.user_email}"
    )

    if st.button(
        "↪  Logout",
        use_container_width=True
    ):
        logout_user()

    st.html("""
    <div class="sidebar-footer">
        <strong>VEXORA AI</strong>
        <p>Intelligence Reimagined.</p>
    </div>
    """)


# =========================================================
# HOME PAGE
# =========================================================

if st.session_state.page == "home":

    st.html("""
    <div class="hero">

        <div class="eyebrow">
            YOUR INTELLIGENT COMPANION
        </div>

        <h1>
            Think Beyond.<br>
            <span>Discover More.</span>
        </h1>

        <p>
            Welcome to VEXORA AI — a modern space designed to help you
            explore ideas, understand concepts and discover new possibilities.
        </p>

        <div class="status">
            ● &nbsp; SYSTEM READY
        </div>

    </div>
    """)

    st.markdown(
        '<div class="section-title">EXPLORE VEXORA AI</div>',
        unsafe_allow_html=True
    )

    c1, c2, c3 = st.columns(
        3,
        gap="medium"
    )

    with c1:
        st.html("""
        <div class="feature">
            <div class="feature-icon">✧</div>
            <h3>Smart Learning</h3>
            <p>
                Understand concepts and strengthen your knowledge
                with simple explanations.
            </p>
        </div>
        """)

    with c2:
        st.html("""
        <div class="feature">
            <div class="feature-icon">⌘</div>
            <h3>Explore Ideas</h3>
            <p>
                Discover information and develop creative thinking
                through exploration.
            </p>
        </div>
        """)

    with c3:
        st.html("""
        <div class="feature">
            <div class="feature-icon">↗</div>
            <h3>Career Guidance</h3>
            <p>
                Explore technical skills, projects and future
                learning opportunities.
            </p>
        </div>
        """)

    st.markdown(
        '<div class="section-title">READY TO BEGIN?</div>',
        unsafe_allow_html=True
    )

    _, center, _ = st.columns([1, 1.5, 1])

    with center:

        if st.button(
            "Start a conversation  →",
            type="primary",
            use_container_width=True
        ):
            new_chat()
            st.rerun()


# =========================================================
# CHAT PAGE
# =========================================================

elif st.session_state.page == "chat":

    chat = get_chat()

    if chat is None:
        st.session_state.page = "home"
        st.rerun()

    st.html("""
    <div class="chat-header">
        <h3>VEXORA AI</h3>
        <p>
            Your intelligent companion · Powered by Gemini AI
        </p>
    </div>
    """)

    if not chat["messages"]:

        st.html("""
        <div class="welcome-section">

            <div class="welcome-label">
                <span class="line"></span>
                <span>WELCOME TO VEXORA</span>
                <span class="line"></span>
            </div>

            <h1 class="welcome-title">
                Ideas begin with<br>
                <span>a conversation.</span>
            </h1>

            <p class="welcome-description">
                Explore knowledge, discover new perspectives and turn your
                curiosity into understanding. Your next idea starts here.
            </p>

            <div class="welcome-divider"></div>

        </div>
        """)

        st.markdown(
            '<div class="suggestion-heading">'
            'TRY ASKING SOMETHING'
            '</div>',
            unsafe_allow_html=True
        )

        p1, p2, p3 = st.columns(
            3,
            gap="small"
        )

        with p1:

            if st.button(
                "✧  Explain Python basics",
                key="suggest_python",
                use_container_width=True
            ):
                send_message(
                    chat,
                    "Explain Python basics"
                )
                st.rerun()

        with p2:

            if st.button(
                "⌘  Java OOP concepts",
                key="suggest_java",
                use_container_width=True
            ):
                send_message(
                    chat,
                    "Explain Java OOP concepts"
                )
                st.rerun()

        with p3:

            if st.button(
                "◈  What is Artificial Intelligence?",
                key="suggest_ai",
                use_container_width=True
            ):
                send_message(
                    chat,
                    "What is Artificial Intelligence?"
                )
                st.rerun()

    for msg in chat["messages"]:
        render_message(msg)

    prompt = st.chat_input(
        "Message VEXORA AI..."
    )

    if prompt:
        send_message(chat, prompt)
        st.rerun()
