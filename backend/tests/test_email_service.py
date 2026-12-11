import smtplib
import socketserver
import threading
from datetime import UTC, datetime
from email.parser import BytesParser
from email.policy import default
from typing import cast
from unittest.mock import Mock, patch

import httpx
import pytest
from pydantic import HttpUrl, SecretStr

from app.config import Settings
from app.services.email_service import EmailDeliveryError, EmailService


class _CapturingSMTPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self) -> None:
        self.messages: list[bytes] = []
        self.envelopes: list[tuple[str, list[str]]] = []
        self.received_at: list[datetime] = []
        super().__init__(("127.0.0.1", 0), _CapturingSMTPHandler)


class _CapturingSMTPHandler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        server = cast(_CapturingSMTPServer, self.server)
        sender = ""
        recipients: list[str] = []
        message_lines: list[bytes] = []
        in_data = False
        self.wfile.write(b"220 synthetic mailbox ready\r\n")
        while raw_line := self.rfile.readline():
            line = raw_line.rstrip(b"\r\n")
            upper = line.upper()
            if in_data:
                if line == b".":
                    server.messages.append(b"\r\n".join(message_lines) + b"\r\n")
                    server.envelopes.append((sender, recipients.copy()))
                    server.received_at.append(datetime.now(UTC))
                    message_lines.clear()
                    in_data = False
                    self.wfile.write(b"250 2.0.0 captured\r\n")
                else:
                    message_lines.append(line[1:] if line.startswith(b"..") else line)
            elif upper.startswith(b"EHLO"):
                self.wfile.write(b"250-localhost\r\n250 SIZE 10485760\r\n")
            elif upper.startswith(b"HELO"):
                self.wfile.write(b"250 localhost\r\n")
            elif upper.startswith(b"MAIL FROM:"):
                sender = line.split(b":", 1)[1].decode().split()[0].strip("<>")
                self.wfile.write(b"250 2.1.0 sender accepted\r\n")
            elif upper.startswith(b"RCPT TO:"):
                recipients.append(line.split(b":", 1)[1].decode().split()[0].strip("<>"))
                self.wfile.write(b"250 2.1.5 recipient accepted\r\n")
            elif upper == b"DATA":
                in_data = True
                self.wfile.write(b"354 end with dot\r\n")
            elif upper == b"RSET":
                sender = ""
                recipients.clear()
                self.wfile.write(b"250 reset\r\n")
            elif upper == b"QUIT":
                self.wfile.write(b"221 bye\r\n")
                return
            else:
                self.wfile.write(b"250 ok\r\n")


class _SMTPMailbox:
    def __init__(self) -> None:
        self.server = _CapturingSMTPServer()
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self) -> "_SMTPMailbox":
        self.thread.start()
        return self

    def __exit__(self, *_args: object) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    @property
    def port(self) -> int:
        return cast(tuple[str, int], self.server.server_address)[1]


@pytest.mark.parametrize("status", [200, 401])
def test_usesend_sends_text_and_checks_provider_response(status: int) -> None:
    endpoint = "https://mail.example.com/api/v1/emails"
    with patch(
        "app.services.email_service.get_settings",
        return_value=Settings(
            usesend_api_url=HttpUrl(endpoint),
            usesend_api_key=SecretStr("test-key"),
            smtp_from_email="mail@example.com",
        ),
    ):
        service = EmailService()
    response = httpx.Response(status, request=httpx.Request("POST", endpoint))
    with patch("app.services.email_service.httpx.post", return_value=response) as post:
        if status == 200:
            assert (
                service.send(recipients=["test@example.com"], subject="Subject", body="Body") == 1
            )
        else:
            with pytest.raises(EmailDeliveryError, match="useSend rejected"):
                service.send(recipients=["test@example.com"], subject="Subject", body="Body")

    post.assert_called_once_with(
        endpoint,
        headers={"Authorization": "Bearer test-key"},
        json={
            "from": "mail@example.com",
            "to": ["test@example.com"],
            "subject": "Subject",
            "text": "Body",
        },
        timeout=10,
    )


def test_usesend_never_sends_key_to_unencrypted_endpoint() -> None:
    settings = Settings(
        usesend_api_url=HttpUrl("http://mail.example.com/api/v1/emails"),
        usesend_api_key=SecretStr("test-key"),
    )
    with patch("app.services.email_service.get_settings", return_value=settings):
        service = EmailService()
    post = Mock()
    with patch("app.services.email_service.httpx.post", post):
        with pytest.raises(EmailDeliveryError, match="useSend is not configured"):
            service.send(recipients=["test@example.com"], subject="Subject", body="Body")
    post.assert_not_called()


def test_smtp_failure_raises_a_transport_error() -> None:
    with (
        patch(
            "app.services.email_service.get_settings",
            return_value=Settings(usesend_api_url=None, usesend_api_key=None),
        ),
        patch(
            "app.services.email_service.smtplib.SMTP",
            side_effect=smtplib.SMTPConnectError(421, b"Service unavailable"),
        ),
        pytest.raises(EmailDeliveryError, match="SMTP connection was rejected"),
    ):
        EmailService().send(recipients=["test@example.com"], subject="Subject", body="Body")


@pytest.mark.parametrize(
    ("failure", "fallback_allowed"),
    [
        ("connect", True),
        ("rejected", True),
        ("timeout", False),
        ("server_error", False),
        ("none", True),
    ],
)
def test_cloudflare_fallback_only_after_confirmed_nonacceptance(
    failure: str, fallback_allowed: bool
) -> None:
    endpoint = "https://mail.example.com/api/v1/emails"
    settings = Settings(
        usesend_api_url=HttpUrl(endpoint) if failure != "none" else None,
        usesend_api_key=SecretStr("primary-token") if failure != "none" else None,
        cloudflare_email_account_id="a" * 32,
        cloudflare_email_api_token=SecretStr("fallback-token"),
        cloudflare_email_from="mailservice@send.example.com",
    )
    recipient = "receiver@example.com"
    url = f"https://api.cloudflare.com/client/v4/accounts/{'a' * 32}/email/sending/send"
    success = httpx.Response(
        200,
        json={"success": True, "result": {"queued": [recipient]}},
        request=httpx.Request("POST", url),
    )
    failures = {
        "connect": httpx.ConnectError("unavailable"),
        "rejected": httpx.Response(403, request=httpx.Request("POST", endpoint)),
        "timeout": httpx.ReadTimeout("response timed out"),
        "server_error": httpx.Response(503, request=httpx.Request("POST", endpoint)),
    }
    responses = [failures[failure], success] if failure in failures else [success]
    with (
        patch("app.services.email_service.get_settings", return_value=settings),
        patch("app.services.email_service.httpx.post", side_effect=responses) as post,
    ):
        if fallback_allowed:
            assert EmailService().send(recipients=[recipient], subject="Subject", body="Body") == 1
        else:
            with pytest.raises(EmailDeliveryError):
                EmailService().send(recipients=[recipient], subject="Subject", body="Body")
    assert post.call_count == (len(responses) if fallback_allowed else 1)
    if not fallback_allowed:
        return
    assert post.call_args.args == (url,)
    assert post.call_args.kwargs["headers"] == {"Authorization": "Bearer fallback-token"}
    assert post.call_args.kwargs["json"] == {
        "from": {"address": "mailservice@send.example.com", "name": "Garrisons Investments"},
        "to": [recipient],
        "subject": "Subject",
        "text": "Body",
    }


def test_smtp_transport_delivers_to_a_controlled_local_mailbox() -> None:
    with _SMTPMailbox() as mailbox:
        settings = Settings(
            app_env="test",
            smtp_host="127.0.0.1",
            smtp_port=mailbox.port,
            smtp_from_email="no-reply@example.test",
            smtp_use_tls=False,
            usesend_api_url=None,
            usesend_api_key=None,
        )
        with patch("app.services.email_service.get_settings", return_value=settings):
            service = EmailService()

        assert (
            service.send(
                recipients=["qs@example.test"],
                subject="Site progress awaiting review",
                body="Review the submitted progress.\n\nOpen site progress: "
                "https://portal.example.test/reports/supervisor-update?updateId=synthetic-update",
            )
            == 1
        )

        assert len(mailbox.server.messages) == 1
        assert mailbox.server.envelopes == [("no-reply@example.test", ["qs@example.test"])]
        received = BytesParser(policy=default).parsebytes(mailbox.server.messages[0])
        assert received["To"] == "qs@example.test"
        assert received["Subject"] == "Site progress awaiting review"
        body = received.get_content()
        assert "Review the submitted progress." in body
        assert "updateId=synthetic-update" in body


def test_smtp_uses_configured_starttls_and_credentials() -> None:
    settings = Settings(
        smtp_host="smtp.example.test",
        smtp_port=587,
        smtp_username="synthetic-user",
        smtp_password="synthetic-password",
        smtp_use_tls=True,
        usesend_api_url=None,
        usesend_api_key=None,
    )
    with (
        patch("app.services.email_service.get_settings", return_value=settings),
        patch("app.services.email_service.smtplib.SMTP") as smtp,
    ):
        service = EmailService()
        client = smtp.return_value.__enter__.return_value
        client.send_message.return_value = {}

        assert (
            service.send(recipients=["receiver@example.test"], subject="Subject", body="Body") == 1
        )

    smtp.assert_called_once_with("smtp.example.test", 587, timeout=10)
    client.starttls.assert_called_once_with()
    client.login.assert_called_once_with("synthetic-user", "synthetic-password")
    client.send_message.assert_called_once()


def test_smtp_timeout_does_not_fallback_after_an_uncertain_send() -> None:
    settings = Settings(
        smtp_host="smtp.example.test",
        smtp_port=587,
        smtp_use_tls=False,
        usesend_api_url=None,
        usesend_api_key=None,
        cloudflare_email_account_id="d" * 32,
        cloudflare_email_api_token=SecretStr("fallback-token"),
    )
    with (
        patch("app.services.email_service.get_settings", return_value=settings),
        patch("app.services.email_service.smtplib.SMTP") as smtp,
        patch("app.services.email_service.httpx.post") as fallback,
    ):
        smtp.return_value.__enter__.return_value.send_message.side_effect = TimeoutError(
            "synthetic response timeout after DATA"
        )
        service = EmailService()
        with pytest.raises(EmailDeliveryError, match="SMTP delivery failed"):
            service.send(
                recipients=["receiver@example.test"], subject="Subject", body="Body"
            )

    fallback.assert_not_called()


def test_single_transport_does_not_fall_back_after_an_uncertain_result() -> None:
    endpoint = "https://mail.example.com/api/v1/emails"
    settings = Settings(
        usesend_api_url=HttpUrl(endpoint),
        usesend_api_key=SecretStr("primary-token"),
        cloudflare_email_account_id="a" * 32,
        cloudflare_email_api_token=SecretStr("fallback-token"),
    )
    with (
        patch("app.services.email_service.get_settings", return_value=settings),
        patch(
            "app.services.email_service.httpx.post",
            side_effect=httpx.ReadTimeout("response timed out"),
        ) as post,
        pytest.raises(EmailDeliveryError),
    ):
        EmailService().send(
            recipients=["receiver@example.com"],
            subject="Subject",
            body="Body",
            allow_fallback=False,
        )
    assert post.call_count == 1
    assert post.call_args.args == (endpoint,)


@pytest.mark.parametrize("fallback_accepts", [True, False])
def test_smtp_partial_refusal_falls_back_only_for_refused_recipient(fallback_accepts: bool) -> None:
    settings = Settings(
        usesend_api_url=None,
        usesend_api_key=None,
        cloudflare_email_account_id="b" * 32,
        cloudflare_email_api_token=SecretStr("fallback-token"),
    )
    refused = "second@example.com"
    response = httpx.Response(
        200,
        json={
            "success": True,
            "result": {
                "delivered": [refused] if fallback_accepts else [],
                "permanent_bounces": [] if fallback_accepts else [refused],
            },
        },
        request=httpx.Request("POST", "https://api.cloudflare.com"),
    )
    with (
        patch("app.services.email_service.get_settings", return_value=settings),
        patch("app.services.email_service.smtplib.SMTP") as smtp,
        patch("app.services.email_service.httpx.post", return_value=response) as post,
    ):
        smtp.return_value.__enter__.return_value.send_message.return_value = {refused: (550, b"No")}
        assert EmailService().send(
            recipients=["first@example.com", refused], subject="Subject", body="Body"
        ) == (2 if fallback_accepts else 1)
    assert post.call_args.kwargs["json"]["to"] == [refused]


def test_cloudflare_rejects_provider_failure_even_with_http_200() -> None:
    settings = Settings(
        usesend_api_url=None,
        usesend_api_key=None,
        cloudflare_email_account_id="c" * 32,
        cloudflare_email_api_token=SecretStr("fallback-token"),
    )
    response = httpx.Response(
        200, json={"success": False}, request=httpx.Request("POST", "https://api.cloudflare.com")
    )
    with (
        patch("app.services.email_service.get_settings", return_value=settings),
        patch(
            "app.services.email_service.smtplib.SMTP",
            side_effect=ConnectionRefusedError(),
        ),
        patch("app.services.email_service.httpx.post", return_value=response),
        pytest.raises(EmailDeliveryError, match="Cloudflare Email Sending accepted no recipients"),
    ):
        EmailService().send(recipients=["test@example.com"], subject="Subject", body="Body")
