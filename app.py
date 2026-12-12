from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, abort, Response, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
import re
import json
import hashlib
import secrets
import logging
import threading
import numpy as np
from PIL import Image
from datetime import datetime, timezone, timedelta
import uuid
import csv
import shutil
import io
import random
from io import StringIO
from sqlalchemy import func, or_
# New library password reset link 
from itsdangerous import URLSafeTimedSerializer
from sqlalchemy.exc import IntegrityError
from flask_wtf.csrf import CSRFProtect, CSRFError
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
try:                                   # optional: read a local .env file (never commit it)
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from inference import (ALLOWED_EXTENSIONS, InvalidImageError, LeafClassifier,
                       ModelNotAvailableError, allowed_file)

# ================================================================
# APP CONFIGURATION & INITIALIZATION
# ================================================================
app = Flask(__name__)
# Set SECRET_KEY in the environment for any real deployment. Without it a random key is
# generated at start-up (sessions and reset links then stop working after a restart).
_secret = os.environ.get('SECRET_KEY')
if not _secret:
    _secret = secrets.token_hex(32)
    print("[setup] SECRET_KEY is not set: using a temporary random key (set SECRET_KEY in .env).")
app.config['SECRET_KEY'] = _secret
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024   # 8 MB per upload
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('SESSION_COOKIE_SECURE', '0') == '1'   # set to 1 behind HTTPS
app.config['WTF_CSRF_TIME_LIMIT'] = None             # token valid for the whole session
PASSWORD_MIN_LENGTH = 8

# --- DATABASE NAME UPDATED TO MANGOLEAFSCAN ---
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///mangoleafscan.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# --- Email Configuration (Gmail SMTP) ---
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 465
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME', 'admin@example.com')
# Gmail app password, set as an environment variable (never commit it)
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD', '')
app.config['MAIL_USE_TLS'] = False
app.config['MAIL_USE_SSL'] = True

mail = Mail(app)

# --- CSRF protection and rate limiting ---
csrf = CSRFProtect(app)
limiter = Limiter(get_remote_address, app=app, default_limits=[],
                  storage_uri=os.environ.get('RATELIMIT_STORAGE_URI', 'memory://'),
                  enabled=os.environ.get('RATELIMIT_ENABLED', '1') != '0')
ADMIN_EMAIL = (os.environ.get('ADMIN_EMAIL') or app.config['MAIL_USERNAME']).strip().lower()
# Password-reset links must not be built from the (client-controlled) Host header in production:
# set PUBLIC_BASE_URL (for example https://leaf.example.org) and, optionally, TRUSTED_HOSTS.
PUBLIC_BASE_URL = (os.environ.get('PUBLIC_BASE_URL') or '').strip().rstrip('/')
_trusted = [h.strip() for h in (os.environ.get('TRUSTED_HOSTS') or '').split(',') if h.strip()]
if _trusted:
    app.config['TRUSTED_HOSTS'] = _trusted
MAIL_SEND_ASYNC = os.environ.get('MAIL_SEND_ASYNC', '1') != '0'     # reset e-mails are sent in the background
if not app.config['MAIL_PASSWORD']:
    print("[setup] MAIL_PASSWORD is not set: password-reset e-mails cannot be sent (set MAIL_USERNAME and MAIL_PASSWORD in .env).")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# --- Directory Path Management ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.config['UPLOAD_FOLDER'] = os.environ.get('UPLOAD_FOLDER', os.path.join(BASE_DIR, 'static', 'uploads'))
app.config['PROFILE_FOLDER'] = os.path.join(BASE_DIR, 'static', 'profiles')
app.config['IMAGES_ASSETS'] = os.path.join(BASE_DIR, 'static', 'images')

# Ensure necessary system folders exist on startup
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['PROFILE_FOLDER'], exist_ok=True)
os.makedirs(app.config['IMAGES_ASSETS'], exist_ok=True)

db = SQLAlchemy(app)
migrate = Migrate(app, db)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# ================================================================
# PASSWORD RESET TOKEN HELPERS
# ================================================================
def _pw_fingerprint(user):
    return hashlib.sha256(user.password.encode()).hexdigest()[:20]

def generate_reset_token(user):
    """Signed, time-limited token that stops working once the password has been changed."""
    serializer = URLSafeTimedSerializer(app.config['SECRET_KEY'])
    return serializer.dumps({"e": user.email, "f": _pw_fingerprint(user)}, salt='password-reset-salt')

def confirm_reset_token(token, expiration=3600):
    """Returns the matching User, or None if the token is invalid, expired or already used."""
    serializer = URLSafeTimedSerializer(app.config['SECRET_KEY'])
    try:
        data = serializer.loads(token, salt='password-reset-salt', max_age=expiration)
        user = User.query.filter_by(email=data.get("e")).first()
    except Exception:
        return None
    return user if user and data.get("f") == _pw_fingerprint(user) else None

def password_error(pwd):
    if not pwd or len(pwd) < PASSWORD_MIN_LENGTH:
        return f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
    if len(pwd) > 128:
        return "Password is too long (maximum 128 characters)."
    return None

def external_url(endpoint, **values):
    """Absolute URL for e-mails: uses PUBLIC_BASE_URL when configured, otherwise the request's own host."""
    if PUBLIC_BASE_URL:
        return PUBLIC_BASE_URL + url_for(endpoint, **values)
    return url_for(endpoint, _external=True, **values)

def send_mail(msg, background=False):
    """Send a message. With background=True the request is not blocked by a slow or unreachable mail server."""
    if background and MAIL_SEND_ASYNC:
        def _run():
            with app.app_context():
                try:
                    mail.send(msg)
                except Exception:
                    app.logger.exception("background mail failed")
        threading.Thread(target=_run, daemon=True).start()
        return
    mail.send(msg)

def remove_static_file(rel_path):
    """Delete a stored upload ('uploads/<name>' or 'profiles/<name>') if, and only if, it lies inside that folder."""
    if not rel_path or rel_path == "profiles/default.png" or '/' not in rel_path:
        return
    kind, name = rel_path.split('/', 1)
    root = {'uploads': app.config['UPLOAD_FOLDER'], 'profiles': app.config['PROFILE_FOLDER']}.get(kind)
    if not root:
        return
    try:
        root_abs = os.path.abspath(root)
        target = os.path.abspath(os.path.join(root, name))
        if os.path.commonpath([target, root_abs]) != root_abs or not os.path.isfile(target):
            return
        os.remove(target)
    except (OSError, ValueError):
        app.logger.warning("could not remove stored file %s", rel_path)

def delete_predictions(query):
    """Delete prediction rows together with their stored photos (privacy: no orphaned images)."""
    rows = query.all()
    for p in rows:
        remove_static_file(p.image_path)
        db.session.delete(p)
    return len(rows)

def valid_profile_image(file_storage):
    """Accept only real JPG/PNG/WEBP/BMP images (checked by content, not by name)."""
    ext = os.path.splitext(file_storage.filename)[1].lower().lstrip('.')
    if ext not in {"jpg", "jpeg", "png", "webp", "bmp"}:
        return False
    try:
        Image.open(file_storage.stream).verify()
        return True
    except Exception:
        return False
    finally:
        file_storage.stream.seek(0)

# ================================================================
# DATABASE MODELS (ORM)
# ================================================================
class User(UserMixin, db.Model):
    """Stores user credentials and profile information"""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=True)
    phone = db.Column(db.String(20), unique=True, nullable=True)
    password = db.Column(db.String(200), nullable=False)
    date_joined = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    is_admin = db.Column(db.Boolean, default=False)
    is_blocked = db.Column(db.Boolean, default=False)
    profile_image = db.Column(db.String(255), default="profiles/default.png")

class Prediction(db.Model):
    """Stores history of leaf scans and AI results"""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    image_path = db.Column(db.String(255), nullable=False)
    prediction_result = db.Column(db.String(100), nullable=False)
    confidence = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

class Ticket(db.Model):
    """Stores support inquiries"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

class Subscriber(db.Model):
    """Stores email addresses for newsletter"""
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False)
    date_subscribed = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# ================================================================
# NLP ADVICE & TREATMENT LOGIC
# ================================================================
ADVICE_DISCLAIMER = ("General information only. This is a research prototype, not a replacement for an agricultural expert. "
                     "Confirm the diagnosis and any treatment with your local agricultural extension service.")

def get_nlp_advice(prediction):
    """Fixed, general descriptions per class (not generated by the model and not expert-reviewed).
    No product names or doses are given on purpose."""
    advice_map = {
        "Anthracnose": {"info": "A fungal disease. Typical signs are dark brown to black spots or patches that spread in warm, humid weather.",
                        "cure": "General practice: remove and dispose of badly affected leaves and fallen debris, avoid overhead watering and improve air circulation. Ask your local extension service which treatment, timing and dose apply to your area."},
        "Bacterial Canker": {"info": "A bacterial disease. Typical signs are raised, dark, angular lesions that may crack.",
                             "cure": "General practice: remove and dispose of affected parts, disinfect pruning tools and avoid wounding the tree. Ask your local extension service about approved treatments."},
        "Cutting Weevil": {"info": "An insect pest. Damage appears as clean cuts or clipped young leaves.",
                           "cure": "General practice: monitor new growth and remove fallen cut leaves. Ask your local extension service about registered control options."},
        "Die Back": {"info": "A disease in which twigs and leaves dry and brown from the tip inward.",
                     "cure": "General practice: prune affected branches below the dead section with clean tools and dispose of the cuttings. Seek local expert advice on follow-up treatment."},
        "Gall Midge": {"info": "An insect pest. Typical signs are small raised bumps (galls) on the leaf surface.",
                       "cure": "General practice: remove heavily affected leaves or shoots and monitor new growth. Ask your local extension service about registered control options."},
        "Healthy": {"info": "The model found no sign of the conditions it knows. This does not rule out other problems.",
                    "cure": "No action is suggested from this image alone. Keep monitoring your trees."},
        "Powdery Mildew": {"info": "A fungal disease. Typical sign is a whitish to grey powdery coating on young leaves or flowers.",
                           "cure": "General practice: improve air circulation and remove badly affected parts. Ask your local extension service about suitable treatments."},
        "Sooty Mould": {"info": "A dark film that grows on honeydew left by sap-sucking insects. The insects are usually the underlying problem.",
                        "cure": "General practice: check for sap-sucking insects and manage them with local expert guidance; the mould itself is usually secondary."},
        "Other": {"info": "The image was not recognized with enough confidence as one of the known classes. It may not be a mango leaf, or the photo may be unclear.",
                  "cure": "Try a clear, well-lit photo of a single leaf, or ask an expert."},
    }
    return advice_map.get(prediction, {"cure": "Consult an expert.", "info": "No description available."})

# ================================================================
# AI MODEL (loading and prediction live in inference.py)
# ================================================================
logging.basicConfig(level=logging.INFO)
classifier = LeafClassifier()
CLASS_NAMES = classifier.class_names
if not classifier.available:
    print(f"CRITICAL: {classifier.load_error}")

# ================================================================
# SECURITY: headers and error handlers
# ================================================================
@app.after_request
def set_security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return resp

def _wants_json():
    return request.path.startswith(("/predict_ajax", "/chatbot_query", "/subscribe", "/submit_ticket", "/admin/api"))

def _error(code, message):
    if _wants_json():
        return jsonify(success=False, error=message, message=message), code
    return Response(message, status=code, mimetype="text/plain")

@app.errorhandler(CSRFError)
def handle_csrf(e):    return _error(400, "Your session expired or the request was not valid. Please reload the page and try again.")
@app.errorhandler(413)
def handle_too_large(e): return _error(413, "The file is too large (maximum 8 MB).")
@app.errorhandler(429)
def handle_rate(e):    return _error(429, "Too many requests. Please wait a moment and try again.")
@app.errorhandler(403)
def handle_forbidden(e): return _error(403, "You do not have permission to do that.")
@app.errorhandler(404)
def handle_missing(e):
    return (render_template('404.html'), 404) if not _wants_json() else _error(404, "Not found.")
@app.errorhandler(500)
def handle_server_error(e):
    app.logger.exception("Unhandled server error")
    return _error(500, "Something went wrong on the server. Please try again later.")

# ================================================================
# ROUTES
# ================================================================

@app.route('/')
def home(): return render_template('index.html')

@app.route('/about')
def about(): return render_template('about.html')

@app.route('/dashboard')
@login_required
def dashboard(): return render_template('dashboard.html')

@app.route('/legal')
def legal(): return redirect(url_for('terms'))

@app.route('/terms')
def terms(): return render_template('terms.html')

@app.route('/privacy-policy')
def privacy(): return render_template('terms.html', anchor='privacy-section')

@app.route('/help')
def help_page(): return render_template('help.html')

@app.route('/contact')
def contact(): return redirect(url_for('help_page'))

# --- NEW CHATBOT ROUTE (NLP Logic) ---
@app.route('/chatbot_query', methods=['POST'])
@login_required
@limiter.limit("60 per minute")
def chatbot_query():
    data = request.get_json(silent=True) or {}
    user_msg = str(data.get("message", ""))[:300].lower().strip()
    
    # NLP Response Logic
    if any(greet in user_msg for greet in ["hi", "hello", "salam"]):
        reply = f"Hello {current_user.username}! I am your Mango Assistant. How can I help you today?"
    elif "anthracnose" in user_msg:
        advice = get_nlp_advice("Anthracnose")
        reply = f"{advice['info']} Treatment: {advice['cure']}"
    elif "canker" in user_msg:
        advice = get_nlp_advice("Bacterial Canker")
        reply = f"{advice['info']} Treatment: {advice['cure']}"
    elif "die back" in user_msg:
        advice = get_nlp_advice("Die Back")
        reply = f"{advice['info']} Treatment: {advice['cure']}"
    elif "rizwan" in user_msg:
        reply = "Muhammad Rizwan developed this AI system to help mango farmers using deep learning."
    elif "how" in user_msg and "work" in user_msg:
        reply = "Upload a clear photo of a mango leaf on the Dashboard. The model suggests a likely class with a confidence score, and the app shows general information. It is a research prototype, not an expert diagnosis."
    else:
        reply = "I only know a few topics (anthracnose, canker, die back). For a prediction, upload an image of the leaf in your Dashboard."
    
    return jsonify({"success": True, "reply": reply})

# --- SUBSCRIPTION & TICKETS ---
@app.route('/subscribe', methods=['POST'])
@limiter.limit("10 per hour")
def subscribe():
    email = (request.form.get('email') or '').strip()[:150]
    if not email or not EMAIL_RE.match(email): return jsonify(success=False, message="A valid email is required"), 400
    if Subscriber.query.filter_by(email=email).first():
        return jsonify(success=True, message="Already subscribed!")
    try:
        db.session.add(Subscriber(email=email))
        db.session.commit()
        return jsonify(success=True, message="Subscribed successfully!")
    except Exception:
        db.session.rollback(); app.logger.exception("subscribe failed")
        return jsonify(success=False, message="Could not subscribe right now."), 500

@app.route('/submit_ticket', methods=['POST'])
@limiter.limit("10 per hour")
def submit_ticket():
    name = (request.form.get('name') or '').strip()[:150]
    email = (request.form.get('email') or '').strip()[:150]
    subject = (request.form.get('subject') or '').strip()[:200]
    message = (request.form.get('message') or '').strip()[:5000]
    if not all([name, email, subject, message]) or not EMAIL_RE.match(email):
        return jsonify(success=False, message="All fields are required and the email must be valid"), 400
    try:
        db.session.add(Ticket(name=name, email=email, subject=subject, message=message))
        db.session.commit()
        return jsonify(success=True, message="Ticket submitted!")
    except Exception:
        db.session.rollback(); app.logger.exception("ticket failed")
        return jsonify(success=False, message="Could not submit the ticket right now."), 500

# --- PREDICTION AJAX ---
@app.route('/predict_ajax', methods=['POST'])
@login_required
@limiter.limit("30 per minute")
def predict_ajax():
    file = request.files.get('file')
    if not file or file.filename == '':
        return jsonify(success=False, error="No file selected")

    if not allowed_file(file.filename):
        return jsonify(success=False, error="Please upload a JPG, PNG, WEBP or BMP image.")
    if not classifier.available:
        return jsonify(success=False, error="The AI model is not available on the server.")

    unique_name = uuid.uuid4().hex
    safe_name = secure_filename(file.filename)
    stem, ext = os.path.splitext(safe_name)
    filename = f"{unique_name}_{(stem[:60] or 'upload')}{ext[:10]}"      # bounded: very long names would exceed OS limits
    save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(save_path)

    try:
        result = classifier.predict_file(save_path)
        res, conf = result.label, result.confidence
    except InvalidImageError:
        os.remove(save_path)
        return jsonify(success=False, error="That file could not be read as an image.")
    except ModelNotAvailableError:
        os.remove(save_path)
        return jsonify(success=False, error="The AI model is not available on the server.")
    except Exception:
        app.logger.exception("Prediction failed")
        os.remove(save_path)
        return jsonify(success=False, error="Prediction failed. Please try another image.")

    advice = get_nlp_advice(res)
    db_path = f"uploads/{filename}"

    new_p = Prediction(user_id=current_user.id, image_path=db_path, prediction_result=res, confidence=conf)
    db.session.add(new_p)
    db.session.commit()

    return jsonify(
        success=True, prediction=res, confidence=f"{conf*100:.1f}%",
        image_url=url_for('static', filename=db_path),
        cure=advice['cure'], info=advice['info'], disclaimer=ADVICE_DISCLAIMER
    )

# --- HISTORY ---
@app.route('/history')
@login_required
def history():
    preds = Prediction.query.filter_by(user_id=current_user.id).order_by(Prediction.created_at.desc()).all()
    return render_template('history.html', predictions=preds)

@app.route('/delete_history/<int:id>', methods=['POST'])
@login_required
def delete_history(id):
    pred = db.session.get(Prediction, id)
    if pred and pred.user_id == current_user.id:
        remove_static_file(pred.image_path)
        db.session.delete(pred)
        db.session.commit()
        flash("Record deleted.", "info")
    return redirect(url_for('history'))

@app.route('/clear_all_history', methods=['POST'])
@login_required
def clear_all_history():
    delete_predictions(Prediction.query.filter_by(user_id=current_user.id))
    db.session.commit()
    flash("History cleared.", "warning")
    return redirect(url_for('history'))

@app.route('/download_history')
@login_required
def download_history():
    preds = Prediction.query.filter_by(user_id=current_user.id).order_by(Prediction.created_at.desc()).all()
    def generate():
        data = StringIO()
        writer = csv.writer(data)
        writer.writerow(['Date', 'Result', 'Confidence', 'Path'])
        yield data.getvalue()
        for p in preds:
            data.seek(0); data.truncate(0)
            writer.writerow([p.created_at, p.prediction_result, p.confidence, p.image_path])
            yield data.getvalue()
    response = Response(generate(), mimetype='text/csv')
    response.headers.set("Content-Disposition", "attachment", filename="my_history.csv")
    return response

# ================================================================
# ADMIN ROUTES
# ================================================================

@app.route('/admin/api/stats')
@login_required
def admin_api_stats():
    """API for Admin Dashboard Live Update"""
    if not current_user.is_admin: abort(403)
    
    total = Prediction.query.count()
    healthy = Prediction.query.filter_by(prediction_result='Healthy').count()
    other = Prediction.query.filter_by(prediction_result='Other').count()
    diseased = total - healthy - other
    
    try:
        import psutil
        cpu = psutil.cpu_percent()
        ram = psutil.virtual_memory().percent
        disk = psutil.disk_usage('/').percent
    except:
        cpu = round(random.uniform(10, 30), 1)
        ram = round(random.uniform(40, 60), 1)
        disk = 50

    return jsonify({
        "total": total, "healthy": healthy, "diseased": diseased, "other": other,
        "cpu": cpu, "ram": ram, "disk": disk,
        "last_sync": datetime.now().strftime("%H:%M:%S")
    })

@app.route('/admin')
@login_required
def admin():
    if not current_user.is_admin: abort(403)
    
    # FETCH ALL USERS (Updated to ensure profile images are accessible)
    all_users = User.query.order_by(User.date_joined.desc()).all()
    
    total_scans = Prediction.query.count()
    healthy_count = Prediction.query.filter_by(prediction_result='Healthy').count()
    other_count = Prediction.query.filter_by(prediction_result='Other').count()
    diseased_count = total_scans - healthy_count - other_count
    
    stats = db.session.query(Prediction.prediction_result, func.count(Prediction.id)).group_by(Prediction.prediction_result).all()
    labels = [s[0] for s in stats]
    counts = [s[1] for s in stats]

    # Passing all_users to template
    return render_template('admin.html',
        users=all_users,
        predictions=Prediction.query.order_by(Prediction.created_at.desc()).limit(50).all(),
        tickets=Ticket.query.order_by(Ticket.created_at.desc()).all(),
        subscribers=Subscriber.query.all(),
        total_scans=total_scans, healthy=healthy_count, diseased=diseased_count,
        other=other_count, labels=labels, counts=counts
    )

@app.route('/admin/reply_ticket/<int:id>', methods=['POST'])
@login_required
def reply_ticket(id):
    if not current_user.is_admin: abort(403)
    ticket = db.session.get(Ticket, id)
    reply_msg = request.form.get('reply_message')
    
    if ticket and reply_msg:
        try:
            msg = Message(
                subject=f"Re: {ticket.subject}",
                recipients=[ticket.email],
                body=f"Hello {ticket.name},\n\n{reply_msg}\n\n- MangoLeafScan Team",
                sender=app.config['MAIL_USERNAME']
            )
            mail.send(msg)
            db.session.delete(ticket)
            db.session.commit()
            flash("Reply sent & ticket resolved.", "success")
        except Exception as e:
            app.logger.exception("reply email failed")
            flash("The email could not be sent. Check the mail settings.", "danger")
    return redirect(url_for('admin'))

@app.route('/admin/delete_ticket/<int:id>', methods=['POST'])
@login_required
def delete_ticket(id):
    if not current_user.is_admin: abort(403)
    t = db.session.get(Ticket, id)
    if t:
        db.session.delete(t)
        db.session.commit()
        flash("Ticket deleted.", "success")
    return redirect(url_for('admin'))

@app.route('/admin/delete_prediction/<int:id>', methods=['POST'])
@login_required
def delete_prediction_admin(id):
    if not current_user.is_admin: abort(403)
    p = db.session.get(Prediction, id)
    if p:
        remove_static_file(p.image_path)
        db.session.delete(p)
        db.session.commit()
        flash("Scan record deleted.", "success")
    return redirect(url_for('admin'))

@app.route('/admin/block_user/<int:user_id>', methods=['POST'])
@login_required
def block_user(user_id):
    if not current_user.is_admin: abort(403)
    user = db.session.get(User, user_id)
    if user and (user.email or '').lower() != ADMIN_EMAIL and user.id != current_user.id:
        user.is_blocked = not user.is_blocked
        db.session.commit()
        flash(f"User {'blocked' if user.is_blocked else 'unblocked'}.", "info")
    return redirect(url_for('admin'))

@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    if not current_user.is_admin: abort(403)
    user = db.session.get(User, user_id)
    if user and (user.email or '').lower() != ADMIN_EMAIL and user.id != current_user.id:
        delete_predictions(Prediction.query.filter_by(user_id=user.id))
        remove_static_file(user.profile_image)
        db.session.delete(user)
        db.session.commit()
        flash("User deleted.", "warning")
    return redirect(url_for('admin'))

@app.route('/admin/export-full-csv')
@login_required
def export_full_csv():
    if not current_user.is_admin: abort(403)
    preds = Prediction.query.all()
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(['ID', 'User', 'Result', 'Conf', 'Date'])
    for p in preds:
        writer.writerow([p.id, p.user_id, p.prediction_result, p.confidence, p.created_at])
    return Response(output.getvalue(), mimetype='text/csv', headers={"Content-Disposition": "attachment;filename=full_dump.csv"})

@app.route('/admin/manual-backup')
@login_required
def manual_backup_db():
    if not current_user.is_admin: abort(403)
    if db.engine.url.get_backend_name() != 'sqlite':
        flash("Database download is only available for SQLite databases.", "warning")
        return redirect(url_for('admin'))
    db_path = db.engine.url.database or ''
    if not os.path.isabs(db_path):
        db_path = os.path.join(app.instance_path, db_path)
    if os.path.exists(db_path):
        return send_file(db_path, as_attachment=True, download_name=f"backup_{datetime.now().strftime('%Y%m%d')}.db")
    flash("Database file not found.", "danger")
    return redirect(url_for('admin'))

@app.route('/admin/email-subscribers', methods=['POST'])
@login_required
def email_subscribers():
    if not current_user.is_admin: abort(403)
    sub = (request.form.get('subject') or '').strip()
    msg_body = (request.form.get('message') or '').strip()
    if not sub or not msg_body:
        flash("Subject and message are required.", "warning")
        return redirect(url_for('admin'))
    try:
        with mail.connect() as conn:
            for s in Subscriber.query.all():
                conn.send(Message(recipients=[s.email], body=msg_body, subject=sub, sender=app.config['MAIL_USERNAME']))
        flash("Newsletter sent!", "success")
    except Exception:
        app.logger.exception("newsletter failed")
        flash("The newsletter could not be sent. Check the mail settings.", "danger")
    return redirect(url_for('admin'))

@app.route('/admin/purge-logs', methods=['POST'])
@login_required
def purge_old_logs():
    if not current_user.is_admin: abort(403)
    limit = datetime.now(timezone.utc) - timedelta(days=30)
    delete_predictions(Prediction.query.filter(Prediction.created_at < limit))
    db.session.commit()
    flash("Old logs purged (including their stored photos).", "success")
    return redirect(url_for('admin'))

# --- AUTH ROUTES ---
@app.route('/login', methods=['GET', 'POST'])
@limiter.limit("10 per minute; 60 per hour", methods=["POST"])
def login():
    if current_user.is_authenticated: return redirect(url_for('home'))
    if request.method == 'POST':
        idn = (request.form.get('identifier') or '').strip()
        pwd = request.form.get('password') or ''
        user = User.query.filter(or_(func.lower(User.email) == idn.lower(), User.phone == idn)).first() if idn else None
        if user and check_password_hash(user.password, pwd):
            if user.is_blocked:
                flash("Account blocked.", "danger")
                return redirect(url_for('login'))
            login_user(user)
            return redirect(url_for('admin' if user.is_admin else 'home'))
        flash("Invalid credentials.", "danger")
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
@limiter.limit("10 per hour", methods=["POST"])
def register():
    if current_user.is_authenticated: return redirect(url_for('home'))
    if request.method == 'POST':
        uname = (request.form.get('username') or '').strip()[:150]
        email = (request.form.get('email') or '').strip()[:150].lower()
        phone = (request.form.get('phone') or '').strip()
        pwd = request.form.get('password') or ''
        confirm_pwd = request.form.get('confirm_password') or ''

        if not uname:
            flash("Username is required.", "danger")
            return render_template('register.html')
        if email and not EMAIL_RE.match(email):
            flash("Please enter a valid email address.", "danger")
            return render_template('register.html')
        # 1. Confirm Password Check
        if pwd != confirm_pwd:
            flash("Passwords do not match!", "danger")
            return render_template('register.html')
        if password_error(pwd):
            flash(password_error(pwd), "danger")
            return render_template('register.html')

        # 2. Existing User Check
        email_exists = User.query.filter(func.lower(User.email) == email).first() if email else False
        phone_exists = User.query.filter_by(phone=phone).first() if phone else False

        if email_exists or phone_exists:
            flash("User already exists with this Email or Phone.", "danger")
        elif User.query.filter_by(username=uname).first():
            flash("Username already taken.", "danger")
        else:
            u = User(
                username=uname, 
                email=email if email else None, 
                phone=phone if phone else None, 
                password=generate_password_hash(pwd)
            )
            db.session.add(u)
            db.session.commit()
            flash("Registered successfully! Please login.", "success")
            return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()[:150]
        email = (request.form.get('email') or '').strip()[:150].lower()
        phone = (request.form.get('phone') or '').strip()[:20]
        if email and not EMAIL_RE.match(email):
            flash("Please enter a valid email address.", "danger")
            return render_template('profile.html')
        if email and User.query.filter(func.lower(User.email) == email, User.id != current_user.id).first():
            flash("That username, email or phone number is already in use.", "danger")
            return render_template('profile.html')

        if username: current_user.username = username
        if email: current_user.email = email
        if phone: current_user.phone = phone

        f = request.files.get('profile_image')
        old_image = None
        if f and f.filename:
            if not valid_profile_image(f):
                flash("Profile photo must be a valid JPG, PNG, WEBP or BMP image.", "danger")
                db.session.rollback()
                return render_template('profile.html')
            ext = os.path.splitext(f.filename)[1].lower()
            fn = f"{uuid.uuid4().hex}{ext}"
            f.save(os.path.join(app.config['PROFILE_FOLDER'], fn))
            old_image, current_user.profile_image = current_user.profile_image, f"profiles/{fn}"

        try:
            db.session.commit()
            if f and f.filename and old_image:
                remove_static_file(old_image)          # the replaced photo is no longer needed
            flash("Profile updated.", "success")
        except IntegrityError:
            db.session.rollback()
            flash("That username, email or phone number is already in use.", "danger")
        except Exception:
            db.session.rollback(); app.logger.exception("profile update failed")
            flash("Profile could not be updated.", "danger")

    return render_template('profile.html')

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))

# ================================================================
# FORGOT & RESET PASSWORD SYSTEM (UPDATED)
# ================================================================
@app.route('/forgot_password', methods=['GET', 'POST'])
@limiter.limit("5 per hour", methods=["POST"])
def forgot_password():
    if request.method == 'POST':
        method = request.form.get('reset_method')
        generic = "If an account with that email exists, a reset link has been sent."
        if method == 'email':
            email_target = (request.form.get('identifier_email') or '').strip().lower()
            user = User.query.filter(func.lower(User.email) == email_target).first() if email_target else None
            if user:
                reset_url = external_url('reset_with_token', token=generate_reset_token(user))
                try:
                    msg = Message("Password Reset - MangoLeafScan AI", sender=app.config['MAIL_USERNAME'], recipients=[user.email])
                    msg.body = f"Hello {user.username},\n\nTo reset your password, open the link below:\n{reset_url}\n\nThe link expires in 1 hour and works once. If you did not ask for this, ignore this email."
                    send_mail(msg, background=True)
                except Exception:
                    app.logger.exception("reset email failed")
            flash(generic, "info")
        elif method == 'phone':
            flash("Reset by SMS is not available. Please use your email address.", "info")
        return redirect(url_for('login'))

    return render_template('forgot_password.html')

@app.route('/reset_password/<token>', methods=['GET', 'POST'])
@limiter.limit("20 per hour", methods=["POST"])
def reset_with_token(token):
    user = confirm_reset_token(token)
    if not user:
        flash("The reset link is invalid, expired or already used.", "danger")
        return redirect(url_for('login'))

    if request.method == 'POST':
        pwd = request.form.get('password') or ''
        cpwd = request.form.get('confirm_password') or ''
        if pwd != cpwd:
            flash("Passwords do not match!", "danger")
            return render_template('reset_password.html', token=token)
        if password_error(pwd):
            flash(password_error(pwd), "danger")
            return render_template('reset_password.html', token=token)
        user.password = generate_password_hash(pwd)
        db.session.commit()
        flash("Your password has been updated! Please login.", "success")
        return redirect(url_for('login'))

    return render_template('reset_password.html', token=token)

# ================================================================
# STARTUP
# ================================================================
def init_database():
    """Create tables and the first admin account (password comes from ADMIN_PASSWORD)."""
    with app.app_context():
        db.create_all()
        admin_email = ADMIN_EMAIL
        if not User.query.filter(func.lower(User.email) == admin_email).first():
            admin_password = os.environ.get('ADMIN_PASSWORD')
            if not admin_password:
                admin_password = uuid.uuid4().hex[:12]
                print(f"[setup] ADMIN_PASSWORD not set. Temporary admin password: {admin_password}")
            admin_user = User(username="Rizwan Admin", email=admin_email,
                              phone=os.environ.get('ADMIN_PHONE') or None, is_admin=True,
                              password=generate_password_hash(admin_password))
            db.session.add(admin_user)
            db.session.commit()

init_database()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)
