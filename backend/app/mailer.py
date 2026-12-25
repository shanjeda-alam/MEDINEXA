"""Transactional email. Messages never contain health information."""

import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.config import settings

logger = logging.getLogger("medinexa.mail")

_TEXT = {
    ("verify_email", "en"): (
        "Confirm your email",
        "Welcome to Medinexa AI.\n\nPlease confirm your email address by opening this link:\n\n{link}\n\n"
        "The link works once and expires in 48 hours. If you did not create this account, "
        "you can ignore this email.",
    ),
    ("verify_email", "bn"): (
        "আপনার ইমেইল নিশ্চিত করুন",
        "Medinexa AI-তে স্বাগতম।\n\nনিচের লিংকটি খুলে আপনার ইমেইল ঠিকানা নিশ্চিত করুন:\n\n{link}\n\n"
        "লিংকটি একবারই কাজ করবে এবং ৪৮ ঘণ্টা পর মেয়াদ শেষ হবে। আপনি এই অ্যাকাউন্ট না খুলে থাকলে "
        "ইমেইলটি উপেক্ষা করুন।",
    ),
    ("reset_password", "en"): (
        "Reset your password",
        "Someone asked to reset the password for this Medinexa AI account.\n\n"
        "To choose a new password, open this link:\n\n{link}\n\n"
        "The link works once and expires in 30 minutes. If this was not you, ignore this email. "
        "Your password will not change.",
    ),
    ("reset_password", "bn"): (
        "পাসওয়ার্ড রিসেট করুন",
        "এই Medinexa AI অ্যাকাউন্টের পাসওয়ার্ড রিসেট করার অনুরোধ করা হয়েছে।\n\n"
        "নতুন পাসওয়ার্ড দিতে নিচের লিংকটি খুলুন:\n\n{link}\n\n"
        "লিংকটি একবারই কাজ করবে এবং ৩০ মিনিট পর মেয়াদ শেষ হবে। আপনি অনুরোধ না করে থাকলে "
        "ইমেইলটি উপেক্ষা করুন। আপনার পাসওয়ার্ড বদলাবে না।",
    ),
}
# Sent when an admin decides. Both languages, because the reader's choice is not stored.
_TEXT["doctor_update", "en"] = _TEXT["doctor_update", "bn"] = (
    "Doctor account update / ডাক্তার অ্যাকাউন্টের আপডেট",
    "There is an update about your doctor account at Medinexa AI. Sign in to read it:\n\n"
    "আপনার Medinexa AI ডাক্তার অ্যাকাউন্টের একটি আপডেট আছে। দেখতে সাইন ইন করুন:\n\n{link}",
)
# Appointments: no name, time, reason or health detail, because email is not private.
_TEXT["appointment_request", "en"] = _TEXT["appointment_request", "bn"] = (
    "New appointment request / নতুন অ্যাপয়েন্টমেন্টের অনুরোধ",
    "You have a new or changed appointment request at Medinexa AI. Sign in to answer it:\n\n"
    "Medinexa AI-তে আপনার একটি নতুন বা পরিবর্তিত অ্যাপয়েন্টমেন্টের অনুরোধ আছে। উত্তর দিতে সাইন ইন করুন:\n\n{link}",
)
_TEXT["appointment_update", "en"] = _TEXT["appointment_update", "bn"] = (
    "Appointment update / অ্যাপয়েন্টমেন্টের আপডেট",
    "There is an update about an appointment at Medinexa AI. Sign in to read it:\n\n"
    "Medinexa AI-তে আপনার একটি অ্যাপয়েন্টমেন্টের আপডেট আছে। দেখতে সাইন ইন করুন:\n\n{link}",
)
_TEXT["blood_asked", "en"] = _TEXT["blood_asked", "bn"] = (
    "Someone near you needs blood / আপনার কাছাকাছি কারও রক্ত প্রয়োজন",
    "You are on the Medinexa AI donor list, and there is a new request. You decide whether to answer, and "
    "nothing is shared unless you accept. Sign in to read it, or to leave the list:\n\n"
    "আপনি Medinexa AI-এর রক্তদাতার তালিকায় আছেন এবং একটি নতুন অনুরোধ এসেছে। উত্তর দেবেন কি না তা আপনার সিদ্ধান্ত। "
    "আপনি গ্রহণ না করলে কিছুই জানানো হয় না। দেখতে বা তালিকা থেকে বের হতে সাইন ইন করুন:\n\n{link}",
)
_TEXT["blood_update", "en"] = _TEXT["blood_update", "bn"] = (
    "Blood request update / রক্তের অনুরোধের আপডেট",
    "There is an update about a blood request at Medinexa AI. Sign in to read it:\n\n"
    "Medinexa AI-তে রক্তের একটি অনুরোধের আপডেট আছে। দেখতে সাইন ইন করুন:\n\n{link}",
)
_TEXT["account_news", "en"] = _TEXT["account_news", "bn"] = (
    "News in your Medinexa AI account / আপনার Medinexa AI অ্যাকাউন্টে নতুন খবর",
    "There is something new in your Medinexa AI account. Sign in to read it:\n\n"
    "আপনার Medinexa AI অ্যাকাউন্টে নতুন কিছু আছে। দেখতে সাইন ইন করুন:\n\n{link}",
)


def connect() -> smtplib.SMTP:
    context = ssl.create_default_context()
    if settings.SMTP_SECURITY == "ssl":
        server = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15, context=context)
    else:
        server = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15)
        if settings.SMTP_SECURITY == "starttls":
            server.starttls(context=context)
    if settings.SMTP_USERNAME:
        server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
    return server


def send_link_email(to: str, purpose: str, link: str, language: str = "en") -> bool:
    subject, body = _TEXT[(purpose, "bn" if language == "bn" else "en")]
    message = EmailMessage()
    message["Subject"], message["From"], message["To"] = subject, settings.SMTP_FROM, to
    message["Auto-Submitted"] = "auto-generated"
    message.set_content(body.format(link=link))
    try:
        with connect() as server:
            server.send_message(message)
        return True
    except (OSError, smtplib.SMTPException) as exc:
        # The address and link are private, so only the failure type is logged.
        logger.error("Could not send %s email: %s", purpose, type(exc).__name__)
        return False
