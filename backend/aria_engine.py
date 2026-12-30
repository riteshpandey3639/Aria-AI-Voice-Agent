import time
import os
from google import genai
from google.genai import types
from backend import database


MODEL_NAME = os.environ.get(
    "GEMINI_MODEL",
    "gemini-3.8-flash"
)


class AriaProviderError(Exception):
    pass


def get_policy_response(user_message):
    message = user_message.lower()

    # Damaged product
    if any(word in message for word in [
        "damaged", "damage", "broken", "टूटा", "खराब"
    ]):
        return (
            "यदि आपका उत्पाद क्षतिग्रस्त पहुंचा है, तो "
            "डिलीवरी के 48 घंटों के अंदर उसकी तस्वीरों के साथ "
            "हमारी customer support team से संपर्क करें।"
        )

    # Return policy
    if any(word in message for word in [
        "return", "वापसी", "वापस करना"
    ]):
        return (
            "हम 7 दिनों के अंदर वापसी स्वीकार करते हैं। "
            "उत्पाद unopened और unused होना चाहिए तथा "
            "मूल पैकेजिंग में होना चाहिए।"
        )

    # Shipping charges
    if any(word in message for word in [
        "shipping", "delivery charge", "shipping charge",
        "delivery fee", "डिलीवरी शुल्क"
    ]):
        return (
            "₹499 या उससे अधिक के ऑर्डर पर डिलीवरी मुफ्त है। "
            "₹499 से कम के ऑर्डर पर ₹50 डिलीवरी शुल्क लगता है।"
        )

    # Delivery time
    if any(word in message for word in [
        "delivery time", "kitne din", "kab deliver",
        "when will", "कितने दिन", "कब आएगा", "डिलीवरी कब"
    ]):
        return (
            "आपका ऑर्डर आमतौर पर 3 से 5 कार्यदिवसों में "
            "डिलीवर हो जाता है।"
        )

    # Cash on delivery
    if any(word in message for word in [
        "cod", "cash on delivery", "cash delivery"
    ]):
        return (
            "Cash on Delivery की सुविधा ₹2,500 तक के "
            "ऑर्डर पर उपलब्ध है।"
        )

    # Medical questions
    if any(word in message for word in [
        "medical", "medicine", "side effect",
        "allergy", "skin disease", "इलाज", "दवा"
    ]):
        return (
            "मैं medical advice नहीं दे सकती। "
            "कृपया अपनी त्वचा संबंधी समस्या के लिए डॉक्टर "
            "या dermatologist से सलाह लें।"
        )

    return None


def get_aria_response(user_message, system_prompt):

    # Handle company policies first
    policy_answer = get_policy_response(user_message)

    if policy_answer:
        return policy_answer

    try:
        # Read Gemini key from environment
        api_key = os.environ.get("GEMINI_API_KEY")

        if not api_key:
            print("Aria AI Error: GEMINI_API_KEY is not configured.")
            raise AriaProviderError("GEMINI_API_KEY is not configured.")

        # Get latest manager settings
        settings = database.get_manager_settings()

        manager_prompt = f"""
You are Aria, Aura Skincare's customer support assistant.

Company policies:
{system_prompt}

Language: {settings['language']}
Tone: {settings['tone']}
Response length: {settings['response_length']}

Manager instructions:
{settings['custom_instructions']}

Follow company policies strictly.
Never invent information.

Language rules:
- If the customer speaks Hindi, reply in natural, simple Hindi.
- If the customer speaks English, reply in English.
- If the customer speaks Hinglish, reply in natural Hinglish.
- Use complete, meaningful sentences.
- Never produce broken or repeated sentences.
- Keep answers concise and professional.
- If you cannot form a clear answer, give a short, simple response.
"""

        # Connect to Gemini
        client = genai.Client(api_key=api_key)

        response = None

        # Retry temporary Gemini 503 errors
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=MODEL_NAME,
                    contents=user_message,
                    config=types.GenerateContentConfig(
                        system_instruction=manager_prompt,
                        max_output_tokens=120,
                        thinking_config=types.ThinkingConfig(
                            thinking_level="LOW"
                        )
                    )
                )
                break

            except Exception as error:
                error_text = str(error).upper()

                if (
                    ("503" in error_text or "UNAVAILABLE" in error_text)
                    and attempt < 2
                ):
                    wait_time = 2 ** (attempt + 1)

                    print(
                        f"Gemini temporarily unavailable. "
                        f"Retrying in {wait_time} seconds..."
                    )

                    time.sleep(wait_time)
                else:
                    raise

        answer = response.text if response else None

        if not answer:
            raise ValueError("Gemini returned an empty response.")

        return answer.strip()

    except AriaProviderError:
        raise

    except Exception as error:
        print(
            "Aria Gemini Error:",
            type(error).__name__,
            str(error)
        )
        raise AriaProviderError("Gemini request failed.") from error