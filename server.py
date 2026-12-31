"""Runs the demo page at http://localhost:8000. Only this computer can open it."""
import json
import time
import uuid
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
import brain
import config
import speech
from agent import Call
from bookings import sample_bookings

app = FastAPI()
bookings = sample_bookings()
calls = {}

def guard(x_demo):
    if x_demo != "1":            # stops other websites from using this server
        raise HTTPException(403, "Open the demo page instead.")

def timed(fn, *args):
    t = time.perf_counter()
    out = fn(*args)
    return out, round(time.perf_counter() - t, 2)

def fail(e):
    return HTTPException(502, str(e)[:400])

def say(record, text, language, voice):
    """Speech is a nice-to-have: if it fails, the text still shows."""
    if not voice:
        return None, 0, None
    try:
        audio, secs = timed(speech.speak, text, language)
        record["tts_chars"] += len(text)
        return audio, secs, None
    except Exception as e:
        return None, 0, f"No voice: {str(e)[:300]}"

def cost(record):
    rate = config.TTS_RS_PER_1000_CHARS.get(config.TTS_MODEL, 3.0)
    return round(record["stt_seconds"] / 60 * config.STT_RS_PER_MIN + record["tts_chars"] / 1000 * rate, 2)

def save(record, booking):
    folder = config.ROOT / "calls"
    folder.mkdir(exist_ok=True)
    data = {k: v for k, v in record.items() if k != "call"}
    data.update(booking=booking.public(), sarvam_speech_cost_rs=cost(record))
    (folder / f"{record['id']}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

@app.get("/")
def page():
    return FileResponse(config.ROOT / "index.html")

@app.get("/api/state")
def state():
    try:
        b = brain.name()
    except brain.BrainError as e:
        b = f"Not ready: {e}"
    return {"brain": b, "key_set": bool(config.SARVAM_API_KEY),
            "bookings": [x.public() for x in bookings.values()]}

@app.post("/api/reset")
def reset(x_demo: str = Header("")):
    guard(x_demo)
    bookings.clear()
    bookings.update(sample_bookings())
    calls.clear()
    return state()

@app.post("/api/call/{booking_id}")
def start(booking_id: str, voice: bool = True, x_demo: str = Header("")):
    guard(x_demo)
    if booking_id not in bookings:
        raise HTTPException(404, "No such booking")
    call = Call(bookings[booking_id])
    brain.warm_up(call.messages[:])
    cid = f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}"
    record = {"id": cid, "call": call, "brain": config.BRAIN, "stt_seconds": 0.0, "tts_chars": 0, "turns": []}
    calls[cid] = record
    audio, secs, warning = say(record, call.greeting, call.language, voice)
    record["turns"].append({"agent": call.greeting})
    save(record, call.desk.booking)
    return {"call_id": cid, "reply": call.greeting, "audio": audio, "warning": warning,
            "cost": cost(record), "booking": call.desk.booking.public()}

@app.post("/api/turn/{cid}")
def turn(cid: str, x_demo: str = Header(""), text: str = Form(""), seconds: float = Form(0), voice: bool = Form(True),
         audio: Optional[UploadFile] = File(None)):
    guard(x_demo)
    if cid not in calls:
        raise HTTPException(404, "Call not found. Start a new one.")
    record = calls[cid]
    call = record["call"]
    if call.desk.ended:
        raise HTTPException(409, "This call has ended.")
    b = call.desk.booking
    ears = 0
    if audio is not None:
        try:
            mime = (audio.content_type or "audio/webm").split(";")[0]
            text, ears = timed(speech.listen, audio.file.read(), audio.filename or "guest.webm", mime,
                               [b.guest, b.hotel, b.city, "check-in", "booking", "cancel"])
        except Exception as e:
            raise fail(e)
        record["stt_seconds"] += max(0.0, min(seconds, 30.0))
    if not text.strip():
        raise HTTPException(422, "I didn't hear anything. Try again.")
    try:
        (reply, events), thinking = timed(call.hear, text)
    except brain.BrainError as e:
        raise fail(e)
    voice, mouth, warning = say(record, reply, call.language, voice)
    times = {"ears": ears, "brain": thinking, "mouth": mouth}
    record["turns"].append({"guest": text, "events": events, "agent": reply, "seconds": times})
    save(record, b)
    return {"guest": text, "reply": reply, "events": events, "audio": voice, "warning": warning, "times": times,
            "cost": cost(record), "ended": call.desk.ended, "booking": b.public()}

if __name__ == "__main__":
    import uvicorn
    print("\nOpen http://localhost:8000 in Chrome. Press Ctrl+C here to stop.\n")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
