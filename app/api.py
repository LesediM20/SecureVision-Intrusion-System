import os
import hmac
import uuid
import csv
import io
import time
import cv2
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import numpy as np
from pathlib import Path
from dotenv import load_dotenv

from fastapi import FastAPI, Request, Form, HTTPException, Depends, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from .vision_engine import VisionEngine
from .camera_service import CameraService
from .alarm import AlarmSystem
from .intrusion_monitor import IntrusionMonitor
from .evidence_manager import EvidenceManager
from .database import (initialise_database, get_events, add_authorised_user,
    get_authorised_users, delete_authorised_user, get_owner_profile,
    update_owner_profile, get_activity, get_dashboard_stats, get_report_counts,
    get_notifications, log_activity, record_notification, update_authorised_user,
    get_recognition_failures,get_admin_account,create_admin_account,create_password_reset_token,get_valid_password_reset_token,reset_admin_password)
from .notifications import send_email

BASE_DIR = Path(__file__).resolve().parent.parent
PRIVATE_FACE_DIR = BASE_DIR / "intrusion_data" / "face_registry"
PRIVATE_FACE_DIR.mkdir(parents=True, exist_ok=True)
load_dotenv(BASE_DIR / ".env")

def hash_password(password):
    """Securely hash a password using scrypt."""
    salt = secrets.token_bytes(16)

    password_hash = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1
    )

    return f"scrypt${salt.hex()}${password_hash.hex()}"


def verify_password(password, stored_hash):
    """Verify a password against its stored hash."""
    try:
        algorithm, salt_hex, hash_hex = stored_hash.split("$")

        if algorithm != "scrypt":
            return False

        salt = bytes.fromhex(salt_hex)
        expected_hash = bytes.fromhex(hash_hex)

        actual_hash = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=16384,
            r=8,
            p=1
        )

        return hmac.compare_digest(actual_hash, expected_hash)

    except (ValueError, TypeError):
        return False

app = FastAPI(title="SecureVision Intrusion Detection System")
app.add_middleware(SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET", "CHANGE_ME_BEFORE_USE"),
    same_site="lax", https_only=os.getenv("COOKIE_HTTPS_ONLY", "false").lower() == "true")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@app.on_event("startup")
def startup():
    initialise_database()

    # Create the administrator account only if one does not exist.
    admin = get_admin_account()

    if admin is None:
        admin_email = os.getenv("ADMIN_EMAIL") or os.getenv("ALERT_EMAIL")
        admin_password = os.getenv("ADMIN_PASSWORD") or os.getenv("PASSWORD")

        if not admin_email or not admin_password:
            raise RuntimeError(
                "ADMIN_EMAIL and ADMIN_PASSWORD must be configured "
                "in the .env file for the first administrator setup."
            )

        create_admin_account(
            admin_email.strip().lower(),
            hash_password(admin_password)
        )

    vision = VisionEngine()
    vision.refresh_authorised_users()
    camera = CameraService(vision)
    app.state.monitor = IntrusionMonitor(
        camera, AlarmSystem(), EvidenceManager(camera)
    )


@app.on_event("shutdown")
def shutdown():
    monitor = getattr(app.state, "monitor", None)
    if monitor:
        monitor.disarm()
        monitor.reset_alarm()


def require_login(request: Request):
    if not request.session.get("authenticated"):
        raise HTTPException(status_code=401, detail="Please log in.")


def get_monitor(request: Request):
    monitor = getattr(request.app.state, "monitor", None)
    if monitor is None:
        raise HTTPException(status_code=503, detail="System is still starting.")
    return monitor


def render(request, name, **context):
    return templates.TemplateResponse(request=request, name=name, context={"request": request, **context})


def read_face_upload(contents):
    if not contents or len(contents) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Upload a valid image no larger than 8 MB.")
    arr = np.frombuffer(contents, dtype=np.uint8)
    image = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(status_code=400, detail="The uploaded file is not a supported image.")
    return image


def save_private_photo(image):
    filename = f"face_{uuid.uuid4().hex}.jpg"
    path = PRIVATE_FACE_DIR / filename
    if not cv2.imwrite(str(path), image):
        raise HTTPException(status_code=500, detail="Could not save the face photograph.")
    return path


@app.get("/")
def home(request: Request):
    return RedirectResponse("/dashboard" if request.session.get("authenticated") else "/login")

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return render(request, "login.html")

@app.post("/login")
async def login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...)
):
    admin = get_admin_account()

    if admin is None:
        return render(
            request,
            "login.html",
            error="Administrator account is not configured."
        )

    entered_email = email.strip().lower()

    email_correct = hmac.compare_digest(
        entered_email,
        admin["email"]
    )

    password_correct = verify_password(
        password,
        admin["password_hash"]
    )

    if email_correct and password_correct:
        request.session["authenticated"] = True
        request.session["admin_email"] = admin["email"]

        log_activity("ACCOUNT", "Administrator signed in.")

        return RedirectResponse("/dashboard", status_code=303)

    return render(
        request,
        "login.html",
        error="Incorrect email or password. Please try again."
    )

@app.get("/forgot-password", response_class=HTMLResponse)
def forgot_password_page(request: Request):
    return render(request, "forgot_password.html")


@app.post("/forgot-password")
async def forgot_password(
    request: Request,
    email: str = Form(...)
):
    admin = get_admin_account()

    entered_email = email.strip().lower()

    # Always display the same response to avoid revealing
    # whether an email address belongs to the administrator.
    message = (
        "If the administrator email is registered, "
        "a password reset link will be sent."
    )

    if admin and hmac.compare_digest(entered_email, admin["email"]):

        # Generate a secure reset token.
        reset_token = secrets.token_urlsafe(32)

        # Store only the token's SHA-256 hash.
        token_hash = hashlib.sha256(
            reset_token.encode("utf-8")
        ).hexdigest()

        # Token expires after 30 minutes.
        expires_at = (
            datetime.now(timezone.utc) + timedelta(minutes=30)
        ).isoformat()

        create_password_reset_token(token_hash, expires_at)

        # Build the password reset link.
        reset_link = (
            str(request.base_url).rstrip("/")
            + "/reset-password?token="
            + reset_token
        )

        email_body = (
            "SECUREVISION PASSWORD RESET\n\n"
            "A password reset was requested for your administrator account.\n\n"
            f"Click the link below to reset your password:\n\n"
            f"{reset_link}\n\n"
            "This link expires in 30 minutes and can only be used once.\n\n"
            "If you did not request this reset, you can ignore this email."
        )

        send_email(
            "SecureVision - Password Reset",
            email_body,
            recipient=admin["email"]
        )

    return render(
        request,
        "forgot_password.html",
        message=message
    )
  
@app.get("/reset-password", response_class=HTMLResponse)
def reset_password_page(request: Request):
    token = request.query_params.get("token", "")

    if not token:
        return render(
            request,
            "reset_password.html",
            error="Invalid or missing password reset link.",
            token=""
        )

    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    valid_token = get_valid_password_reset_token(token_hash)

    if valid_token is None:
        return render(
            request,
            "reset_password.html",
            error="This reset link is invalid or has expired. Request a new one.",
            token=""
        )

    return render(
        request,
        "reset_password.html",
        token=token
    )


@app.post("/reset-password")
async def reset_password(
    request: Request,
    token: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...)
):
    if len(password) < 12:
        return render(
            request,
            "reset_password.html",
            error="Your password must contain at least 12 characters.",
            token=token
        )

    if password != confirm_password:
        return render(
            request,
            "reset_password.html",
            error="The passwords do not match. Please try again.",
            token=token
        )

    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    valid_token = get_valid_password_reset_token(token_hash)

    if valid_token is None:
        return render(
            request,
            "reset_password.html",
            error="This reset link is invalid or has expired. Request a new one.",
            token=""
        )

    new_password_hash = hash_password(password)

    success = reset_admin_password(
        token_hash,
        new_password_hash
    )

    if not success:
        return render(
            request,
            "reset_password.html",
            error="Password reset failed. Please request a new link.",
            token=""
        )

    request.session.clear()

    return RedirectResponse("/login", status_code=303)

@app.get("/logout")
def logout(request: Request):
    if request.session.get("authenticated"):
        log_activity("ACCOUNT", "Administrator signed out.")
    request.session.clear()
    return RedirectResponse("/login")

@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, _: None = Depends(require_login)):
    monitor = get_monitor(request)
    return render(request, "dashboard.html", status=monitor.get_status(), stats=get_dashboard_stats(),
                  activity=get_activity(8), owner=get_owner_profile())

@app.get("/api/status")
def system_status(request: Request, _: None = Depends(require_login)):
    return get_monitor(request).get_status()

@app.get("/api/dashboard")
def dashboard_data(request: Request, _: None = Depends(require_login)):
    return {"status": get_monitor(request).get_status(), "stats": get_dashboard_stats(), "activity": get_activity(8)}

@app.post("/api/arm")
def arm_system(request: Request, _: None = Depends(require_login)):
    monitor = get_monitor(request)
    ok = monitor.arm()
    return {"success": ok, "status": monitor.get_status(), "message": "Monitoring armed." if ok else "Camera could not be started."}

@app.post("/api/disarm")
def disarm_system(request: Request, _: None = Depends(require_login)):
    monitor = get_monitor(request)
    monitor.disarm()
    return {"success": True, "status": monitor.get_status()}

@app.post("/api/alarm/activate")
def activate_alarm(request: Request, _: None = Depends(require_login)):
    monitor = get_monitor(request); monitor.activate_alarm(); return monitor.get_status()

@app.post("/api/alarm/silence")
def silence_alarm(request: Request, _: None = Depends(require_login)):
    monitor = get_monitor(request); monitor.silence_alarm(); return monitor.get_status()

@app.post("/api/alarm/reset")
def reset_alarm(request: Request, _: None = Depends(require_login)):
    monitor = get_monitor(request); monitor.reset_alarm(); return monitor.get_status()

@app.get("/video_feed")
def video_feed(request: Request, _: None = Depends(require_login)):
    monitor = get_monitor(request)
    def frames():
        import time
        while True:
            frame = monitor.camera.get_display_frame()
            if frame is None:
                time.sleep(0.2); continue
            ok, buffer = cv2.imencode(".jpg", frame)
            if ok:
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + buffer.tobytes() + b"\r\n"
            time.sleep(0.05)
    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")

@app.get("/people", response_class=HTMLResponse)
def people_page(request: Request, _: None = Depends(require_login)):
    users = get_authorised_users()
    for user in users:
        user["photo_name"] = Path(user["photo_path"]).name if user.get("photo_path") else None
    return render(request, "people.html", users=users)

@app.get("/api/users")
def users_list(request: Request, _: None = Depends(require_login)):
    return get_authorised_users()

@app.post("/api/users")
async def create_user(request: Request, name: str = Form(...), photo: UploadFile = File(...), _: None = Depends(require_login)):
    name = name.strip()
    if not name or len(name) > 80:
        raise HTTPException(status_code=400, detail="Enter a name between 1 and 80 characters.")
    image = read_face_upload(await photo.read())
    monitor = get_monitor(request)
    try:
        embedding, _ = monitor.camera.vision.extract_embedding(image)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    photo_path = save_private_photo(image)
    user_id = add_authorised_user(name, embedding.astype(np.float32).tobytes(), str(photo_path))
    log_activity("PEOPLE", f"Authorised person '{name}' was registered.")
    return {"success": True, "id": user_id, "message": f"{name} was enrolled as an authorised person."}

@app.put("/api/users/{user_id}")
async def replace_user_face(user_id: int, request: Request, name: str = Form(...), photo: UploadFile = File(...), _: None = Depends(require_login)):
    name = name.strip()
    if not name or len(name) > 80:
        raise HTTPException(status_code=400, detail="Enter a name between 1 and 80 characters.")
    image = read_face_upload(await photo.read())
    monitor = get_monitor(request)
    try:
        embedding, _ = monitor.camera.vision.extract_embedding(image)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    photo_path = save_private_photo(image)
    old_path = update_authorised_user(user_id, name, embedding.astype(np.float32).tobytes(), str(photo_path))
    if old_path is None:
        photo_path.unlink(missing_ok=True)
        raise HTTPException(status_code=404, detail="Authorised person not found.")
    try:
        Path(old_path).unlink(missing_ok=True)
    except OSError:
        pass
    log_activity("PEOPLE", f"Authorised face registration for '{name}' was updated.")
    return {"success": True, "message": f"{name}'s authorised face registration was updated."}

@app.delete("/api/users/{user_id}")
def remove_user(user_id: int, request: Request, _: None = Depends(require_login)):
    photo_path = delete_authorised_user(user_id)
    if photo_path is None:
        raise HTTPException(status_code=404, detail="Authorised person not found.")
    try:
        Path(photo_path).unlink(missing_ok=True)
    except OSError:
        pass
    log_activity("PEOPLE", f"Authorised person record #{user_id} was deleted.")
    return {"success": True}

@app.get("/owner", response_class=HTMLResponse)
def owner_page(request: Request, _: None = Depends(require_login)):
    owner = get_owner_profile()
    owner["photo_name"] = Path(owner["photo_path"]).name if owner.get("photo_path") else None
    return render(request, "owner.html", owner=owner)

@app.get("/api/owner")
def owner_details(request: Request, _: None = Depends(require_login)):
    profile = get_owner_profile()
    profile["embedding_registered"] = (BASE_DIR / "intrusion_data" / "owner_face.npy").is_file()
    return profile

@app.post("/api/owner")
async def update_owner(request: Request, name: str = Form(...), photo: UploadFile = File(...), _: None = Depends(require_login)):
    name = name.strip()
    if not name or len(name) > 80:
        raise HTTPException(status_code=400, detail="Enter the owner's name (maximum 80 characters).")
    image = read_face_upload(await photo.read())
    monitor = get_monitor(request)
    try:
        embedding, _ = monitor.camera.vision.extract_embedding(image)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    owner_file = BASE_DIR / "intrusion_data" / "owner_face.npy"
    temp_file = owner_file.with_suffix(".tmp.npy")
    photo_path = save_private_photo(image)
    try:
        np.save(temp_file, embedding.astype(np.float32))
        os.replace(temp_file, owner_file)
    except Exception:
        photo_path.unlink(missing_ok=True)
        temp_file.unlink(missing_ok=True)
        raise
    monitor.camera.vision.set_owner_embedding(embedding)
    old_owner_photo = update_owner_profile(name, str(photo_path))
    if old_owner_photo and old_owner_photo != str(photo_path):
        try:
            Path(old_owner_photo).unlink(missing_ok=True)
        except OSError:
            pass
    log_activity("OWNER", "Owner face profile was updated.")
    return {"success": True, "message": "Owner face profile updated. Authorised-person records were not changed."}

@app.get("/api/face-photo/{filename}")
def face_photo(filename: str, request: Request, _: None = Depends(require_login)):
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")
    path = (PRIVATE_FACE_DIR / filename).resolve()
    if path.parent != PRIVATE_FACE_DIR.resolve() or not path.is_file():
        raise HTTPException(status_code=404, detail="Photo not found.")
    return FileResponse(path)

@app.get("/history", response_class=HTMLResponse)
def history_page(request: Request, _: None = Depends(require_login)):
    return render(request, "history.html", events=get_events(250))

@app.get("/evidence", response_class=HTMLResponse)
def evidence_page(request: Request, date: str = "", _: None = Depends(require_login)):
    events = get_events(500)
    if date:
        events = [e for e in events if (e.get("timestamp") or "").startswith(date)]
    for event in events:
        event["image_name"] = Path(event["image_path"]).name if event["image_path"] else None
        event["video_name"] = Path(event["video_path"]).name if event["video_path"] else None
    return render(request, "evidence.html", events=events, date_filter=date)

@app.get("/evidence-file/{filename}")
def evidence_file(filename: str, request: Request, _: None = Depends(require_login)):
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")
    evidence_dir = (BASE_DIR / "evidence" / "local").resolve()
    file_path = (evidence_dir / filename).resolve()
    if file_path.parent != evidence_dir or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Evidence not found.")
    return FileResponse(file_path)

@app.get("/api/camera/snapshot")
def camera_snapshot(request: Request, _: None = Depends(require_login)):
    camera = get_monitor(request).camera
    was_running = bool(camera.thread and camera.thread.is_alive())
    if not was_running and not camera.start():
        raise HTTPException(status_code=503, detail=camera.error or "Could not start webcam.")
    try:
        result = None
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            result = camera.get_latest_result()
            if result is not None:
                break
            time.sleep(0.1)
        if result is None:
            raise HTTPException(status_code=504, detail="No camera frame was received.")
        ok, encoded = cv2.imencode(".jpg", result["frame"])
        if not ok:
            raise HTTPException(status_code=500, detail="Could not encode camera image.")
        return Response(content=encoded.tobytes(), media_type="image/jpeg")
    finally:
        if not was_running:
            camera.stop()

@app.get("/recognition", response_class=HTMLResponse)
def recognition_page(request: Request, _: None = Depends(require_login)):
    return render(request, "recognition.html", failures=get_recognition_failures(250))

@app.get("/api/reports/export")
def export_report(request: Request, _: None = Depends(require_login)):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Event ID", "Timestamp UTC", "Event Type", "Description", "Notification Status"])
    for event in get_events(10000):
        writer.writerow([event.get("id"), event.get("timestamp"), event.get("event_type"), event.get("description"), event.get("notification_status")])
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=securevision_intrusion_report.csv"})

@app.get("/activity", response_class=HTMLResponse)
def activity_page(request: Request, _: None = Depends(require_login)):
    return render(request, "activity.html", activity=get_activity(300))

@app.get("/reports", response_class=HTMLResponse)
def reports_page(request: Request, _: None = Depends(require_login)):
    return render(request, "reports.html", stats=get_dashboard_stats(), daily=get_report_counts())

@app.get("/notifications", response_class=HTMLResponse)
def notifications_page(request: Request, _: None = Depends(require_login)):
    return render(request, "notifications.html", notifications=get_notifications(100),
                  email_configured=all(os.getenv(k) for k in ["SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD", "ALERT_EMAIL"]),
                  sms_configured=all(os.getenv(k) for k in ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_PHONE_NUMBER", "OWNER_PHONE_NUMBER"]))

@app.post("/api/notifications/test")
def test_notification(request: Request, _: None = Depends(require_login)):
    recipient = os.getenv("ALERT_EMAIL")
    if not recipient:
        raise HTTPException(status_code=400, detail="Email alert recipient is not configured in .env.")
    sent = send_email("Smart Intrusion System - Test Notification", "This is a test email from your Smart Intrusion Detection System.")
    status = "SENT" if sent else "FAILED"
    record_notification(None, "EMAIL TEST", status, "Administrator test notification")
    log_activity("NOTIFICATION", f"Test email result: {status}.")
    if not sent:
        raise HTTPException(status_code=502, detail="The test email could not be sent. Check the local SMTP settings.")
    return {"success": True, "message": f"Test email sent to {recipient}."}

@app.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, _: None = Depends(require_login)):
    return render(request, "settings.html",
        email_configured=all(os.getenv(k) for k in ["SMTP_HOST", "SMTP_USERNAME", "SMTP_PASSWORD", "ALERT_EMAIL"]),
        sms_configured=all(os.getenv(k) for k in ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_PHONE_NUMBER", "OWNER_PHONE_NUMBER"]),
        https_only=os.getenv("COOKIE_HTTPS_ONLY", "false").lower() == "true")
