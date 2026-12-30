from twilio.request_validator import RequestValidator
from twilio.twiml.voice_response import Gather, VoiceResponse


SUPPORTED_SPEECH_LANGUAGES = {"en-IN", "hi-IN", "en-US"}


def choose_speech_language(manager_language, configured_language="en-IN"):
    if configured_language not in SUPPORTED_SPEECH_LANGUAGES:
        configured_language = "en-IN"

    if manager_language == "Hindi":
        return "hi-IN"
    if manager_language in {"English", "Hinglish"}:
        return "en-IN"
    return configured_language


def validate_twilio_signature(url, parameters, signature, auth_token):
    return RequestValidator(auth_token).validate(
        url,
        parameters,
        signature
    )


def build_gather_response(base_url, language, prompt, retry=False):
    response = VoiceResponse()
    if prompt:
        response.say(prompt, language=language)

    no_input = "1" if retry else "0"
    gather = Gather(
        input="speech",
        action=(
            f"{base_url.rstrip('/')}/telephony/twilio/turn"
            f"?no_input={no_input}"
        ),
        method="POST",
        language=language,
        speech_timeout="auto",
        timeout=5,
        action_on_empty_result=True
    )
    gather.say("How may I help you?", language=language)
    response.append(gather)
    return str(response)


def build_hangup_response(language, prompt):
    response = VoiceResponse()
    response.say(prompt, language=language)
    response.hangup()
    return str(response)
