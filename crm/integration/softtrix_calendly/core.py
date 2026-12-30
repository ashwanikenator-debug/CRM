"""Pure validation and state reduction; no network or credentials."""
import hashlib
import hmac
import re
import time

URI = re.compile(r"^https://api\.calendly\.com/scheduled_events/[A-Za-z0-9-]+/invitees/[A-Za-z0-9-]+$")

def verify(raw, header, key, now=None):
    if not key or not header:
        return False
    try:
        parts = [v.split("=", 1) for v in header.split(",")]
        stamp = next(v for k, v in parts if k == "t")
        if abs((time.time() if now is None else now) - int(stamp)) > 180:
            return False
        expected = hmac.new(key.encode(), stamp.encode() + b"." + raw, hashlib.sha256).hexdigest()
        return any(hmac.compare_digest(expected, v) for k, v in parts if k == "v1")
    except (ValueError, StopIteration, TypeError):
        return False

def validate(data):
    event, p = data.get("event"), data.get("payload", {})
    if event not in ("invitee.created", "invitee.canceled") or not isinstance(p, dict):
        raise ValueError("Unsupported event")
    if not URI.fullmatch(p.get("uri", "")):
        raise ValueError("Invalid invitee URI")
    for field in ("old_invitee", "new_invitee"):
        if p.get(field) and not URI.fullmatch(p[field]):
            raise ValueError("Invalid reschedule URI")
    if not p.get("email") or not isinstance(p["email"], str):
        raise ValueError("Missing email")
    return event, p

def identity(uri):
    return hashlib.sha256(uri.encode()).hexdigest()

def state(previous, event, payload):
    # Cancellation is terminal for this invitee URI, even if creation arrives late.
    if event == "invitee.canceled" or previous in ("Canceled", "Rescheduled"):
        return "Rescheduled" if payload.get("rescheduled") or previous == "Rescheduled" else "Canceled"
    return "Scheduled"
