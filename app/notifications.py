
import os
import smtplib
import requests

from datetime import datetime
from email.message import EmailMessage


def create_alert_message():
    detection_time = datetime.now().strftime("%d %B %Y, %H:%M:%S")

    return (
        "SMART INTRUSION DETECTION SYSTEM\n\n"
        "SECURITY ALERT: An unknown person has been detected.\n\n"
        f"Detection time: {detection_time}\n\n"
        "Please check your security monitoring dashboard "
        "immediately."
    )



def send_email(subject, body, recipient=None):
    host = os.getenv("SMTP_HOST")
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD")

    # Use the supplied recipient, or the existing alert email.
    recipient = recipient or os.getenv("ALERT_EMAIL")

    if not all([host, username, password, recipient]):
        print("Email not configured.")
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = username
    message["To"] = recipient
    message.set_content(body)

    try:
        with smtplib.SMTP(
            host,
            int(os.getenv("SMTP_PORT", "587")),
            timeout=20
        ) as server:

            server.starttls()
            server.login(username, password)
            server.send_message(message)

        print(f"Email sent successfully to {recipient}.")
        return True

    except Exception as exc:
        print("Email error:", exc)
        return False



def send_sms(message):
    sid = os.getenv("TWILIO_ACCOUNT_SID")
    token = os.getenv("TWILIO_AUTH_TOKEN")
    sender = os.getenv("TWILIO_PHONE_NUMBER")
    recipient = os.getenv("OWNER_PHONE_NUMBER")

    if not all([sid, token, sender, recipient]):
        print("SMS not configured.")
        return False

    url = (
        f"https://api.twilio.com/2010-04-01/"
        f"Accounts/{sid}/Messages.json"
    )

    try:
        response = requests.post(
            url,
            auth=(sid, token),
            data={
                "From": sender,
                "To": recipient,
                "Body": message
            },
            timeout=20
        )

        response.raise_for_status()
        print("SMS alert submitted successfully.")
        return True

    except Exception as exc:
        print("SMS error:", exc)
        return False


def send_intrusion_alert():
    message = create_alert_message()

    email_ok = send_email(
        "SMART INTRUSION SYSTEM - SECURITY ALERT",
        message
    )

    sms_ok = send_sms(message)

    print("Notification results:")
    print("Email:", "SUCCESS" if email_ok else "FAILED")
    print("SMS:", "SUCCESS" if sms_ok else "FAILED")

    return {"email": email_ok, "sms": sms_ok}

