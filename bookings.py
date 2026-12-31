"""THE HANDS: sample bookings and the only code allowed to change them.

The language model asks for an action; the rules here decide if it happens:
  1. No booking details until the right guest is on the line.
  2. Date changes and cancellations need a read-back first, then a second
     request within the guest's next two turns.
  3. Prices, fees and availability are calculated here, never by the model.
  4. Sentences with dates, prices or charges are also written here, word for word.
All hotels, guests and bookings are made up.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

def nice(d):
    return f"{d:%A} {d.day} {d:%B %Y}"

def spoken(d, today, lang):
    """A date the way people say it on the phone."""
    near = {0: ("இன்னைக்கு", "today"), 1: ("நாளைக்கு", "tomorrow")}.get((d - today).days)
    if lang == "ta-IN":
        return f"{near[0]}, {d:%B} {d.day}" if near else f"{d:%B} {d.day}, {d:%A}"
    return f"{near[1]}, {d.day} {d:%B}" if near else f"{d:%A}, {d.day} {d:%B}"

def nights_text(n):
    return f"{n} night" if n == 1 else f"{n} nights"

def rs(n):
    return f"Rs {n:,}"

@dataclass
class Booking:
    id: str
    guest: str
    language: str          # ta-IN or en-IN
    hotel: str
    city: str
    room: str
    rate: int              # per night
    check_in: date
    nights: int
    status: str = "Awaiting confirmation"
    note: str = ""
    guest_ta: str = ""     # name in Tamil script, so it is pronounced properly

    @property
    def total(self):
        return self.rate * self.nights

    def public(self):
        return {"id": self.id, "guest": self.guest, "language": self.language,
                "hotel": self.hotel, "city": self.city, "room": self.room,
                "check_in": nice(self.check_in), "nights": self.nights,
                "total": rs(self.total), "status": self.status, "note": self.note}

def sample_bookings(today=None):
    t = today or date.today()
    rows = [
        Booking("MS101", "Priya Raman", "ta-IN", "Marudham Stays", "Madurai", "Deluxe room", 3200, t + timedelta(1), 2, guest_ta="பிரியா ராமன்"),
        Booking("MS102", "Arjun Mehta", "en-IN", "Marudham Stays", "Coimbatore", "Standard room", 2400, t + timedelta(2), 1, guest_ta="அர்ஜுன் மேத்தா"),
        Booking("MS103", "Karthik Subramanian", "ta-IN", "Marudham Stays", "Thanjavur", "Family suite", 5400, t, 3, guest_ta="கார்த்திக் சுப்ரமணியன்"),
    ]
    return {b.id: b for b in rows}

@dataclass
class Desk:
    """One phone call's access to one booking."""
    booking: Booking
    today: date = field(default_factory=date.today)
    verified: bool = False
    ended: bool = False
    turn: int = 0
    ready: dict = field(default_factory=dict)   # exact words to say, written by code
    pending: Optional[tuple] = None   # (action details, turn when read back)

    @property
    def full_date(self):             # one sold-out night, to test refusals
        return self.today + timedelta(6)

    def details(self):
        b = self.booking
        return (f"Hotel: {b.hotel}, {b.city}. Room: {b.room}. Check-in: {nice(b.check_in)} from 2 PM. "
                f"Nights: {b.nights}. Total: {rs(b.total)}, pay at hotel. Arrival: {b.status}. Never say it is confirmed until confirm_arrival is DONE. "
                f"Cancellation: free until the day before check-in; on check-in day one night "
                f"({rs(b.rate)}) is charged. Breakfast is included. ID proof is needed at check-in.")

    def _confirmed(self, key):
        """True if this exact request was read back in the last two turns."""
        ok = bool(self.pending) and self.pending[0] == key and 1 <= self.turn - self.pending[1] <= 2
        self.pending = None if ok else (key, self.turn)
        return ok

    def _say(self, ta, en):
        """Facts that must be right are worded here, so the model cannot misquote them."""
        self.ready = {"ta-IN": ta, "en-IN": en}

    def _day(self, d):
        return spoken(d, self.today, "ta-IN"), spoken(d, self.today, "en-IN")

    def _see_you(self):
        d = self.booking.check_in
        ta = {0: "இன்னைக்கு", 1: "நாளைக்கு"}.get((d - self.today).days, f"{d:%B} {d.day} அன்னைக்கு")
        en = {0: "today", 1: "tomorrow"}.get((d - self.today).days, f"on {d.day} {d:%B}")
        return ta, en

    def do(self, action, args=None):
        args = args or {}
        self.ready = {}
        if self.ended:
            return "REFUSED: the call has ended."
        if action == "wrong_number":
            self.ended = True
            self.booking.status, self.booking.note = "Needs staff follow-up", "Wrong number"
            self._say("மன்னிக்கணுங்க, தெரியாம call பண்ணிட்டோம். நன்றி, bye!", "Sorry for the trouble. Thank you, bye!")
            return "DONE: marked as wrong number. Apologise and say goodbye. Reveal nothing about the booking."
        if action == "transfer_to_staff":
            self.ended = True
            if self.booking.status == "Awaiting confirmation":     # keep Confirmed or Cancelled as it is
                self.booking.status = "Needs staff follow-up"
            self.booking.note = "Staff to call back: " + str(args.get("reason") or "guest asked for staff")[:200]
            self._say("புரியுதுங்க. எங்க hotel staff உங்களுக்கு திரும்ப call பண்ணுவாங்க. நன்றி, bye!",
                      "I understand. Our hotel staff will call you back. Thank you, bye!")
            return "DONE: staff will call the guest back."
        if action == "end_call":
            self.ended = True
            if self.verified and self.booking.status == "Confirmed":
                ta, en = self._see_you()
                self._say(f"ரொம்ப நன்றி. {ta} பார்க்கலாம், bye!", f"Thank you. See you {en}, bye!")
            else:
                self._say("ரொம்ப நன்றி, bye!", "Thank you, bye!")
            return "DONE: say a short goodbye."
        if action == "verify_guest":
            self.verified = True
            b = self.booking
            if b.status != "Cancelled":
                ta, en = self._day(b.check_in)
                self._say(f"நன்றி {(b.guest_ta or b.guest).split()[0]}. {ta}, {b.city} {b.hotel}-ல உங்களுக்கு {b.room}, "
                          f"{nights_text(b.nights)} book ஆகியிருக்கு. நீங்க வர்றீங்களா?",
                          f"Thank you, {b.guest.split()[0]}. You have a {b.room} at {b.hotel}, {b.city} "
                          f"for {nights_text(b.nights)} from {en}. Will you be coming?")
            return "DONE: right guest. " + self.details()
        if not self.verified:
            return "REFUSED: first check you are speaking to the right guest, then use verify_guest."
        if self.booking.status == "Cancelled":
            return "REFUSED: this booking is already cancelled. Offer transfer_to_staff."
        if action == "confirm_arrival":
            self.booking.status = "Confirmed"
            self.booking.note = f"Arriving {args['arrival_time']}" if args.get("arrival_time") else ""
            ta, en = self._see_you()
            when = str(args.get("arrival_time") or "").strip()[:40]
            self._say(f"சரிங்க, உங்க booking confirm பண்ணிட்டேன். {ta} வாங்க. "
                      + (f"வர்ற நேரம் {when}-னு note பண்ணிட்டேன். " if when else "") + "வேற ஏதாவது உதவி வேணுமா?",
                      f"Your booking is confirmed. We will see you {en}"
                      + (f" at {when}" if when else "") + ". Is there anything else?")
            return "DONE: arrival confirmed. " + self.booking.note
        if action == "change_dates":
            return self._change(args)
        if action == "cancel_booking":
            return self._cancel()
        return f"REFUSED: unknown action {action}."

    def _change(self, args):
        b = self.booking
        try:
            new = date.fromisoformat(str(args.get("new_check_in") or b.check_in))
            nights = int(args.get("nights") or b.nights)
        except ValueError:
            return "REFUSED: date not understood. Ask the guest for the date again."
        if new < self.today or new > self.today + timedelta(60):
            return "REFUSED: check-in must be between today and 60 days from now. Ask for another date."
        if not 1 <= nights <= 14:
            return "REFUSED: stays are 1 to 14 nights. Longer stays need transfer_to_staff."
        if (new, nights) == (b.check_in, b.nights):
            return "REFUSED: that is the same as the current booking. Ask what they want to change."
        if new <= self.full_date < new + timedelta(nights):
            ta, en = self._day(self.full_date)
            if new == self.full_date:
                self._say(f"மன்னிக்கணும், {ta} அன்னைக்கு hotel full. வேற எந்த date வசதியா இருக்கும்?",
                          f"Sorry, the hotel is full on {en}. Which other date would suit you?")
            else:
                self._say(f"{nights_text(nights)}-க்கு {ta} அன்னைக்கும் room வேணும், ஆனா அன்னைக்கு hotel full. "
                          "வேற எந்த date வசதியா இருக்கும்?",
                          f"{nights_text(nights)} would also need {en}, and the hotel is full that night. "
                          "Which other date would suit you?")
            return f"REFUSED: the hotel is full on {nice(self.full_date)}. Offer other dates."
        what = f"check-in {nice(new)}, {nights} night(s), new total {rs(b.rate * nights)}"
        ta, en = self._day(new)
        total = f"{b.rate * nights:,}"
        if not self._confirmed(("change", new, nights)):
            self._say(f"{ta}, {nights_text(nights)}, மொத்தம் {total} ரூபாய். இப்படி மாத்தட்டுமா?",
                      f"That would be {nights_text(nights)} from {en}, {total} rupees in total. Shall I change it?")
            return f"NOT DONE YET: read this back and ask for a clear yes: {what}."
        b.check_in, b.nights, b.status, b.note = new, nights, "Confirmed", "Dates changed on call"
        self._say(f"மாத்திட்டேன். {ta}, {nights_text(nights)}. வேற ஏதாவது உதவி வேணுமா?",
                  f"Done. Your stay is now {nights_text(nights)} from {en}. Is there anything else?")
        return f"DONE: booking changed to {what}."

    def _cancel(self):
        b = self.booking
        fee = b.rate if b.check_in <= self.today else 0
        terms = f"cancellation charge {rs(fee)}" if fee else "no cancellation charge"
        if not self._confirmed(("cancel",)):
            if fee:
                self._say(f"இன்னைக்கு cancel பண்ணா ஒரு night charge, {fee:,} ரூபாய் ஆகும். Cancel பண்ணட்டுமா?",
                          f"Cancelling today has a charge of one night, {fee:,} rupees. Shall I cancel it?")
            else:
                self._say("Cancellation charge எதுவும் இல்ல. உங்க booking cancel பண்ணட்டுமா?",
                          "There is no cancellation charge. Shall I cancel your booking?")
            return f"NOT DONE YET: tell the guest there is {terms} and ask for a clear yes to cancel."
        b.status, b.note = "Cancelled", terms
        self._say("உங்க booking cancel ஆயிடுச்சு. வேற ஏதாவது உதவி வேணுமா?",
                  "Your booking is cancelled. Is there anything else?")
        return f"DONE: booking cancelled, {terms}."
