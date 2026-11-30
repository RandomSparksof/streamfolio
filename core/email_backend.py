import requests
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class ResendEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages:
            recipients = message.recipients()
            if not recipients:
                continue
            try:
                response = requests.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
                    json={
                        "from": message.from_email,
                        "to": recipients,
                        "subject": message.subject,
                        "text": message.body,
                    },
                    timeout=10,
                    allow_redirects=False,
                )
                if not 200 <= response.status_code < 300:
                    raise OSError("The email provider did not accept the message.")
            except (OSError, requests.RequestException):
                if not self.fail_silently:
                    raise
            else:
                sent += 1
        return sent
