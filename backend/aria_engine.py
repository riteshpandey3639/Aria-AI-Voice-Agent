import os
import requests
from backend import database


MODEL_NAME = os.environ.get(
    "OLLAMA_MODEL",
    "qwen2.5:1.5b-instruct"
)

OLLAMA_URL = os.environ.get(
    "OLLAMA_URL",
    "http://127.0.0.1:11434/api/chat"
)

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
        return "Cash on Delivery की सुविधा ₹2,500 तक के ऑर्डर पर उपलब्ध है।"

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

    policy_answer = get_policy_response(user_message)

    if policy_answer:
        return policy_answer

    try:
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

        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "messages": [
                    {
                        "role": "system",
                        "content": manager_prompt
                    },
                    {
                        "role": "user",
                        "content": user_message
                    }
                ],
                "stream": False,
                "keep_alive": "10m",
                "options": {
                    "num_predict": 120,
                    "temperature": 0.2,
                    "num_ctx": 2048,
                    "num_batch": 128
                }
            },
            timeout=60
        )

        response.raise_for_status()

        return response.json()["message"]["content"]

    except Exception as error:
        print("Aria AI Error:", error)
        return "I'm having trouble responding right now. Please try again."