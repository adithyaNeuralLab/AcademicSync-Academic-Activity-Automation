"""Intelligent Notification & Reminder Services (Email, WhatsApp-compatible, Calendar VALARM)."""

from __future__ import annotations

import smtplib
from dataclasses import dataclass, field
from datetime import datetime
from email.message import EmailMessage
from typing import Any, Callable, Dict, List, Optional


@dataclass
class NotificationMessage:
    """Structured notification dispatch record."""

    notification_id: str
    channel: str  # email | whatsapp | calendar | in_app
    recipient: str
    subject: str
    body: str
    category: str = "reminder"
    created_at: str = ""
    status: str = "queued"  # queued | sent | failed
    payload: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "notification_id": self.notification_id,
            "channel": self.channel,
            "recipient": self.recipient,
            "subject": self.subject,
            "body": self.body,
            "category": self.category,
            "created_at": self.created_at,
            "status": self.status,
            "payload": dict(self.payload),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NotificationMessage":
        return cls(**data)


class NotificationService:
    """Dispatches academic reminders via email, WhatsApp-compatible payloads, and calendar alerts."""

    def __init__(self, whatsapp_sender: Optional[Callable[[Dict[str, Any]], bool]] = None) -> None:
        self.outbox: List[NotificationMessage] = []
        self._whatsapp_sender = whatsapp_sender

    def send_email(
        self,
        recipient_email: str,
        subject: str,
        body: str,
        category: str = "reminder",
        smtp_config: Optional[Dict[str, Any]] = None,
    ) -> NotificationMessage:
        """Build and optionally deliver an email notification via SMTP."""
        msg_id = f"NTF-{len(self.outbox) + 1:04d}"
        status = "queued"
        if smtp_config:
            em = EmailMessage()
            em["From"] = smtp_config.get("from_addr", "academicsync@institution.edu")
            em["To"] = recipient_email
            em["Subject"] = subject
            em.set_content(body)
            with smtplib.SMTP(smtp_config["host"], int(smtp_config.get("port", 587)), timeout=10) as server:
                if smtp_config.get("use_tls", True):
                    server.starttls()
                if smtp_config.get("username") and smtp_config.get("password"):
                    server.login(smtp_config["username"], smtp_config["password"])
                server.send_message(em)
            status = "sent"

        record = NotificationMessage(
            notification_id=msg_id,
            channel="email",
            recipient=recipient_email,
            subject=subject,
            body=body,
            category=category,
            created_at=datetime.now().isoformat(timespec="seconds"),
            status=status,
            payload={"to": recipient_email, "subject": subject},
        )
        self.outbox.append(record)
        return record

    def send_whatsapp_compatible(
        self,
        phone_number: str,
        message_text: str,
        template_name: str = "academic_reminder",
        category: str = "reminder",
    ) -> NotificationMessage:
        """Format a WhatsApp Cloud API / Twilio-compatible message payload and invoke hook if set."""
        msg_id = f"NTF-{len(self.outbox) + 1:04d}"
        wa_payload = {
            "messaging_product": "whatsapp",
            "to": phone_number,
            "type": "text",
            "template": template_name,
            "text": {"body": message_text},
        }
        status = "queued"
        if self._whatsapp_sender is not None:
            status = "sent" if self._whatsapp_sender(wa_payload) else "failed"
        record = NotificationMessage(
            notification_id=msg_id,
            channel="whatsapp",
            recipient=phone_number,
            subject=template_name,
            body=message_text,
            category=category,
            created_at=datetime.now().isoformat(timespec="seconds"),
            status=status,
            payload=wa_payload,
        )
        self.outbox.append(record)
        return record

    def create_calendar_reminder(
        self,
        recipient: str,
        event_title: str,
        event_date_iso: str,
        trigger_minutes_before: int = 1440,
        category: str = "calendar_reminder",
    ) -> NotificationMessage:
        """Create an RFC 5545 VALARM calendar reminder payload."""
        msg_id = f"NTF-{len(self.outbox) + 1:04d}"
        ics_alarm = (
            "BEGIN:VALARM\r\n"
            "ACTION:DISPLAY\r\n"
            f"DESCRIPTION:{event_title} ({event_date_iso})\r\n"
            f"TRIGGER:-PT{int(trigger_minutes_before)}M\r\n"
            "END:VALARM\r\n"
        )
        record = NotificationMessage(
            notification_id=msg_id,
            channel="calendar",
            recipient=recipient,
            subject=f"Reminder: {event_title}",
            body=f"{event_title} scheduled on {event_date_iso}",
            category=category,
            created_at=datetime.now().isoformat(timespec="seconds"),
            status="queued",
            payload={"event_date": event_date_iso, "valarm": ics_alarm},
        )
        self.outbox.append(record)
        return record

    def dispatch_from_compliance(
        self,
        compliance_report: Dict[str, Any],
        default_recipient: str = "hod@institution.edu",
    ) -> List[NotificationMessage]:
        """Generate notifications for high/medium compliance findings."""
        dispatched: List[NotificationMessage] = []
        for f in compliance_report.get("findings", []):
            if f["severity"] in {"high", "medium"}:
                dispatched.append(
                    self.send_email(
                        recipient_email=default_recipient,
                        subject=f"[{f['severity'].upper()}] AcademicSync Compliance: {f['category']} ({f['target']})",
                        body=f["message"],
                        category=f["category"],
                    )
                )
        return dispatched

    def to_dict(self) -> Dict[str, Any]:
        return {"outbox": [m.to_dict() for m in self.outbox]}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NotificationService":
        svc = cls()
        svc.outbox = [NotificationMessage.from_dict(m) for m in data.get("outbox", [])]
        return svc
