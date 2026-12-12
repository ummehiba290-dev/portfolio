
import os
import smtplib
import imaplib
import email
import html as html_lib
import re
import uuid
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import List, Dict, Any, Optional


def _extract_bounced_recipient(msg, body: str = "") -> str:
    """Extract a failed recipient from common DSN headers and MIME parts."""
    candidates = []
    for header in ("X-Failed-Recipients", "Final-Recipient", "Original-Recipient"):
        candidates.extend(msg.get_all(header, []))
    for part in msg.walk() if msg.is_multipart() else [msg]:
        if part.get_content_type() == "message/delivery-status":
            payload = part.get_payload()
            for block in payload if isinstance(payload, list) else []:
                for header in ("Final-Recipient", "Original-Recipient", "X-Failed-Recipients"):
                    candidates.extend(block.get_all(header, []))
    candidates.append(body)
    patterns = (
        r"Final-Recipient:\s*rfc822;\s*([^\s;<>]+)",
        r"Original-Recipient:\s*rfc822;\s*([^\s;<>]+)",
        r"rfc822;\s*([^\s;<>]+)",
        r"X-Failed-Recipients:\s*([^\s,;<>]+)",
        r"undelivered to\s+([^\s<>]+@[^\s<>]+)",
    )
    for candidate in candidates:
        value = str(candidate or "")
        for pattern in patterns:
            match = re.search(pattern, value, re.I)
            if match:
                address = email.utils.parseaddr(match.group(1).strip(" <>.,;"))[1].lower()
                if address and "@" in address and "\r" not in address and "\n" not in address:
                    return address
        address = email.utils.parseaddr(value.strip())[1].lower()
        if "@" in address and " " not in address and "\r" not in address and "\n" not in address:
            return address
    return ""


class EmailCommander:
    def __init__(
        self,
        user: Optional[str] = None,
        password: Optional[str] = None,
        audit_mode: Optional[bool] = None
    ):
        self.user = user or os.getenv("GMAIL_USER", "").strip()
        self.password = password or os.getenv("GMAIL_APP_PASSWORD", "")
        self.last_message_id = ""

        # Strict Boolean Check: Preserve explicit False
        if audit_mode is not None:
            self.audit_mode = bool(audit_mode)
        else:
            env_val = os.getenv("AUDIT_MODE", "true").lower().strip()
            self.audit_mode = env_val not in ("false", "0", "no", "production", "prod")

    def verify_connectivity(self) -> bool:
        """Verify Gmail SMTP and IMAP authentication without sending a message."""
        if self.audit_mode:
            return True
        if not self.user or not self.password:
            print("[EMAIL PREFLIGHT] Gmail credentials missing; live sending blocked.")
            return False
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=12) as smtp:
                smtp.login(self.user, self.password)
            with imaplib.IMAP4_SSL("imap.gmail.com", 993) as imap:
                imap.login(self.user, self.password)
                imap.logout()
            print("[EMAIL PREFLIGHT] Gmail SMTP and IMAP authentication verified.")
            return True
        except Exception as exc:
            print(f"[EMAIL PREFLIGHT] Gmail connection/authentication failed ({type(exc).__name__}); live sending blocked.")
            return False

    @staticmethod
    def _valid_recipient(recipient: str) -> bool:
        if not isinstance(recipient, str) or any(ch in recipient for ch in "\r\n"):
            return False
        address = email.utils.parseaddr(recipient)[1].strip()
        if address != recipient.strip() or address.count("@") != 1:
            return False
        local, domain = address.rsplit("@", 1)
        return bool(local and domain and "." in domain and not domain.startswith(".") and not domain.endswith("."))

    def dispatch_cold_email(
        self,
        recipient: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None
    ) -> bool:
        """Dispatches an outbound email or simulates safely in audit mode."""
        if self.audit_mode:
            print("[AUDIT MODE] Cold email simulated; recipient and subject are redacted.")
            return True

        if not self._valid_recipient(recipient) or not isinstance(subject, str) or any(ch in subject for ch in "\r\n"):
            print("[EMAIL ERROR] Invalid recipient or subject header; message blocked.")
            return False
        if not isinstance(body_text, str) or not body_text.strip():
            print("[EMAIL ERROR] Empty email body; message blocked.")
            return False
        # Normalize legacy escaped line breaks at the final transport boundary.
        body_text = body_text.replace("\\n", "\n")

        if self.user.strip().lower() != "ummehiba290@gmail.com":
            print("[EMAIL ERROR] Non-canonical sender identity; live dispatch blocked.")
            return False

        if not self.user or not self.password:
            print("[EMAIL ERROR] Missing GMAIL credentials for live dispatch.")
            return False

        postal_address = os.getenv("BUSINESS_POSTAL_ADDRESS", "").strip()
        if not postal_address or os.getenv("BUSINESS_POSTAL_ADDRESS_VERIFIED", "").strip().lower() != "true":
            print("[EMAIL ERROR] Verified business mailing address missing; commercial dispatch blocked.")
            return False

        canonical_disclosure = "This is an advertisement from Ummehiba Enterprises."
        canonical_portfolio = "https://ummehiba290-dev.github.io/portfolio/"
        canonical_email = "ummehiba290@gmail.com"

        def strip_disclosure_lines(content: str) -> str:
            markers = (
                "business solicitation/advertisement",
                "this email is a business solicitation",
                "this is an advertisement from ummehiba enterprises",
            )
            return "\n".join(
                line for line in content.splitlines()
                if not any(marker in line.casefold() for marker in markers)
            ).rstrip()

        # Remove legacy and canonical disclosure variants, then append one
        # canonical line at the transport boundary. This also repairs old drafts.
        body_text = strip_disclosure_lines(body_text)
        if "ummehiba.com" in body_text.casefold() or "info@ummehiba.com" in body_text.casefold():
            print("[EMAIL ERROR] Unapproved legacy brand identity in body; live dispatch blocked.")
            return False
        if canonical_portfolio not in body_text:
            body_text = body_text.rstrip() + "\n\nPortfolio: " + canonical_portfolio
        if canonical_email not in body_text:
            body_text = body_text.rstrip() + "\n" + canonical_email

        def missing_footer_parts(content: str) -> list[str]:
            folded = content.casefold()
            parts = []
            if "71-75 shelton street" not in folded:
                parts.append("Business mailing address: " + postal_address)
            if "reply stop" not in folded:
                parts.append("Reply STOP to opt out. We will suppress further outreach.")
            return parts

        text_footer_parts = missing_footer_parts(body_text)
        if text_footer_parts:
            body_text = body_text.rstrip() + "\n\n" + "\n".join(text_footer_parts)
        # Keep exactly one disclosure immediately before the postal address.
        text_lines = body_text.splitlines()
        address_index = next(
            (i for i, line in enumerate(text_lines)
             if line.strip().casefold().startswith(("business postal address:", "business mailing address:"))),
            len(text_lines),
        )
        text_lines.insert(address_index, canonical_disclosure)
        body_text = "\n".join(text_lines).rstrip()

        if body_html:
            # Remove disclosure variants and place one canonical paragraph
            # immediately before the postal-address block.
            body_html = re.sub(
                r"<(?:p|div)\\b[^>]*>.*?(?:business solicitation/advertisement|this email is a business solicitation|this is an advertisement from ummehiba enterprises).*?</(?:p|div)>",
                "",
                body_html,
                flags=re.IGNORECASE | re.DOTALL,
            )
            html_footer_parts = missing_footer_parts(body_html)
            if html_footer_parts:
                escaped_parts = [html_lib.escape(part) for part in html_footer_parts]
                body_html = body_html.rstrip() + "<hr><p>" + "<br>".join(escaped_parts) + "</p>"
            disclosure_html = "<p>" + html_lib.escape(canonical_disclosure) + "</p>"
            address_match = re.search(
                r"<(?:p|div)\\b[^>]*>\\s*(?:Business postal address:|Business mailing address:)",
                body_html,
                re.IGNORECASE,
            )
            if address_match:
                body_html = body_html[:address_match.start()] + disclosure_html + body_html[address_match.start():]
            else:
                body_html = body_html.rstrip() + disclosure_html

        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = f"Ummehiba Enterprises <{canonical_email}>"
            msg["Reply-To"] = canonical_email
            msg["To"] = recipient
            msg["Message-ID"] = email.utils.make_msgid(domain="gmail.com")
            msg["X-Ummehiba-Brand-Email"] = canonical_email
            msg["X-Ummehiba-Portfolio"] = canonical_portfolio
            msg["X-Ummehiba-Campaign"] = "agency-first-contact-v1"
            msg["List-Unsubscribe"] = f"<mailto:{canonical_email}?subject=STOP>"
            msg.set_content(body_text)
            if body_html:
                msg.add_alternative(body_html, subtype="html")

            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as server:
                server.login(self.user, self.password)
                server.send_message(msg)
            self.last_message_id = str(msg["Message-ID"])
            print("[LIVE EMAIL SENT] SMTP accepted the message; recipient details are redacted.")
            return True
        except Exception as e:
            print(f"[SMTP DISPATCH ERROR] Delivery failed ({type(e).__name__}); recipient and server details are redacted.")
            return False

    def send_email(self, recipient: str, subject: str, body: str) -> bool:
        return self.dispatch_cold_email(recipient, subject, body)

    def fetch_inbound_replies(self, max_fetch: int = 10) -> List[Dict[str, Any]]:
        """Fetch unseen replies and delivery-status notifications using stable IMAP UIDs."""
        if self.audit_mode or not self.user or not self.password:
            print("[AUDIT MODE] IMAP Reply Ingestion Simulated.")
            return []

        replies = []
        try:
            with imaplib.IMAP4_SSL("imap.gmail.com", 993) as imap:
                imap.login(self.user, self.password)
                imap.select("INBOX")
                status, messages = imap.uid("search", None, "UNSEEN")
                if status != "OK" or not messages[0]:
                    return []

                for uid in messages[0].split()[-max_fetch:]:
                    result, data = imap.uid("fetch", uid, "(RFC822)")
                    if result != "OK":
                        continue
                    raw_email = next((part[1] for part in data if isinstance(part, tuple)), None)
                    if not raw_email:
                        continue
                    msg = email.message_from_bytes(raw_email)
                    from_addr = email.utils.parseaddr(msg.get("From"))[1].lower().strip()
                    subject = msg.get("Subject", "")

                    body = ""
                    html_body = ""
                    parts = msg.walk() if msg.is_multipart() else [msg]
                    for part in parts:
                        content_type = part.get_content_type()
                        if content_type not in ("text/plain", "text/html"):
                            continue
                        raw_body = part.get_payload(decode=True) or b""
                        charset = part.get_content_charset() or "utf-8"
                        decoded = raw_body.decode(charset, errors="replace")
                        if content_type == "text/plain" and not body:
                            body = decoded
                        elif content_type == "text/html" and not html_body:
                            html_body = decoded
                    if not body and html_body:
                        body = html_lib.unescape(re.sub(r"<[^>]+>", " ", html_body))
                    body = body.strip()

                    is_bounce = (
                        any(marker in from_addr for marker in ("mailer-daemon", "postmaster", "delivery-status", "mail delivery subsystem"))
                        or "delivery status notification" in subject.casefold()
                        or "undeliver" in subject.casefold()
                    )
                    bounced_recipient = _extract_bounced_recipient(msg, body) if is_bounce else ""
                    original_message_id = ""
                    if is_bounce:
                        original_message_id = str(
                            msg.get("Original-Message-ID")
                            or msg.get("X-Original-Message-ID")
                            or msg.get("In-Reply-To")
                            or ""
                        ).strip()
                        if not original_message_id:
                            references = str(msg.get("References") or "").split()
                            original_message_id = references[-1] if references else ""
                        if not original_message_id:
                            for part in msg.walk() if msg.is_multipart() else [msg]:
                                if part.get_content_type() == "message/rfc822":
                                    payload = part.get_payload()
                                    originals = payload if isinstance(payload, list) else []
                                    if originals and originals[0].get("Message-ID"):
                                        original_message_id = str(originals[0].get("Message-ID")).strip()
                                        break
                    received_at = ""
                    try:
                        received = email.utils.parsedate_to_datetime(msg.get("Date", ""))
                        if received:
                            if received.tzinfo is None:
                                received = received.replace(tzinfo=timezone.utc)
                            received_at = received.astimezone(timezone.utc).isoformat()
                    except (TypeError, ValueError, OverflowError):
                        pass

                    replies.append({
                        "from": from_addr,
                        "subject": subject,
                        "body": body,
                        "uid": uid.decode(),
                        "is_bounce": is_bounce,
                        "bounced_recipient": bounced_recipient,
                        "original_message_id": original_message_id,
                        "received_at": received_at,
                    })
            return replies
        except Exception as exc:
            print(f"[IMAP INGESTION ERROR] {type(exc).__name__}")
            return []
