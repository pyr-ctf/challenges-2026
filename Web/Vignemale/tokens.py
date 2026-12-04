"""Session JWT of the refuge site (HS256, hand-rolled, stdlib only).

The verification below is correct: HS256 only (alg "none" and every other alg rejected),
signature checked in constant time over the raw "header.payload" bytes. THE VULNERABILITY is
SECRET: a weak word from rockyou.txt, crackable offline (hashcat -m 16500). It must stay a
rockyou word.
"""
import base64
import hashlib
import hmac
import json
import time
import unicodedata

SECRET = b"montagne"


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _b64d(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def sign(header_b64: str, payload_b64: str, secret: bytes = SECRET) -> str:
    mac = hmac.new(secret, f"{header_b64}.{payload_b64}".encode(), hashlib.sha256)
    return _b64e(mac.digest())


def encode_session(sub: str, tier: str, secret: bytes = SECRET) -> str:
    h = _b64e(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    p = _b64e(json.dumps({"sub": sub, "tier": tier, "iat": int(time.time())},
                         separators=(",", ":"), ensure_ascii=False).encode())
    return f"{h}.{p}.{sign(h, p, secret)}"


def decode_session(token: str) -> dict | None:
    try:
        h, p, s = token.split(".")
        header = json.loads(_b64d(h))
        if not isinstance(header, dict) or header.get("alg") != "HS256":
            return None
        if not hmac.compare_digest(sign(h, p), s):
            return None
        payload = json.loads(_b64d(p))
    except Exception:
        return None
    if not isinstance(payload, dict) or "tier" not in payload:
        return None
    return payload


def normalize_tier(tier: object) -> str:
    if not isinstance(tier, str):
        return ""
    decomposed = unicodedata.normalize("NFKD", tier.strip().lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c)).replace(" ", "")
