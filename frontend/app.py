import base64
import json
import os
import re
import sys
import uuid
from pathlib import Path
from datetime import datetime

import requests
import streamlit as st
import streamlit.components.v1 as components
from streamlit.errors import StreamlitSecretNotFoundError
from streamlit_mic_recorder import speech_to_text

# Project imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend import database


API_URL = os.environ.get("ARIA_API_URL", "http://127.0.0.1:8000")
AURA_SKINCARE_PHOTO = (
    Path(__file__).resolve().parent
    / "assets"
    / "skincare-still-life.jpg"
)
AURA_SKINCARE_PHOTO_DATA = base64.b64encode(
    AURA_SKINCARE_PHOTO.read_bytes()
).decode("ascii")


def get_runtime_setting(name, default=None):
    if name in os.environ:
        return os.environ[name]

    try:
        return st.secrets.get(name, default)
    except StreamlitSecretNotFoundError:
        return default


# -----------------------------------
# PAGE CONFIGURATION
# -----------------------------------

st.set_page_config(
    page_title="Aria | Aura Skincare",
    page_icon="🌿",
    layout="wide"
)

API_URL = get_runtime_setting("ARIA_API_URL", API_URL).rstrip("/")

st.markdown(
    """
    <style>
    :root {
        --aura-ink: #263b31;
        --aura-green: #42634d;
        --aura-green-dark: #304c39;
        --aura-cream: #f7f6f0;
        --aura-paper: #fffefa;
        --aura-border: #e5e8df;
        --aura-muted: #59675d;
        --aura-gold: #b89a68;
    }

    [data-testid="stAppViewContainer"] {
        --primary-color: var(--aura-green);
        --background-color: var(--aura-cream);
        --secondary-background-color: #eef1e9;
        --text-color: var(--aura-ink);
        background:
            radial-gradient(ellipse at 92% 3%, #edf1e8 0, transparent 34%),
            var(--aura-cream);
        color: var(--aura-ink);
    }

    [data-testid="stHeader"] {
        background: rgba(247, 246, 240, 0.88);
    }

    [data-testid="stAppViewContainer"] .main .block-container {
        max-width: 1260px;
        padding-top: 2rem;
        padding-bottom: 4rem;
    }

    [data-testid="stSidebar"] {
        background: #eef1e9;
        border-right: 1px solid var(--aura-border);
    }

    [data-testid="stSidebar"] > div:first-child {
        background: transparent;
    }

    h1, h2, h3 {
        color: var(--aura-ink) !important;
        font-family: Georgia, "Times New Roman", serif !important;
        letter-spacing: -0.025em;
    }

    [data-testid="stAppViewContainer"] p,
    [data-testid="stAppViewContainer"] label,
    [data-testid="stCaptionContainer"] {
        color: var(--aura-muted) !important;
    }

    .aura-sidebar-brand {
        display: flex;
        align-items: center;
        gap: 0.75rem;
        margin: 0.35rem 0 0.35rem;
    }

    .aura-sidebar-mark {
        display: grid;
        width: 2.65rem;
        height: 2.65rem;
        place-items: center;
        border-radius: 50%;
        background: var(--aura-green);
        color: white;
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.4rem;
    }

    .aura-sidebar-name {
        color: var(--aura-ink);
        font-size: 1.15rem;
        font-weight: 700;
        letter-spacing: 0.18em;
    }

    .aura-sidebar-tagline {
        color: var(--aura-muted);
        font-size: 0.62rem;
        letter-spacing: 0.13em;
    }

    .aura-hero {
        position: relative;
        overflow: hidden;
        height: 100%;
        min-height: 320px;
        margin: 0.25rem 0 1.5rem;
        padding: clamp(1.7rem, 4vw, 3.2rem);
        border: 1px solid #e6e8df;
        border-radius: 1.5rem;
        background-color: #fffefa;
        background-size: auto, auto 100%;
        background-position: center, right center;
        background-repeat: no-repeat;
        box-shadow: 0 16px 42px rgba(48, 76, 57, 0.07);
    }

    .aura-hero-content {
        position: relative;
        z-index: 1;
        max-width: 70%;
    }

    .aura-hero-kicker {
        margin-bottom: 0.75rem;
        color: var(--aura-green);
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.18em;
        text-transform: uppercase;
    }

    .aura-hero h1 {
        max-width: 760px;
        margin: 0;
        color: var(--aura-ink) !important;
        font-family: Georgia, "Times New Roman", serif !important;
        font-size: clamp(2rem, 4.5vw, 3.35rem);
        font-weight: 500;
        line-height: 1.12;
    }

    .aura-hero-copy {
        max-width: 620px;
        margin: 0.85rem 0 0;
        color: #536357 !important;
        font-size: 1.02rem;
        line-height: 1.65;
    }

    div[data-testid="stButton"] > button {
        min-height: 2.7rem;
        border: 1px solid var(--aura-green);
        border-radius: 999px;
        background: var(--aura-green);
        color: white !important;
        font-weight: 600;
        transition: background 120ms ease, border-color 120ms ease, transform 120ms ease;
    }

    div[data-testid="stButton"] > button:hover {
        border-color: var(--aura-green-dark);
        background: var(--aura-green-dark);
        color: white !important;
        transform: translateY(-1px);
    }

    div[data-testid="stButton"] > button:focus:not(:active) {
        border-color: var(--aura-gold);
        color: white !important;
        box-shadow: 0 0 0 0.2rem rgba(184, 154, 104, 0.22);
    }

    div[data-testid="stButton"] > button p {
        color: white !important;
    }

    input, textarea, [data-baseweb="select"] > div {
        border-color: var(--aura-border) !important;
        border-radius: 0.75rem !important;
        background-color: var(--aura-paper) !important;
        color: var(--aura-ink) !important;
    }

    input::placeholder, textarea::placeholder {
        color: #89958b !important;
        opacity: 1;
    }

    [data-baseweb="select"] span,
    [data-baseweb="select"] input {
        color: var(--aura-ink) !important;
    }

    [data-testid="stChatMessage"] {
        border: 1px solid var(--aura-border);
        border-radius: 1rem;
        background: rgba(255, 254, 250, 0.86);
        box-shadow: 0 5px 16px rgba(38, 59, 49, 0.035);
    }

    [data-testid="stChatMessage"] p,
    [data-testid="stExpander"] p,
    [data-testid="stRadio"] label p {
        color: var(--aura-ink) !important;
    }

    [data-testid="stExpander"] {
        overflow: hidden;
        border: 1px solid var(--aura-border);
        border-radius: 1rem;
        background: rgba(255, 254, 250, 0.76);
    }

    @media (max-width: 700px) {
        [data-testid="stAppViewContainer"] .main .block-container {
            padding: 1rem 1rem 3rem;
        }

        .aura-hero {
            border-radius: 1.1rem;
        }

        .aura-hero-content {
            max-width: 76%;
        }

    }
    </style>
    """,
    unsafe_allow_html=True
)

st.markdown(
    f"""
    <style>
    [data-testid="stAppViewContainer"] {{
        background:
            linear-gradient(
                rgba(247, 246, 240, 0.88),
                rgba(247, 246, 240, 0.88)
            ),
            url("data:image/jpeg;base64,{AURA_SKINCARE_PHOTO_DATA}");
        background-size: cover;
        background-position: center top;
        background-repeat: no-repeat;
        background-attachment: fixed;
    }}
    </style>
    """,
    unsafe_allow_html=True
)


# -----------------------------------
# API HELPERS
# -----------------------------------

def get_settings():
    try:
        response = requests.get(
            f"{API_URL}/manager-settings",
            timeout=5
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        return None


def save_settings(data):
    try:
        response = requests.post(
            f"{API_URL}/manager-settings",
            json=data,
            timeout=10
        )
        response.raise_for_status()
        return True, response.json()

    except requests.RequestException as error:
        return False, str(error)


def check_backend():
    try:
        response = requests.get(
            f"{API_URL}/health",
            timeout=3
        )
        response.raise_for_status()
        return True

    except requests.RequestException:
        return False


# -----------------------------------
# TEXT TO SPEECH
# -----------------------------------

def render_voice_player(
    text,
    language="en-IN",
    speech_rate=1.0
):
    safe_text = json.dumps(
        str(text),
        ensure_ascii=False
    ).replace("<", "\\u003c")

    safe_language = json.dumps(language)
    safe_rate = max(0.5, min(float(speech_rate), 2.0))

    components.html(
        f"""
        <div style="font-family:Arial;padding:8px 0;">
            <button id="ariaSpeak"
                style="padding:11px 18px;border-radius:8px;
                border:0;background:#2563eb;color:white;
                cursor:pointer;margin-right:8px;">
                🔊 Listen to Aria
            </button>

            <button id="ariaStop"
                style="padding:11px 18px;border-radius:8px;
                border:0;background:#dc2626;color:white;
                cursor:pointer;">
                ⏹ Stop Voice
            </button>

            <p id="ariaVoiceStatus"
                style="font-size:12px;color:gray;">
                Ready to speak
            </p>
        </div>

        <script>
        (() => {{
            const text = {safe_text};
            const language = {safe_language};
            const rate = {safe_rate};

            const speakButton =
                document.getElementById("ariaSpeak");
            const stopButton =
                document.getElementById("ariaStop");
            const status =
                document.getElementById("ariaVoiceStatus");

            function getVoice(lang) {{
                const voices =
                    window.speechSynthesis.getVoices();

                return voices.find(
                    v => v.lang.toLowerCase() === lang.toLowerCase()
                ) || voices.find(
                    v => v.lang.toLowerCase().startsWith(
                        lang.split("-")[0].toLowerCase()
                    )
                ) || null;
            }}

            function splitText(value) {{
                const sentences = value.match(
                    /[^.!?।]+[.!?।]?/g
                ) || [value];

                const chunks = [];
                let current = "";

                for (const sentence of sentences) {{
                    const part = sentence.trim();
                    if (!part) continue;

                    if ((current + " " + part).length > 180) {{
                        if (current) chunks.push(current);
                        current = part;
                    }} else {{
                        current = current
                            ? current + " " + part
                            : part;
                    }}
                }}

                if (current) chunks.push(current);
                return chunks;
            }}

            function speakChunks() {{
                const chunks = splitText(text);
                let index = 0;

                function next() {{
                    if (index >= chunks.length) {{
                        status.innerText = "Speech completed.";
                        return;
                    }}

                    const chunk = chunks[index++];

                    let lang = language;

                    if (language === "en-IN" &&
                        /[\\u0900-\\u097F]/.test(chunk)) {{
                        lang = "hi-IN";
                    }}

                    const voice = getVoice(lang);
                    const speech =
                        new SpeechSynthesisUtterance(chunk);

                    speech.lang = voice ? voice.lang : lang;
                    speech.rate = rate;
                    speech.pitch = 1;

                    if (voice) speech.voice = voice;

                    speech.onstart = () => {{
                        status.innerText =
                            "🔊 Aria is speaking...";
                    }};

                    speech.onend = next;

                    speech.onerror = (event) => {{
                        status.innerText =
                            "Speech error: " + event.error;
                    }};

                    window.speechSynthesis.speak(speech);
                }}

                next();
            }}

            speakButton.onclick = () => {{
                if (!("speechSynthesis" in window)) {{
                    status.innerText =
                        "Speech is not supported by this browser.";
                    return;
                }}

                window.speechSynthesis.cancel();

                if (!window.speechSynthesis.getVoices().length) {{
                    status.innerText = "Loading voices...";
                    window.speechSynthesis.onvoiceschanged =
                        speakChunks;
                }} else {{
                    speakChunks();
                }}
            }};

            stopButton.onclick = () => {{
                window.speechSynthesis.cancel();
                status.innerText = "Speech stopped.";
            }};
        }})();
        </script>
        """,
        height=110
    )

# -----------------------------------
# SESSION STATE
# -----------------------------------

defaults = {
    "call_active": False,
    "call_id": None,
    "call_start_time": None,
    "call_end_time": None,
    "call_mode": "browser",
    "phone_call_sid": None,
    "messages": [],
    "last_answer": None
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# -----------------------------------
# SIDEBAR
# -----------------------------------

st.sidebar.markdown(
    """
    <div class="aura-sidebar-brand">
        <div class="aura-sidebar-mark">A</div>
        <div>
            <div class="aura-sidebar-name">AURA</div>
            <div class="aura-sidebar-tagline">SKINCARE · CUSTOMER CARE</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)
st.sidebar.caption("Aria · AI skincare assistant")

page = st.sidebar.radio(
    "Navigation",
    ["Customer Chat", "Manager Dashboard"]
)


# -----------------------------------
# CUSTOMER CHAT
# -----------------------------------

if page == "Customer Chat":

    st.markdown(
        f"""
            <section class="aura-hero" style="background-image:
                linear-gradient(
                    90deg,
                    rgba(255, 254, 250, 0.98) 0%,
                    rgba(255, 254, 250, 0.94) 42%,
                    rgba(255, 254, 250, 0.64) 68%,
                    rgba(255, 254, 250, 0.18) 100%
                ),
                url('data:image/jpeg;base64,{AURA_SKINCARE_PHOTO_DATA}');">
                <div class="aura-hero-content">
                <div class="aura-hero-kicker">Aura Skincare · Customer Care</div>
                <h1>Thoughtful care, one conversation at a time.</h1>
                <p class="aura-hero-copy">
                    Meet Aria, your skincare support assistant. Ask about products,
                    orders, delivery, or our care policies.
                </p>
                </div>
            </section>
        """,
        unsafe_allow_html=True
    )

    st.subheader("🎙️ Voice Conversation")

    # Backend status
    if check_backend():
        st.success("Backend connected")
    else:
        st.error(
            "Backend not connected. Start FastAPI locally or configure "
            "ARIA_API_URL to your deployed API."
        )

    # Load manager settings
    settings = get_settings()

    if settings is None:
        settings = {
            "speech_rate": 1.0,
            "language": "auto"
        }

    # --------------------------------
    # CALL CONTROLS
    # --------------------------------

    call_type = st.radio(
        "Call type",
        ["Browser microphone", "Phone call"],
        horizontal=True,
        disabled=st.session_state.call_active,
        key="call_type"
    )
    phone_number = None
    if call_type == "Phone call":
        phone_number = st.text_input(
            "Phone number to call (E.164 format)",
            placeholder="+14155550123",
            disabled=st.session_state.call_active,
            help="Include the country code, for example +1 or +91."
        )

    col1, col2 = st.columns(2)

    with col1:

        if st.button(
            (
                "📞 Start Phone Call"
                if call_type == "Phone call"
                else "📞 Start Browser Call"
            ),
            disabled=st.session_state.call_active,
            use_container_width=True,
            key="start_call_button"
        ):

            if call_type == "Phone call":
                phone_api_key = get_runtime_setting("ARIA_PHONE_API_KEY")
                if not phone_api_key:
                    st.error(
                        "Set ARIA_PHONE_API_KEY in Streamlit Secrets or the "
                        "environment after configuring Twilio."
                    )
                elif not phone_number or not re.fullmatch(
                    r"\+[1-9]\d{7,14}",
                    phone_number.strip()
                ):
                    st.warning(
                        "Enter a valid E.164 phone number, including "
                        "the country code."
                    )
                else:
                    try:
                        response = requests.post(
                            f"{API_URL}/telephony/twilio/outbound",
                            headers={
                                "Authorization": f"Bearer {phone_api_key}"
                            },
                            json={
                                "phone_number": phone_number.strip()
                            },
                            timeout=30
                        )

                        if response.status_code >= 400:
                            detail = response.json().get(
                                "detail",
                                "Phone call could not be started."
                            )
                            st.error(f"Could not start phone call: {detail}")
                        else:
                            result = response.json()
                            st.session_state.call_active = True
                            st.session_state.call_id = result["call_id"]
                            st.session_state.phone_call_sid = result["call_sid"]
                            st.session_state.call_mode = "phone"
                            st.session_state.call_start_time = (
                                datetime.now()
                                .astimezone()
                                .isoformat(timespec="seconds")
                            )
                            st.session_state.call_end_time = None
                            st.session_state.messages = []
                            st.session_state.last_answer = None
                            st.info(
                                "Calling your phone. Answer it to talk to Aria."
                            )
                            st.rerun()

                    except requests.RequestException as error:
                        st.error(f"Could not start phone call: {error}")

            else:
                new_call_id = (
                    "CALL-" +
                    uuid.uuid4().hex[:8].upper()
                )

                try:
                    database.start_call(
                        new_call_id,
                        language="auto"
                    )

                    st.session_state.call_active = True
                    st.session_state.call_id = new_call_id
                    st.session_state.call_mode = "browser"
                    st.session_state.phone_call_sid = None

                    st.session_state.call_start_time = (
                        datetime.now()
                        .astimezone()
                        .isoformat(timespec="seconds")
                    )

                    st.session_state.call_end_time = None
                    st.session_state.messages = []
                    st.session_state.last_answer = None

                    st.rerun()

                except Exception as error:
                    st.error(f"Could not start call: {error}")

    with col2:

        if st.button(
            "🔴 End Call",
            disabled=not st.session_state.call_active,
            use_container_width=True
        ):

            try:
                if st.session_state.call_mode == "phone":
                    phone_api_key = get_runtime_setting("ARIA_PHONE_API_KEY")
                    if not phone_api_key:
                        st.error(
                            "Set ARIA_PHONE_API_KEY in Streamlit Secrets or "
                            "the environment to end this phone call."
                        )
                        response = None
                    else:
                        response = requests.post(
                            (
                                f"{API_URL}/telephony/twilio/call/"
                                f"{st.session_state.phone_call_sid}/hangup"
                            ),
                            headers={
                                "Authorization": f"Bearer {phone_api_key}"
                            },
                            timeout=15
                        )
                        response.raise_for_status()
                else:
                    transcript = "\n".join(
                        [
                            f"{message['role']}: {message['content']}"
                            for message in st.session_state.messages
                        ]
                    )

                    response = requests.post(
                        f"{API_URL}/end-call/{st.session_state.call_id}",
                        json={
                            "summary": transcript[:2000]
                        },
                        timeout=15
                    )
                    response.raise_for_status()

                if response is not None:
                    st.session_state.call_active = False

                    st.session_state.call_end_time = (
                        datetime.now()
                        .astimezone()
                        .isoformat(timespec="seconds")
                    )

                    st.session_state.phone_call_sid = None
                    st.success("Call ended.")

                    st.rerun()

            except requests.RequestException as error:
                st.error(
                    f"Could not complete call: {error}"
                )

    # --------------------------------
    # CALL STATUS
    # --------------------------------

    if st.session_state.call_active:
        if st.session_state.call_mode == "phone":
            st.success("📱 Phone call is in progress")
            st.info(
                "Answer and speak on your phone. The computer microphone "
                "is not used for this call."
            )
        else:
            st.success("🟢 Call is ACTIVE")
    else:
        st.info("⚪ Call is NOT ACTIVE")

    if st.session_state.call_id:

        st.caption(
            f"Call ID: {st.session_state.call_id}"
        )

        st.caption(
            f"Started: {st.session_state.call_start_time}"
        )

    if st.session_state.call_end_time:

        st.caption(
            f"Ended: {st.session_state.call_end_time}"
        )

    st.divider()

    # --------------------------------
    # ASSESSMENT SAMPLE DATA
    # --------------------------------

    with st.expander("Sample orders and phone digits", expanded=False):
        try:
            demo_response = requests.get(
                f"{API_URL}/demo/orders",
                timeout=5
            )
            demo_response.raise_for_status()
            demo_orders = demo_response.json()["orders"]

            st.dataframe(
                [
                    {
                        "Order": order["order_id"],
                        "Customer": order["customer_name"],
                        "Phone last 4": order["phone_last4"],
                        "Item": order["product_name"],
                        "Value (₹)": order["order_value"],
                        "Payment": order["payment_method"],
                        "Status": order["status"],
                        "Notes": order["notes"],
                    }
                    for order in demo_orders
                ],
                use_container_width=True,
                hide_index=True,
            )

            if st.button("Reset demo data", use_container_width=True):
                reset_response = requests.post(
                    f"{API_URL}/demo/reset",
                    timeout=10
                )
                reset_response.raise_for_status()
                st.success("Original assessment orders restored.")
                st.rerun()

        except requests.RequestException as error:
            st.error(
                f"Could not load sample orders: {error}"
            )

    # --------------------------------
    # ORDER MANAGEMENT
    # --------------------------------

    with st.expander("📦 Customer Order Management", expanded=False):

        st.write("Verify a customer and manage their order.")

        order_id = st.text_input(
            "Order ID",
            placeholder="Example: ORD-103",
            key="order_management_id"
        )

        phone_last4 = st.text_input(
            "Registered phone - last 4 digits",
            max_chars=4,
            type="password",
            key="order_management_phone"
        )

        # Verify and check order
        if st.button("🔍 Verify & Check Order", key="verify_order_button"):

            if not order_id.strip():
                st.warning("Please enter an order ID.")

            elif not phone_last4.isdigit() or len(phone_last4) != 4:
                st.warning("Enter exactly 4 phone digits.")

            else:
                try:
                    response = requests.get(
                        f"{API_URL}/orders/{order_id.strip()}",
                        params={"phone_last4": phone_last4},
                        timeout=10
                    )

                    if response.status_code == 401:
                        st.error("Customer verification failed.")

                    else:
                        response.raise_for_status()
                        order = response.json()["order"]

                        st.session_state.verified_order = order

                        st.success("Customer verified successfully!")

                        st.write("**Order ID:**", order["order_id"])
                        st.write("**Product:**", order["product_name"])
                        st.write("**Status:**", order["status"])
                        st.write(
                            "**Days since order:**",
                            order["days_since_order"]
                        )

                        if st.session_state.call_active:
                            database.add_tool_event(
                                st.session_state.call_id,
                                "get_order_details",
                                order["order_id"],
                                "Customer verified and order details retrieved"
                            )

                except requests.RequestException as error:
                    st.error(f"Order lookup failed: {error}")

        st.divider()

        st.subheader("Cancellation")

        confirmed = st.checkbox(
            "I explicitly confirm that I want to cancel this order.",
            key="confirm_order_cancellation"
        )

        if st.button(
            "❌ Confirm Order Cancellation",
            disabled=not confirmed,
            key="cancel_order_button"
        ):

            if not order_id.strip():
                st.warning("Enter the order ID.")

            elif not phone_last4.isdigit() or len(phone_last4) != 4:
                st.warning("Enter exactly 4 phone digits.")

            else:
                try:
                    response = requests.post(
                        f"{API_URL}/cancel-order",
                        json={
                            "order_id": order_id.strip(),
                            "phone_last4": phone_last4,
                            "confirmed": True
                        },
                        timeout=10
                    )

                    if response.status_code == 401:
                        st.error("Customer verification failed.")

                    elif response.status_code == 400:
                        st.error(response.json().get("detail", "Cancellation rejected."))

                    else:
                        response.raise_for_status()
                        result = response.json()

                        if result.get("success"):
                            st.success("Order successfully cancelled!")

                            st.session_state.verified_order = None

                            if st.session_state.call_active:
                                database.add_tool_event(
                                    st.session_state.call_id,
                                    "cancel_order",
                                    order_id.strip(),
                                    "Cancellation successful"
                                )

                        else:
                            st.error(
                                result.get(
                                    "message",
                                    "Cancellation unsuccessful."
                                )
                            )

                except requests.RequestException as error:
                    st.error(f"Cancellation failed: {error}")

    # --------------------------------
    # LANGUAGE SELECTION
    # --------------------------------

    speech_language = st.selectbox(
        "🎙️ Choose speaking language",
        ["English", "Hindi", "Hinglish"],
        key="speech_language"
    )

    language_code = {
        "English": "en-IN",
        "Hindi": "hi-IN",
        "Hinglish": "en-IN"
    }

    selected_language = language_code[speech_language]

    speech_rate = float(
        settings.get("speech_rate", 1.0)
    )

    st.caption(
        f"Voice speed: {speech_rate:.1f}x"
    )

    if speech_language == "Hinglish":
        st.caption(
            "Hinglish uses English speech recognition "
            "as a best-effort mixed-language setting."
        )

    # --------------------------------
    # DISPLAY CONVERSATION
    # --------------------------------

    st.subheader("💬 Conversation")

    for message in st.session_state.messages:

        with st.chat_message(message["role"]):
            st.write(message["content"])

    phone_call_active = (
        st.session_state.call_active
        and st.session_state.call_mode == "phone"
    )

    # --------------------------------
    # TEXT INPUT
    # --------------------------------

    user_input = None
    if not phone_call_active:
        user_input = st.chat_input(
            "Type your message here..."
        )

    # --------------------------------
    # MICROPHONE INPUT
    # --------------------------------

    if not phone_call_active:
        st.markdown("### 🎤 Speak to Aria")

        voice_input = speech_to_text(
            language=selected_language,
            start_prompt="🎙️ Start Speaking",
            stop_prompt="⏹️ Stop Recording",
            just_once=True,
            key="aria_voice_input"
        )

        if voice_input:
            user_input = voice_input

            st.success(
                f"Voice recognized: {voice_input}"
            )

    # --------------------------------
    # SEND MESSAGE TO BACKEND
    # --------------------------------

    if user_input:

        st.session_state.messages.append({
            "role": "user",
            "content": user_input
        })

        if st.session_state.call_active:

            database.add_call_message(
                st.session_state.call_id,
                "user",
                user_input
            )

        with st.chat_message("user"):
            st.write(user_input)

        try:

            with st.chat_message("assistant"):

                with st.spinner("Aria is thinking..."):

                    response = requests.post(
                        f"{API_URL}/chat",
                        json={
                            "message": user_input
                        },
                        timeout=180
                    )

                    response.raise_for_status()

                    result = response.json()

                    answer = result.get(
                        "response",
                        result.get(
                            "message",
                            "No response received."
                        )
                    )

                    st.write(answer)

                    st.caption(
                        f"Response mode: {result.get('mode', 'unknown')}"
                    )

                    if result.get("mode") == "provider-error":
                        reason = result.get("reason", "Gemini request failed.")
                        st.warning(
                            "AI generation failed. Check the backend's "
                            "GEMINI_API_KEY, model access, quota, and Render "
                            f"logs. Diagnostic: {reason}"
                        )

            st.session_state.messages.append({
                "role": "assistant",
                "content": answer
            })

            st.session_state.last_answer = answer

            if st.session_state.call_active:

                database.add_call_message(
                    st.session_state.call_id,
                    "assistant",
                    answer
                )

        except requests.RequestException as error:

            st.error(f"Chat error: {error}")

        except Exception as error:

            st.error(f"Unexpected error: {error}")

    # --------------------------------
    # VOICE PLAYER
    # --------------------------------

    if st.session_state.last_answer:

        st.divider()

        st.subheader("🔊 Aria Voice Response")

        render_voice_player(
            st.session_state.last_answer,
            language=selected_language,
            speech_rate=speech_rate
        )

    # --------------------------------
    # CLEAR CONVERSATION
    # --------------------------------

    if st.button("🗑️ Clear Conversation"):

        st.session_state.messages = []
        st.session_state.last_answer = None

        st.rerun()


# -----------------------------------
# MANAGER DASHBOARD
# -----------------------------------

elif page == "Manager Dashboard":

    st.title("⚙️ Manager Dashboard")

    st.write(
        "Manage Aria's customer-support behaviour."
    )

    settings = get_settings()

    if settings is None:

        st.error(
            "Cannot connect to backend. "
            "Start FastAPI first."
        )

    else:

        with st.form("manager_settings_form"):

            st.subheader("Language and Voice")

            language_options = [
                "auto",
                "English",
                "Hindi",
                "Hinglish"
            ]

            voice_options = ["default"]

            tone_options = [
                "friendly",
                "professional",
                "formal",
                "casual"
            ]

            length_options = [
                "short",
                "medium",
                "long"
            ]

            language = st.selectbox(
                "Language",
                language_options,
                index=language_options.index(
                    settings["language"]
                )
            )

            voice = st.selectbox(
                "Voice",
                voice_options,
                index=0
            )

            speech_rate = st.slider(
                "Speech Speed",
                min_value=0.5,
                max_value=2.0,
                value=float(settings["speech_rate"]),
                step=0.1
            )

            st.subheader("Response Behaviour")

            tone = st.selectbox(
                "Tone",
                tone_options,
                index=tone_options.index(
                    settings["tone"]
                )
            )

            response_length = st.selectbox(
                "Response Length",
                length_options,
                index=length_options.index(
                    settings["response_length"]
                )
            )

            custom_instructions = st.text_area(
                "Custom Instructions",
                value=settings["custom_instructions"],
                height=150,
                placeholder=(
                    "Enter additional instructions for Aria..."
                )
            )

            submitted = st.form_submit_button(
                "Save Manager Settings",
                use_container_width=True
            )

            if submitted:

                new_settings = {
                    "language": language,
                    "voice_name": voice,
                    "speech_rate": speech_rate,
                    "tone": tone,
                    "response_length": response_length,
                    "custom_instructions": custom_instructions
                }

                success, result = save_settings(
                    new_settings
                )

                if success:

                    st.success(
                        "Manager settings saved successfully!"
                    )

                    st.rerun()

                else:

                    st.error(
                        f"Could not save settings: {result}"
                    )

        # --------------------------------
        # CURRENT CONFIGURATION
        # --------------------------------

        st.divider()

        st.subheader("Current Configuration")

        st.json(settings)

        # --------------------------------
        # CALL HISTORY
        # --------------------------------

        st.divider()

        st.subheader("📞 Call History")

        try:

            call_history = database.get_call_history(
                limit=100
            )

            if not call_history:

                st.info("No calls recorded yet.")

            else:

                st.write(
                    f"Total calls: {len(call_history)}"
                )

                call_options = {
                    call["call_id"]: call["call_id"]
                    for call in call_history
                }

                selected_call = st.selectbox(
                    "Select a call to view transcript",
                    options=list(call_options.keys())
                )

                if selected_call:

                    details = database.get_call_details(
                        selected_call
                    )

                    if details:

                        call = details["call"]
                        messages = details["messages"]

                        st.markdown(
                            "### 📊 Call Quality Score"
                        )

                        if call["quality_score"] is not None:

                            st.metric(
                                "Quality Score",
                                f"{call['quality_score']}/100"
                            )

                            st.write(
                                "Quality Flags:",
                                call["quality_flags"]
                            )

                        else:

                            st.info(
                                "Quality score has not been calculated yet."
                            )

                        st.markdown("### Call Details")

                        st.write("**Call ID:**", call["call_id"])
                        st.write("**Status:**", call["status"])
                        st.write("**Started:**", call["started_at"])
                        st.write("**Ended:**", call["ended_at"])
                        st.write("**Message count:**", len(messages))

                        st.markdown(
                            "### Conversation Transcript"
                        )

                        if messages:

                            for message in messages:

                                with st.chat_message(
                                    message["role"]
                                ):

                                    st.write(
                                        message["content"]
                                    )

                                    st.caption(
                                        message["created_at"]
                                    )

                        else:

                            st.info(
                                "No transcript available for this call."
                            )

                        st.markdown("### Tool Events")

                        if details["tool_events"]:

                            st.json(
                                details["tool_events"]
                            )

                        else:

                            st.info(
                                "No tools used in this call."
                            )

        except Exception as error:

            st.error(
                f"Could not load call history: {error}"
            )