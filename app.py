import os, base64, secrets, time, re, json, sys, site
from functools import wraps
from flask import Flask, request, jsonify, render_template

# Ensure the user site-packages (where pip may have installed Pillow) is
# available on sys.path so `from PIL import Image` works even when global
# site-packages cannot be written to.
try:
    user_site = site.getusersitepackages()
except Exception:
    user_site = None
if user_site and user_site not in sys.path:
    sys.path.insert(0, user_site)

from security import *

app = Flask(__name__, template_folder='templates', static_folder='static')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024   # 16 MB upload limit

USERS_FILE = os.path.join(os.path.dirname(__file__), 'users.json')
EMAIL_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._%+-]{0,62}[A-Za-z0-9])?@gmail\.com$")


def load_users():
    """Load users from disk, creating an empty file when missing."""
    if not os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'w', encoding='utf-8') as f:
            json.dump({}, f)
        return {}

    try:
        with open(USERS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        print('[WARN] users.json is invalid or unreadable. Starting with empty user store.')
        return {}


def save_users():
    """Persist users to disk using an atomic replace to reduce corruption risk."""
    tmp_file = f"{USERS_FILE}.tmp"
    with open(tmp_file, 'w', encoding='utf-8') as f:
        json.dump(USERS, f, indent=2)
    os.replace(tmp_file, USERS_FILE)

def cleanup_expired_data():
    """Remove stale/expired stego data from disk (not implemented for in-memory storage yet).
    This is a placeholder for future persistent storage cleanup.
    """
    print('[INIT] Data cleanup scheduled (if using persistent stego storage)')


# ── Persistent users + in-memory 2FA sessions ───────────────────────────────
USERS = load_users()   # username -> { email, pw_hash, totp_secret, verified }
PENDING_2FA = {}       # temp_token -> { username, expires_at }


# ════════════════════════════════════════════════════════════════
# DECORATORS
# ════════════════════════════════════════════════════════════════
# ── PASSWORD STRENGTH ──
def is_strong_password(pw):
    return (
        len(pw) >= 8 and
        re.search(r"[A-Z]", pw) and
        re.search(r"[a-z]", pw) and
        re.search(r"[0-9]", pw) and
        re.search(r"[!@#$%^&*]", pw)
    )

def is_valid_email(email):
    if not email:
        return False
    return bool(EMAIL_RE.fullmatch(email))

def require_auth(f):
    """Verify JWT token on every protected request."""
    @wraps(f)
    def wrapper(*args, **kwargs):
        hdr = request.headers.get('Authorization', '')
        if not hdr.startswith('Bearer '):
            return jsonify({'error': 'Missing authorization token.'}), 401
        try:
            payload = verify_jwt(hdr[7:])
            request.username = payload['sub']
            request.jwt_payload = payload
        except ValueError as e:
            return jsonify({'error': 'Unauthorized'}), 401
        return f(*args, **kwargs)
    return wrapper


def rate_limit(limit=5, window=60):
    """Sliding-window rate limiter keyed on IP + endpoint."""
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            key = f"{request.remote_addr}:{request.endpoint}"
            if not rate_check(key, limit, window):
                return jsonify({'error': f'Too many requests. Try again in {window}s.'}), 429
            return f(*args, **kwargs)
        return wrapper
    return decorator

# ════════════════════════════════════════════════════════════════
# FRONTEND
# ════════════════════════════════════════════════════════════════

@app.route('/')
def index():
    return render_template('landing.html')


@app.route('/login')
def login_page():
    return render_template('index.html')


# ════════════════════════════════════════════════════════════════
# AUTH — REGISTER
# ════════════════════════════════════════════════════════════════

@app.route('/api/register', methods=['POST'])
@rate_limit(limit=10, window=300)
def register():
    try:
        d = request.get_json(silent=True) or {}

        username = d.get('username')
        password = d.get('password')
        email = d.get('email')

        if not isinstance(username, str):
            username = ''
        if not isinstance(password, str):
            password = ''
        if not isinstance(email, str):
            email = ''

        username = username.strip().lower()
        password = password.strip()
        email = email.strip().lower()

        if not username:
            return jsonify({'error': 'Username is required'}), 400
        if not password:
            return jsonify({'error': 'Password is required'}), 400
        if not email:
            return jsonify({'error': 'Email is required'}), 400

        if username in USERS:
            return jsonify({'error': 'Username exists'}), 400

        if not is_valid_email(email):
            return jsonify({'error': 'Invalid email. Only @gmail.com addresses are allowed.'}), 400

        if not is_strong_password(password):
            return jsonify({'error': 'Weak password'}), 400

        totp_secret = generate_totp_secret()

        USERS[username] = {
            'email': email,
            'pw_hash': hash_password(password),
            'totp_secret': totp_secret,
            'verified': True
        }
        save_users()

        totp_setup_uri = totp_uri(totp_secret, username)
        totp_qr_image = make_qr_b64(totp_setup_uri)

        return jsonify({
            'message': 'Success',
            'totp_secret': totp_secret,
            'totp_uri': totp_setup_uri,
            'totp_qr_image': totp_qr_image,
        }), 200
    except Exception as e:
        print(f'[ERROR] Registration failed: {e}', flush=True)
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Registration failed: {str(e)}'}), 500

# ════════════════════════════════════════════════════════════════
# AUTH — LOGIN STEP 1 (password)
# ════════════════════════════════════════════════════════════════

@app.route('/api/login', methods=['POST'])
@rate_limit(limit=10, window=60)
def login():
    d = request.get_json(silent=True) or {}

    username = d.get('username')
    password = d.get('password')

    if not isinstance(username, str):
        username = ''
    if not isinstance(password, str):
        password = ''

    username = username.strip().lower()

    user = USERS.get(username)

    if not user:
        return jsonify({'error': 'Invalid credentials'}), 401

    if not verify_password(password, user['pw_hash']):
        return jsonify({'error': 'Invalid credentials'}), 401

    temp = secrets.token_hex(32)
    expires_at = time.time() + 300
    PENDING_2FA[temp] = {'username': username, 'expires_at': expires_at}
    print(f"[AUTH] temp_token created: {temp}")
    print(f"[AUTH] temp_token expires_at: {expires_at:.0f}, now: {time.time():.0f}")

    return jsonify({'temp_token': temp}), 200


# ════════════════════════════════════════════════════════════════
# AUTH — LOGIN STEP 2 (TOTP)
# ════════════════════════════════════════════════════════════════

@app.route('/api/verify-2fa', methods=['POST'])
@rate_limit(limit=20, window=60)
def verify_2fa():
    d = request.get_json(silent=True) or {}

    temp = d.get('temp_token')
    code = d.get('totp_code')
    if not isinstance(temp, str):
        temp = ''
    if not isinstance(code, str):
        code = ''

    temp = temp.strip()
    code = code.strip()

    if not temp:
        return jsonify({'error': 'temp_token is required'}), 400
    if not code:
        return jsonify({'error': 'totp_code is required'}), 400

    now = time.time()
    print(f"[AUTH] verify-2fa called with temp_token: {temp}")

    session = PENDING_2FA.get(temp)
    if not session:
        print(f"[AUTH] verify-2fa missing session for temp_token at now: {now:.0f}")
        return jsonify({'error': 'Invalid session token'}), 401

    expires_at = session.get('expires_at', session.get('expires', 0))
    print(f"[AUTH] verify-2fa expires_at: {expires_at:.0f}, now: {now:.0f}")

    if now > expires_at:
        PENDING_2FA.pop(temp, None)
        return jsonify({'error': 'Session expired'}), 401

    user = USERS[session['username']]

    if not verify_totp(user['totp_secret'], code):
        return jsonify({'error': 'Invalid 2FA code'}), 401

    del PENDING_2FA[temp]

    token = create_jwt(session['username'])

    return jsonify({
        'token': token,
        'username': session['username'],
        'session_expires_in': SESSION_SECS,
    }), 200


# ════════════════════════════════════════════════════════════════
# DEBUG — show current TOTP (remove before public deployment)
# ════════════════════════════════════════════════════════════════

@app.route('/api/debug/totp/<username>')
def debug_totp(username):
    user = USERS.get(username.lower())
    if not user:
        return jsonify({'error': 'User not found.'}), 404
    return jsonify({
        'username':                username,
        'current_valid_code':      get_totp(user['totp_secret']),
        'server_utc':              time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime()),
        'window_seconds_remaining': 30 - (int(time.time()) % 30),
        'note': 'Remove this endpoint before public deployment!',
    })


# ════════════════════════════════════════════════════════════════
# STEGANOGRAPHY — TEXT
# ════════════════════════════════════════════════════════════════

@app.route('/api/hide/text', methods=['POST'])
@require_auth
@rate_limit(limit=20, window=60)
def hide_text():
    d = request.get_json(silent=True) or {}
    cover = d.get('cover_text') or ''
    secret = d.get('secret_message') or ''
    key = d.get('encryption_key') or ''

    if not cover:
        return jsonify({'error': 'Cover text is required.'}), 400
    if not secret:
        return jsonify({'error': 'Secret message is required.'}), 400
    if not key:
        return jsonify({'error': 'Encryption key is required.'}), 400

    try:
        enc = aes_encrypt(secret.encode('utf-8'), key)
        payload = pack_payload(enc)
        stego = text_hide(cover, payload)
        return jsonify({'success': True, 'message': 'Completed', 'stego_text': stego}), 200
    except ValueError:
        return jsonify({'error': 'Operation failed.'}), 400

@app.route('/api/reveal/text', methods=['POST'])
@require_auth
@rate_limit(limit=20, window=60)
def reveal_text():
    d = request.get_json() or {}
    stego = d.get('stego_text')     or ''
    key   = d.get('encryption_key') or ''

    if not stego:
        return jsonify({'error': 'Stego text is required.'}), 400
    if not key:
        return jsonify({'error': 'Decryption key is required.'}), 400

    try:
        raw = text_reveal(stego)
        enc = unpack_payload(raw)
        msg = aes_decrypt(enc, key).decode('utf-8')
        return jsonify({'message': 'Completed', 'secret_message': msg, 'integrity_ok': True}), 200
    except ValueError as e:
        err = str(e)
        if 'TAMPER_DETECTED' in err:
            return jsonify({'error': 'Data validation failed.', 'tampered': True}), 400
        return jsonify({'error': 'Operation failed.'}), 400


# ════════════════════════════════════════════════════════════════
# STEGANOGRAPHY — IMAGE
# ════════════════════════════════════════════════════════════════

@app.route('/api/hide/image', methods=['POST'])
@require_auth
@rate_limit(limit=20, window=60)
def hide_image():
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided.'}), 400

    secret = request.form.get('secret_message') or ''
    key    = request.form.get('encryption_key')  or ''

    if not secret:
        return jsonify({'error': 'Secret message cannot be empty.'}), 400
    if len(key) < 6:
        return jsonify({'error': 'Encryption key must be at least 6 characters.'}), 400

    try:
        img_bytes = request.files['image'].read()
        enc       = aes_encrypt(secret.encode('utf-8'), key)
        payload   = pack_payload(enc)
        stego     = image_hide(img_bytes, payload)
        return jsonify({
            'success': True,
            'message': 'Completed',
            'stego_image': base64.b64encode(stego).decode(),
        }), 200
    except ValueError:
        return jsonify({'error': 'Operation failed.'}), 400


@app.route('/api/reveal/image', methods=['POST'])
@require_auth
@rate_limit(limit=20, window=60)
def reveal_image():
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided.'}), 400

    key = request.form.get('encryption_key') or ''
    if not key:
        return jsonify({'error': 'Decryption key is required.'}), 400

    try:
        raw = image_reveal(request.files['image'].read())
        enc = unpack_payload(raw)
        msg = aes_decrypt(enc, key).decode('utf-8')
        return jsonify({'message': 'Completed', 'secret_message': msg, 'integrity_ok': True}), 200
    except ValueError as e:
        err = str(e)
        if 'TAMPER_DETECTED' in err:
            return jsonify({'error': 'Data validation failed.', 'tampered': True}), 400
        return jsonify({'error': 'Operation failed.'}), 400


# ════════════════════════════════════════════════════════════════
# STEGANOGRAPHY — IMAGE IN IMAGE
# ════════════════════════════════════════════════════════════════

@app.route('/api/hide/image-image', methods=['POST'])
@require_auth
@rate_limit(limit=20, window=60)
def hide_image_in_image():
    if 'cover_image' not in request.files or 'secret_image' not in request.files:
        return jsonify({'error': 'Both cover image and secret image are required.'}), 400

    key = request.form.get('encryption_key') or ''

    if not key or len(key) < 6:
        return jsonify({'error': 'Encryption key must be at least 6 characters.'}), 400

    try:
        cover_bytes = request.files['cover_image'].read()
        secret_bytes = request.files['secret_image'].read()
        
        # Encrypt secret image data
        enc = aes_encrypt(secret_bytes, key)
        payload = pack_payload(enc)
        stego = image_hide(cover_bytes, payload)
        
        return jsonify({
            'success': True,
            'message': 'Completed',
            'stego_image': base64.b64encode(stego).decode(),
        }), 200
    except ValueError:
        return jsonify({'error': 'Operation failed.'}), 400


@app.route('/api/reveal/image-image', methods=['POST'])
@require_auth
@rate_limit(limit=20, window=60)
def reveal_image_from_image():
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided.'}), 400

    key = request.form.get('encryption_key') or ''
    if not key:
        return jsonify({'error': 'Decryption key is required.'}), 400

    try:
        raw = image_reveal(request.files['image'].read())
        enc = unpack_payload(raw)
        secret_image_bytes = aes_decrypt(enc, key)
        
        # Return as base64 for display
        return jsonify({
            'success': True,
            'message': 'Completed',
            'secret_image': base64.b64encode(secret_image_bytes).decode(),
            'integrity_ok': True
        }), 200
    except ValueError as e:
        err = str(e)
        if 'TAMPER_DETECTED' in err:
            return jsonify({'error': 'Data validation failed.', 'tampered': True}), 400
        return jsonify({'error': 'Operation failed.'}), 400


# ════════════════════════════════════════════════════════════════
# SESSION STATUS
# ════════════════════════════════════════════════════════════════

@app.route('/api/session', methods=['GET'])
@require_auth
def session_status():
    exp = request.jwt_payload.get('exp', 0)
    rem = max(0, int(exp - time.time()))
    return jsonify({'username': request.username, 'expires_in': rem, 'valid': rem > 0})



# ════════════════════════════════════════════════════════════════
# GLOBAL ERROR HANDLER
# ════════════════════════════════════════════════════════════════

@app.errorhandler(404)
def handle_404(e):
    return jsonify({'error': 'Endpoint not found'}), 404

@app.errorhandler(500)
def handle_500(e):
    print(f'[ERROR] Internal server error: {e}', flush=True)
    return jsonify({'error': 'Internal server error'}), 500

@app.errorhandler(Exception)
def handle_exception(e):
    print(f'[ERROR] Unhandled exception: {e}', flush=True)
    import traceback
    traceback.print_exc()
    return jsonify({'error': 'Internal server error'}), 500


# ════════════════════════════════════════════════════════════════
# ENTRY POINT
# ════════════════════════════════════════════════════════════════
if __name__ == '__main__':
    print('\n' + '='*50)
    print('  PixelLock')
    print('  http://localhost:5000')
    print('='*50 + '\n')
    app.run(debug=os.getenv('FLASK_DEBUG', 'False').lower() == 'true', port=5000)
