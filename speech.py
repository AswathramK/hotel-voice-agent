"""THE EARS (Saaras) and THE MOUTH (Bulbul), both on Sarvam's API."""
import config

_client = None

def client():
    global _client
    if not config.SARVAM_API_KEY:
        raise RuntimeError("SARVAM_API_KEY is empty. Add it to settings.env and restart.")
    if _client is None:
        from sarvamai import SarvamAI
        _client = SarvamAI(api_subscription_key=config.SARVAM_API_KEY, timeout=60)
    return _client

def listen(audio, filename, mime, keyterms):
    args = {"model": config.STT_MODEL, "mode": "codemix", "language_code": "unknown"}
    if config.STT_MODEL == "saaras:v4":
        args["keyterms"] = keyterms
    r = client().speech_to_text.transcribe(file=(filename, audio, mime), **args)
    return (r.transcript or "").strip()

def speak(text, language):
    r = client().text_to_speech.convert(text=text[:2400], language_code=language,
        model=config.TTS_MODEL, speaker=config.TTS_SPEAKER, speech_sample_rate=24000)
    return r.audios[0]        # WAV as base64 text
