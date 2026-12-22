"""One-time codes for CMC users. IT's send_otp_sms API texts the code to the user AND
returns it to us, so we keep it here (hashed, in memory, never sent to the browser)
and check what the user types against it.
"""
import hashlib
import hmac
import secrets
import threading
import time

OTP_TTL_SECONDS = 5 * 60
MAX_ATTEMPTS = 5
HASH_PREFIX = "cmc:"

_lock = threading.Lock()
_pending: dict[str, dict] = {}   # token -> {mobile, digest, expires, attempts}


class CmcOtpError(Exception):
    pass


def is_cmc_token(token: str) -> bool:
    return bool(token) and token.startswith(HASH_PREFIX)


def _digest(otp: str) -> str:
    return hashlib.sha256(str(otp).strip().encode()).hexdigest()


def _purge():
    now = time.time()
    for k in [k for k, v in _pending.items() if v["expires"] < now]:
        _pending.pop(k, None)


def register(mobile: str, otp) -> str:
    """Remember the code IT sent to `mobile`; return the opaque token for the browser."""
    token = HASH_PREFIX + secrets.token_urlsafe(24)
    with _lock:
        _purge()
        # one live code per mobile number: a new request replaces the old one
        for k in [k for k, v in _pending.items() if v["mobile"] == str(mobile)]:
            _pending.pop(k, None)
        _pending[token] = {"mobile": str(mobile), "digest": _digest(otp),
                           "expires": time.time() + OTP_TTL_SECONDS, "attempts": 0}
    return token


def verify(otp: str, token: str, mobile: str):
    with _lock:
        _purge()
        entry = _pending.get(token)
        if not entry or entry["mobile"] != str(mobile):
            raise CmcOtpError("OTP expired or invalid. Please sign in again.")
        entry["attempts"] += 1
        if entry["attempts"] > MAX_ATTEMPTS:
            _pending.pop(token, None)
            raise CmcOtpError("Too many incorrect attempts. Please sign in again.")
        if not hmac.compare_digest(entry["digest"], _digest(otp)):
            raise CmcOtpError("Incorrect OTP.")
        _pending.pop(token, None)
