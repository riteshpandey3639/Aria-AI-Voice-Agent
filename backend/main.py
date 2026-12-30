import re
import secrets
import os
from urllib.parse import parse_qs, urlsplit

from fastapi import (
    FastAPI,
    Header,
    HTTPException,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from pydantic import BaseModel, Field
from requests.exceptions import RequestException
from starlette.concurrency import run_in_threadpool
from twilio.base.exceptions import TwilioRestException
from twilio.rest import Client
from backend import database
from backend.aria_engine import AriaProviderError, get_aria_response
from backend.twilio_voice import (
    build_gather_response,
    build_hangup_response,
    choose_speech_language,
    validate_twilio_signature,
)


app = FastAPI(
    title="Aria AI Voice Agent",
    description="Aura Skincare Customer Support API",
    version="2.1.0"
)


SYSTEM_PROMPT = """
You are Aria, the AI customer support assistant for Aura Skincare.

RESPONSIBILITIES:
1. Help customers politely and professionally.
2. Understand English, Hindi and Hinglish.
3. Keep responses clear and concise.
4. Ask questions when information is missing.
5. Never invent order details or claim actions succeeded without backend confirmation.
6. Never provide medical advice. Recommend consulting a qualified doctor.
7. If the customer says goodbye, politely end the conversation.

COMPANY POLICIES:
- Free shipping on orders of ₹499 or above.
- Shipping charge is ₹50 below ₹499.
- Delivery takes 3–5 business days.
- Returns accepted within 7 days if unopened, unused and in original packaging.
- Damaged products must be reported within 48 hours with photographs.
- Cancellation is allowed only for Processing orders.
- COD limit is ₹2,500.

SECURITY:
- Never invent order IDs, customer names or order status.
- Ask for order ID and last four registered phone digits for verification.
- Never request the complete phone number.
- Never reveal private order information before verification.
- Never claim an action succeeded unless the backend confirms it.
- Never invent discounts or additional policies.

DAMAGED PRODUCTS:
Express empathy, explain the 48-hour requirement, request the order ID and photographs, and record an escalation request. Do not claim a human was contacted.

CANCELLATION:
Ask for the order ID and verification digits. Require explicit confirmation before cancellation.

ORDER TRACKING:
Require successful backend verification before sharing order information.

LANGUAGE:
Support English, Hindi and Hinglish.
Keep responses friendly, professional and concise.
"""


# -----------------------------
# REQUEST MODELS
# -----------------------------

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    order_id: str | None = None
    phone_last4: str | None = None
    confirmed: bool = False


class VerifyRequest(BaseModel):
    order_id: str
    phone_last4: str


class CancelRequest(BaseModel):
    order_id: str
    phone_last4: str
    confirmed: bool = False


class EscalationRequest(BaseModel):
    order_id: str = ""
    issue: str


class ManagerSettingsRequest(BaseModel):
    language: str = "auto"
    voice_name: str = "default"
    speech_rate: float = 1.0
    tone: str = "friendly"
    response_length: str = "medium"
    custom_instructions: str = ""


class EndCallRequest(BaseModel):
    summary: str = ""


class OutboundPhoneCallRequest(BaseModel):
    phone_number: str = Field(
        pattern=r"^\+[1-9]\d{7,14}$",
        max_length=16
    )


def get_public_base_url():
    public_base_url = os.environ.get("PUBLIC_BASE_URL")
    if not public_base_url:
        raise HTTPException(
            status_code=503,
            detail="Phone calls are not configured. Set PUBLIC_BASE_URL."
        )

    parsed_base_url = urlsplit(public_base_url)
    if (
        parsed_base_url.scheme != "https"
        or not parsed_base_url.netloc
        or parsed_base_url.path not in ("", "/")
        or parsed_base_url.query
        or parsed_base_url.fragment
    ):
        raise HTTPException(
            status_code=503,
            detail="PUBLIC_BASE_URL must be an HTTPS origin without a path."
        )

    return public_base_url.rstrip("/")


def authorize_phone_call(authorization):
    expected_api_key = os.environ.get("ARIA_PHONE_API_KEY")
    if not expected_api_key:
        raise HTTPException(
            status_code=503,
            detail="Phone calling is disabled until ARIA_PHONE_API_KEY is set."
        )

    scheme, separator, supplied_api_key = authorization.partition(" ")
    if (
        not separator
        or scheme.lower() != "bearer"
        or not secrets.compare_digest(supplied_api_key, expected_api_key)
    ):
        raise HTTPException(
            status_code=401,
            detail="Valid phone-call authorization is required."
        )


def get_twilio_client():
    account_sid = os.environ.get("TWILIO_ACCOUNT_SID")
    auth_token = os.environ.get("TWILIO_AUTH_TOKEN")
    phone_number = os.environ.get("TWILIO_PHONE_NUMBER")

    if not account_sid or not auth_token or not phone_number:
        raise HTTPException(
            status_code=503,
            detail=(
                "Phone calling is not configured. Set TWILIO_ACCOUNT_SID, "
                "TWILIO_AUTH_TOKEN, and TWILIO_PHONE_NUMBER."
            )
        )

    if not re.fullmatch(r"AC[a-fA-F0-9]{32}", account_sid):
        raise HTTPException(
            status_code=503,
            detail="TWILIO_ACCOUNT_SID is invalid."
        )

    if not re.fullmatch(r"\+[1-9]\d{7,14}", phone_number):
        raise HTTPException(
            status_code=503,
            detail="TWILIO_PHONE_NUMBER must be in E.164 format."
        )

    return Client(account_sid, auth_token), phone_number


async def get_verified_twilio_parameters(request: Request):
    auth_token = os.environ.get("TWILIO_AUTH_TOKEN")

    if not auth_token:
        raise HTTPException(
            status_code=503,
            detail=(
                "Phone calls are not configured. Set TWILIO_AUTH_TOKEN."
            )
        )

    public_base_url = get_public_base_url()

    body = (await request.body()).decode("utf-8")
    parsed_parameters = parse_qs(body, keep_blank_values=True)
    parameters = {
        key: values[-1]
        for key, values in parsed_parameters.items()
    }

    webhook_url = (
        f"{public_base_url.rstrip('/')}{request.url.path}"
    )
    if request.url.query:
        webhook_url = f"{webhook_url}?{request.url.query}"

    signature = request.headers.get("X-Twilio-Signature", "")
    if not validate_twilio_signature(
        webhook_url,
        parameters,
        signature,
        auth_token
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid telephony provider signature."
        )

    return parameters, public_base_url.rstrip("/")


def twilio_call_id(call_sid):
    return f"TWILIO-{call_sid}"


def finish_twilio_call(call_id):
    details = database.get_call_details(call_id)
    if not details or details["call"]["status"] == "completed":
        return

    transcript = "\n".join(
        f"{message['role']}: {message['content']}"
        for message in details["messages"]
    )
    database.end_call(call_id, summary=transcript[:2000])
    database.evaluate_call_quality(call_id)


# -----------------------------
# HOME AND HEALTH
# -----------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to Aria AI Voice Agent API",
        "agent": "Aria",
        "status": "running",
        "version": "2.1.0"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "agent": "Aria",
        "service": "Aura Skincare Support"
    }


# -----------------------------
# CHAT AND ORDER WORKFLOW
# -----------------------------

@app.post("/chat")
def chat(request: ChatRequest):

    try:
        message = request.message.lower()

        order_keywords = [
            "order", "track", "tracking",
            "ऑर्डर", "मेरा ऑर्डर", "order status"
        ]

        cancel_keywords = [
            "cancel", "cancellation",
            "रद्द", "रद्द करना"
        ]

        is_cancel = any(
            word in message for word in cancel_keywords
        )

        is_order_query = (
            is_cancel or
            any(word in message for word in order_keywords)
        )

        if is_order_query or request.order_id or request.phone_last4:

            if not request.order_id:
                return {
                    "agent": "Aria",
                    "response": "Please share your order ID.",
                    "mode": "verification-required"
                }

            if not request.phone_last4:
                return {
                    "agent": "Aria",
                    "response": "Please provide the last 4 digits of your registered phone number.",
                    "mode": "verification-required"
                }

            if (
                not request.phone_last4.isdigit()
                or len(request.phone_last4) != 4
            ):
                return {
                    "agent": "Aria",
                    "response": "Please enter exactly 4 phone digits.",
                    "mode": "verification-error"
                }

            verified = database.verify_customer(
                request.order_id,
                request.phone_last4
            )

            if not verified:
                return {
                    "agent": "Aria",
                    "response": "Verification failed. Please check your details.",
                    "mode": "verification-failed"
                }

            order = database.get_order(request.order_id)

            if not order:
                return {
                    "agent": "Aria",
                    "response": "We couldn't find that order.",
                    "mode": "verification-failed"
                }

            # Cancellation workflow
            if is_cancel:

                if order["status"] != "Processing":
                    return {
                        "agent": "Aria",
                        "response": "Sorry, cancellation is allowed only for orders in Processing status.",
                        "mode": "cancellation-rejected"
                    }

                if not request.confirmed:
                    return {
                        "agent": "Aria",
                        "response": "Your order is eligible for cancellation. Would you like me to cancel it? Please confirm explicitly.",
                        "mode": "cancellation-confirmation-required"
                    }

                result = database.cancel_order(request.order_id)

                if not result["success"]:
                    return {
                        "agent": "Aria",
                        "response": result["message"],
                        "mode": "cancellation-failed"
                    }

                return {
                    "agent": "Aria",
                    "response": "Your order has been successfully cancelled.",
                    "mode": "cancellation-success"
                }

            # Normal order tracking
            return {
                "agent": "Aria",
                "response": (
                    f"Your order {order['order_id']} "
                    f"has status: {order['status']}."
                ),
                "mode": "verified-order"
            }

        # Normal AI support
        settings = database.get_manager_settings()

        manager_prompt = f"""
{SYSTEM_PROMPT}

Manager settings:
Language: {settings['language']}
Tone: {settings['tone']}
Response length: {settings['response_length']}

Manager instructions:
{settings['custom_instructions']}

Never invent order information.
Never claim an action succeeded unless the backend confirms it.
"""

        answer = get_aria_response(
            request.message,
            manager_prompt
        )

        return {
            "agent": "Aria",
            "response": answer,
            "mode": "gemini-ai"
        }

    except AriaProviderError as error:
        return {
            "agent": "Aria",
            "response": (
                "Aria's AI service is temporarily unavailable. "
                "Please try again later."
            ),
            "mode": "provider-error",
            "reason": str(error)
        }

    except Exception as error:
        print("Chat error:", error)

        return {
            "agent": "Aria",
            "response": "I'm having trouble processing your request.",
            "mode": "error"
        }


# -----------------------------
# VERIFY CUSTOMER
# -----------------------------

@app.post("/verify-customer")
def verify_customer(request: VerifyRequest):

    valid = database.verify_customer(
        request.order_id,
        request.phone_last4
    )

    if not valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid order ID or verification digits."
        )

    return {
        "verified": True,
        "message": "Customer verified successfully."
    }


# -----------------------------
# GET ORDER DETAILS
# -----------------------------

@app.get("/orders/{order_id}")
def order_details(
    order_id: str,
    phone_last4: str
):

    verified = database.verify_customer(
        order_id,
        phone_last4
    )

    if not verified:
        raise HTTPException(
            status_code=401,
            detail="Customer verification failed."
        )

    order = database.get_order(order_id)

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    # Return only safe order fields
    return {
        "order": {
            "order_id": order["order_id"],
            "customer_name": order["customer_name"],
            "status": order["status"],
            "days_since_order": order["days_since_order"],
            "product_name": order["product_name"],
            "order_value": order["order_value"],
            "payment_method": order["payment_method"],
            "notes": order["notes"]
        }
    }


# -----------------------------
# CANCEL ORDER
# -----------------------------

@app.post("/cancel-order")
def cancel_customer_order(request: CancelRequest):

    verified = database.verify_customer(
        request.order_id,
        request.phone_last4
    )

    if not verified:
        raise HTTPException(
            status_code=401,
            detail="Customer verification failed."
        )

    if not request.confirmed:
        return {
            "success": False,
            "message": "Customer confirmation is required."
        }

    result = database.cancel_order(request.order_id)

    if not result["success"]:
        raise HTTPException(
            status_code=400,
            detail=result["message"]
        )

    return result


@app.get("/demo/orders")
def get_demo_orders():
    return {"orders": database.list_demo_orders()}


@app.post("/demo/reset")
def reset_demo_data():
    database.reset_demo_orders()
    return {
        "success": True,
        "message": "Demo orders restored to the assessment defaults.",
        "orders": database.list_demo_orders(),
    }


# -----------------------------
# HUMAN SUPPORT ESCALATION
# -----------------------------

@app.post("/transfer-to-human")
def transfer_to_human(request: EscalationRequest):

    # This records the request only.
    # It does not contact a real human agent.

    return {
        "success": True,
        "status": "Escalation recorded",
        "order_id": request.order_id,
        "issue": request.issue,
        "message": "Escalation request recorded. Human notification is not configured yet."
    }


# -----------------------------
# MANAGER SETTINGS
# -----------------------------

@app.get("/manager-settings")
def read_manager_settings():
    return database.get_manager_settings()


@app.post("/manager-settings")
def update_manager_settings(settings: ManagerSettingsRequest):

    if settings.language not in [
        "auto", "English", "Hindi", "Hinglish"
    ]:
        raise HTTPException(
            status_code=400,
            detail="Invalid language"
        )

    if not 0.5 <= settings.speech_rate <= 2.0:
        raise HTTPException(
            status_code=400,
            detail="Speech rate must be between 0.5 and 2.0"
        )

    if settings.tone not in [
        "friendly", "professional", "formal", "casual"
    ]:
        raise HTTPException(
            status_code=400,
            detail="Invalid tone"
        )

    if settings.response_length not in [
        "short", "medium", "long"
    ]:
        raise HTTPException(
            status_code=400,
            detail="Invalid response length"
        )

    database.save_manager_settings(
        settings.model_dump()
    )

    return {
        "message": "Manager settings updated successfully",
        "settings": database.get_manager_settings()
    }


# -----------------------------
# END CALL AND QUALITY SCORING
# -----------------------------

@app.post("/end-call/{call_id}")
def finish_call(
    call_id: str,
    request: EndCallRequest
):

    try:
        details = database.get_call_details(call_id)

        if not details or not details.get("call"):
            raise HTTPException(
                status_code=404,
                detail="Call not found"
            )

        database.end_call(
            call_id,
            summary=request.summary
        )

        database.evaluate_call_quality(call_id)

        updated = database.get_call_details(call_id)

        return {
            "success": True,
            "message": "Call completed and quality evaluated.",
            "call": updated["call"]
        }

    except HTTPException:
        raise

    except Exception as error:
        print("End call error:", error)

        raise HTTPException(
            status_code=500,
            detail="Could not complete call"
        )


# -----------------------------
# TWILIO PHONE CALLS
# -----------------------------

@app.post("/telephony/twilio/voice")
async def twilio_incoming_call(request: Request):
    parameters, public_base_url = (
        await get_verified_twilio_parameters(request)
    )
    call_sid = parameters.get("CallSid")
    if not call_sid:
        raise HTTPException(
            status_code=400,
            detail="Missing telephony call identifier."
        )

    call_id = twilio_call_id(call_sid)
    settings = database.get_manager_settings()
    speech_language = choose_speech_language(
        settings["language"],
        os.environ.get("TWILIO_SPEECH_LANGUAGE", "en-IN")
    )
    greeting = (
        "Thank you for calling Aura Skincare. I am Aria, "
        "an AI assistant. This conversation may be "
        "transcribed to help answer your questions."
    )

    if not database.get_call_details(call_id):
        database.start_call(call_id, language=speech_language)
        database.add_call_message(call_id, "assistant", greeting)

    twiml = build_gather_response(
        public_base_url,
        speech_language,
        greeting
    )
    return Response(content=twiml, media_type="application/xml")


@app.post("/telephony/twilio/turn")
async def twilio_call_turn(request: Request):
    parameters, public_base_url = (
        await get_verified_twilio_parameters(request)
    )
    call_sid = parameters.get("CallSid")
    if not call_sid:
        raise HTTPException(
            status_code=400,
            detail="Missing telephony call identifier."
        )

    call_id = twilio_call_id(call_sid)
    details = database.get_call_details(call_id)
    if not details:
        raise HTTPException(
            status_code=404,
            detail="Phone call session was not found."
        )

    speech_language = details["call"]["language"]
    speech_result = parameters.get("SpeechResult", "").strip()
    no_input_retry = request.query_params.get("no_input") == "1"

    if not speech_result:
        if no_input_retry:
            finish_twilio_call(call_id)
            twiml = build_hangup_response(
                speech_language,
                "I could not hear a question. Please call again whenever you need help. Goodbye."
            )
        else:
            twiml = build_gather_response(
                public_base_url,
                speech_language,
                "Sorry, I did not catch that.",
                retry=True
            )
        return Response(content=twiml, media_type="application/xml")

    if len(speech_result) > 2000:
        twiml = build_gather_response(
            public_base_url,
            speech_language,
            "Please ask a shorter question, then I can help you.",
        )
        return Response(content=twiml, media_type="application/xml")

    database.add_call_message(call_id, "user", speech_result)
    result = await run_in_threadpool(
        chat,
        ChatRequest(message=speech_result)
    )
    answer = result["response"]
    database.add_call_message(call_id, "assistant", answer)

    twiml = build_gather_response(
        public_base_url,
        speech_language,
        answer
    )
    return Response(content=twiml, media_type="application/xml")


@app.post("/telephony/twilio/status")
async def twilio_call_status(request: Request):
    parameters, _ = await get_verified_twilio_parameters(request)
    call_sid = parameters.get("CallSid")
    if not call_sid:
        raise HTTPException(
            status_code=400,
            detail="Missing telephony call identifier."
        )

    if parameters.get("CallStatus") in {
        "completed", "busy", "failed", "no-answer", "canceled"
    }:
        finish_twilio_call(twilio_call_id(call_sid))

    return Response(status_code=204)


@app.post("/telephony/twilio/outbound", status_code=202)
async def start_outbound_phone_call(
    request: OutboundPhoneCallRequest,
    authorization: str = Header(default="")
):
    authorize_phone_call(authorization)
    client, from_number = get_twilio_client()
    public_base_url = get_public_base_url()

    try:
        call = await run_in_threadpool(
            client.calls.create,
            to=request.phone_number,
            from_=from_number,
            url=f"{public_base_url}/telephony/twilio/voice",
            method="POST",
            status_callback=f"{public_base_url}/telephony/twilio/status",
            status_callback_method="POST",
            status_callback_event=[
                "initiated",
                "ringing",
                "answered",
                "completed",
            ]
        )
    except TwilioRestException as error:
        raise HTTPException(
            status_code=502,
            detail=f"Twilio rejected the call request: {error.msg}"
        ) from error
    except RequestException as error:
        raise HTTPException(
            status_code=502,
            detail="Could not connect to Twilio to start the call."
        ) from error

    return {
        "success": True,
        "call_sid": call.sid,
        "call_id": twilio_call_id(call.sid),
        "status": call.status,
        "phone_number": request.phone_number,
        "message": "Call initiated. Answer the phone to speak with Aria."
    }


@app.post("/telephony/twilio/call/{call_sid}/hangup")
async def hangup_outbound_phone_call(
    call_sid: str,
    authorization: str = Header(default="")
):
    authorize_phone_call(authorization)
    if not re.fullmatch(r"CA[a-fA-F0-9]{32}", call_sid):
        raise HTTPException(
            status_code=422,
            detail="Invalid Twilio call identifier."
        )

    client, _ = get_twilio_client()
    try:
        call = await run_in_threadpool(
            client.calls(call_sid).update,
            status="completed"
        )
    except TwilioRestException as error:
        raise HTTPException(
            status_code=502,
            detail=f"Twilio could not end the call: {error.msg}"
        ) from error
    except RequestException as error:
        raise HTTPException(
            status_code=502,
            detail="Could not connect to Twilio to end the call."
        ) from error

    finish_twilio_call(twilio_call_id(call_sid))
    return {
        "success": True,
        "call_sid": call_sid,
        "status": call.status,
        "message": "Phone call ended."
    }


# -----------------------------
# WEBSOCKET TEXT TEST
# -----------------------------

@app.websocket("/ws/test")
async def websocket_test(websocket: WebSocket):

    await websocket.accept()

    try:
        while True:
            message = await websocket.receive_text()

            await websocket.send_text(
                f"Aria received: {message}"
            )

    except WebSocketDisconnect:
        print("WebSocket client disconnected")


# -----------------------------
# WEBSOCKET AUDIO TEST
# -----------------------------

@app.websocket("/ws/audio")
async def websocket_audio(websocket: WebSocket):

    await websocket.accept()

    print("Aria audio connection started")

    try:
        while True:
            audio_data = await websocket.receive_bytes()

            print(
                f"Received audio data: {len(audio_data)} bytes"
            )

            await websocket.send_json({
                "status": "received",
                "bytes": len(audio_data)
            })

    except WebSocketDisconnect:
        print("Aria audio connection ended")

# python -m uvicorn backend.main:app --app-dir "C:\Users\pande\OneDrive\Desktop\Aria\Aria" --reload --port 8000

# Set-Location 'C:\Users\pande\OneDrive\Desktop\Aria\Aria'
# streamlit run .\frontend\app.py