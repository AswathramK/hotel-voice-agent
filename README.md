# Hotel guest call agent (hybrid)

Calls a guest before check-in to confirm, change or cancel a stay, in Tamil and English.
A demo with made-up data. It runs in a browser page; it does not dial real phones.

## Demo

A 2-minute call in Tamil. Waiting time is trimmed.


https://github.com/user-attachments/assets/403af543-77f3-49a4-9d16-b59c4123fa56



| Part | What it uses | File |
|---|---|---|
| Ears | Sarvam Saaras (speech to text) | speech.py |
| Brain | Gemma on your Mac through Ollama, or Sarvam 105B | brain.py |
| Mouth | Sarvam Bulbul (text to speech) | speech.py |
| Hands | Booking rules in Python | bookings.py |

The guest's audio and the agent's replies go to Sarvam. With the local brain, the reasoning stays on your Mac.

## Set up (once)

Open Terminal, type `cd ` (with a space), drag this folder into the window and press Enter. Then:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    cp settings.example.env settings.env
    open -e settings.env

Paste your Sarvam key after `SARVAM_API_KEY=`, save and close. Never share that file.
Make sure the Ollama app is open, then:

    python check_setup.py

## Run

    source .venv/bin/activate
    python server.py

Open http://localhost:8000 in Chrome, choose a guest, and allow the microphone.
Press Start talking, speak, then press Stop and send.

## Test without spending credits

Untick "Speak replies" and type the guest's side. With the local brain, this uses no Sarvam credits.

## Compare the two brains

Set `BRAIN=sarvam` in settings.env and restart. Each call is saved in `calls/` with its timings and speech cost.
The cost covers Sarvam speech only, estimated from published prices before GST.

## Rules the code enforces

- No booking details until the agent marks the guest as verified.
- Changes and cancellations need a read-back, then a second request on the guest's next turn.
- Prices, charges and sold-out dates come from code, never from the model.

Run `pytest -q` to check them.

## Known limits

- You press a button to talk; there is no interrupting the agent.
- The guest check is only "am I speaking to...?". A real system needs something stronger.
- Bookings live in memory and reset when the server restarts.

## Test agent

`python evaluate.py` plays 13 fixed guests against the agent and marks each call by checking the final booking.
`python evaluate.py --guest ai` lets Gemma improvise as the guest. Neither uses Sarvam unless you add `--brain sarvam`.
