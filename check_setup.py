"""Tests each part once and says what is wrong. Uses a few paise of Sarvam credit."""
import base64
import time
import brain
import config
import speech

def check(label, fn):
    t = time.perf_counter()
    try:
        print(f"OK    {label}: {fn()}  ({time.perf_counter() - t:.1f}s)")
        return True
    except Exception as e:
        print(f"FAIL  {label}: {str(e)[:400]}")
        return False

audio = {}

def mouth():
    audio["wav"] = base64.b64decode(speech.speak("வணக்கம், உங்க booking confirm பண்ணலாமா?", "ta-IN"))
    return f"{len(audio['wav']) // 1024} KB of Tamil speech"

def ears():
    if "wav" not in audio:
        raise RuntimeError("skipped, because the mouth test failed")
    return speech.listen(audio["wav"], "test.wav", "audio/wav", ["booking"])

def think():
    from agent import Call
    from bookings import sample_bookings
    reply, events = Call(sample_bookings()["MS101"]).hear("ஆமா, நான் Priya தான் பேசுறேன்")
    return f"{[e['action'] for e in events]} {reply}"

results = [check("Mouth (Sarvam Bulbul)", mouth), check("Ears (Sarvam Saaras)", ears),
           check("Brain found", brain.name), check("Brain replies", think)]
print("\nAll good. Run: python server.py" if all(results) else "\nFix the FAIL lines above, then run this again.")
