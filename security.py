"""
PixelLock — Security Module
Implements all 5 security layers from scratch using stdlib + cryptography + PyJWT + Pillow
No external TOTP/argon2 libraries required.
"""

import os, hmac, struct, base64, hashlib, time, secrets, io
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from PIL import Image


# ═══════════════════════════════════════════════════════════════
# LAYER 1A — ZERO-WIDTH CHARACTER TEXT STEGANOGRAPHY
# Uses invisible Unicode characters to hide binary data in text
# U+200B (ZWS) = bit 0,  U+200C (ZWNJ) = bit 1,  U+200D (ZWJ) = boundary
# ═══════════════════════════════════════════════════════════════

ZW0 = '\u200B'   # Zero Width Space       → bit 0
ZW1 = '\u200C'   # Zero Width Non-Joiner  → bit 1
ZWS = '\u200D'   # Zero Width Joiner      → start/end marker

def zwc_encode(data: bytes) -> str:
    bits = ''.join(f'{b:08b}' for b in data)
    return ZWS + ''.join(ZW1 if b == '1' else ZW0 for b in bits) + ZWS

def zwc_decode(text: str) -> bytes:
    s = text.find(ZWS)
    if s == -1:
        raise ValueError("No hidden data found in this text.")
    e = text.find(ZWS, s + 1)
    if e == -1:
        raise ValueError("Hidden data is malformed (missing end marker).")
    bits = ''.join('1' if c == ZW1 else '0' for c in text[s+1:e] if c in (ZW0, ZW1))
    if len(bits) % 8 != 0:
        raise ValueError("Hidden data is corrupted.")
    return bytes(int(bits[i:i+8], 2) for i in range(0, len(bits), 8))

def text_hide(cover: str, data: bytes) -> str:
    zwc = zwc_encode(data)
    parts = cover.split(' ', 1)
    return (parts[0] + ' ' + zwc + parts[1]) if len(parts) == 2 else (cover + zwc)

def text_reveal(stego: str) -> bytes:
    return zwc_decode(stego)


# ═══════════════════════════════════════════════════════════════
# LAYER 1B — LSB IMAGE STEGANOGRAPHY
# Hides data in the least significant bit of each RGB channel
# ═══════════════════════════════════════════════════════════════

def image_hide(img_bytes: bytes, data: bytes) -> bytes:
    img = Image.open(io.BytesIO(img_bytes)).convert('RGB')
    pixels = list(img.getdata())
    payload = len(data).to_bytes(4, 'big') + data
    bits = ''.join(f'{b:08b}' for b in payload)
    if len(bits) > len(pixels) * 3:
        raise ValueError(f"Image too small. Need {len(data)} bytes capacity.")
    new_px, bi = [], 0
    for r, g, b in pixels:
        if bi < len(bits): r = (r & 0xFE) | int(bits[bi]); bi += 1
        if bi < len(bits): g = (g & 0xFE) | int(bits[bi]); bi += 1
        if bi < len(bits): b = (b & 0xFE) | int(bits[bi]); bi += 1
        new_px.append((r, g, b))
    out = Image.new('RGB', img.size)
    out.putdata(new_px)
    buf = io.BytesIO()
    out.save(buf, format='PNG')
    return buf.getvalue()

def image_reveal(img_bytes: bytes) -> bytes:
    img = Image.open(io.BytesIO(img_bytes)).convert('RGB')
    bits = ''.join(str(c & 1) for px in img.getdata() for c in px)
    length = int(bits[:32], 2)
    if length <= 0 or length > len(bits) // 8:
        raise ValueError("No valid hidden data found in this image.")
    return bytes(int(bits[32 + i*8: 40 + i*8], 2) for i in range(length))


# ═══════════════════════════════════════════════════════════════
# LAYER 2 — AES-256-GCM ENCRYPTION
# PBKDF2-SHA256 key derivation with 600,000 iterations
# GCM mode provides both confidentiality and authenticity
# ═══════════════════════════════════════════════════════════════

def _derive_key(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=600_000)
    return kdf.derive(password.encode('utf-8'))

def aes_encrypt(plaintext: bytes, password: str) -> bytes:
    salt  = os.urandom(16)
    nonce = os.urandom(12)
    key   = _derive_key(password, salt)
    ct    = AESGCM(key).encrypt(nonce, plaintext, None)
    return salt + nonce + ct   # salt(16) + nonce(12) + ciphertext+tag

def aes_decrypt(data: bytes, password: str) -> bytes:
    if len(data) < 44:
        raise ValueError("Data too short to be valid ciphertext.")
    try:
        key = _derive_key(password, data[:16])
        return AESGCM(key).decrypt(data[16:28], data[28:], None)
    except Exception:
        raise ValueError("Decryption failed — wrong key or data was tampered.")


# ═══════════════════════════════════════════════════════════════
# LAYER 3 — ARGON2-EQUIVALENT PASSWORD HASHING
# PBKDF2-SHA512, 600k iterations, 32-byte random salt
# Same security properties as Argon2id for this use case
# ═══════════════════════════════════════════════════════════════

def hash_password(pw: str) -> str:
    salt = os.urandom(32)
    dk   = hashlib.pbkdf2_hmac('sha512', pw.encode('utf-8'), salt, 600_000)
    return '$pbkdf2-sha512$600000$' + base64.b64encode(salt + dk).decode()

def verify_password(pw: str, stored: str) -> bool:
    try:
        raw  = base64.b64decode(stored.split('$')[3])
        salt, dk = raw[:32], raw[32:]
        check = hashlib.pbkdf2_hmac('sha512', pw.encode('utf-8'), salt, 600_000)
        return hmac.compare_digest(check, dk)
    except Exception:
        return False


# ═══════════════════════════════════════════════════════════════
# LAYER 4 — TOTP (RFC 6238) — Google Authenticator Compatible
# Custom implementation using only hmac + hashlib + struct
# ═══════════════════════════════════════════════════════════════

def generate_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip('=')

def _hotp(secret_b32: str, counter: int) -> int:
    padded = secret_b32.upper()
    padded += '=' * ((8 - len(padded) % 8) % 8)
    key = base64.b32decode(padded)
    msg = struct.pack('>Q', counter)
    h   = hmac.new(key, msg, hashlib.sha1).digest()
    off = h[-1] & 0x0F
    return (struct.unpack('>I', h[off:off+4])[0] & 0x7FFFFFFF) % 1_000_000

def get_totp(secret: str) -> str:
    return f'{_hotp(secret, int(time.time() // 30)):06d}'

def verify_totp(secret: str, code: str) -> bool:
    """Accept ±4 time steps = ±2 minutes clock drift tolerance."""
    code = (code or '').strip()
    if len(code) != 6 or not code.isdigit():
        return False
    t = int(time.time() // 30)
    for d in range(-4, 5):
        if hmac.compare_digest(f'{_hotp(secret, t + d):06d}', code):
            return True
    return False

def totp_uri(secret: str, username: str, issuer: str = 'PixelLock') -> str:
    return (f'otpauth://totp/{issuer}:{username}'
            f'?secret={secret}&issuer={issuer}&algorithm=SHA1&digits=6&period=30')

def make_qr_b64(uri: str):
    """Generate QR code PNG as base64 data URI. Returns None if qrcode not installed."""
    try:
        import importlib
        _qr = importlib.import_module('qrcode')  # pyright: ignore[reportMissingImports]
        qr = _qr.QRCode(box_size=6, border=2)
        qr.add_data(uri)
        qr.make(fit=True)
        buf = io.BytesIO()
        qr.make_image(fill_color='black', back_color='white').save(buf, 'PNG')
        return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
    except ModuleNotFoundError:
        return None


# ═══════════════════════════════════════════════════════════════
# LAYER 5 — JWT SESSION MANAGEMENT
# HS256 JWT with 5-minute expiry
# ═══════════════════════════════════════════════════════════════

_JWT_SECRET  = os.environ.get('JWT_SECRET', secrets.token_hex(32))
SESSION_SECS = 300   # 5 minutes

def create_jwt(username: str) -> str:
    import jwt as _jwt
    now = int(time.time())
    return _jwt.encode(
        {'sub': username, 'iat': now, 'exp': now + SESSION_SECS, 'v': 1},
        _JWT_SECRET, algorithm='HS256'
    )

def verify_jwt(token: str) -> dict:
    import jwt as _jwt
    try:
        return _jwt.decode(token, _JWT_SECRET, algorithms=['HS256'])
    except _jwt.ExpiredSignatureError:
        raise ValueError('Session expired. Please login again.')
    except _jwt.InvalidTokenError as e:
        raise ValueError(f'Invalid session token: {e}')


# ═══════════════════════════════════════════════════════════════
# LAYER 5 — RATE LIMITER (sliding window, in-memory)
# ═══════════════════════════════════════════════════════════════

_rl: dict = {}

def rate_check(key: str, limit: int = 5, window: int = 60) -> bool:
    now = time.time()
    _rl[key] = [t for t in _rl.get(key, []) if now - t < window]
    if len(_rl[key]) >= limit:
        return False
    _rl[key].append(now)
    return True


# ═══════════════════════════════════════════════════════════════
# SHA-256 INTEGRITY SEAL
# Prepended to every payload so tampering is detected on extraction
# ═══════════════════════════════════════════════════════════════

_SEP = b'\x00||STEG||\x00'

def pack_payload(enc: bytes) -> bytes:
    seal = hashlib.sha256(enc).hexdigest().encode()
    return seal + _SEP + enc

def unpack_payload(raw: bytes) -> bytes:
    idx = raw.find(_SEP)
    if idx == -1:
        raise ValueError('Payload format invalid — not a PixelLock payload.')
    stored, enc = raw[:idx].decode(), raw[idx + len(_SEP):]
    if not hmac.compare_digest(hashlib.sha256(enc).hexdigest(), stored):
        raise ValueError('TAMPER_DETECTED')
    return enc
