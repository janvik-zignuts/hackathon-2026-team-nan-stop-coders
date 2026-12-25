BREVO_SEND_URL = "https://api.brevo.com/v3/smtp/email"
# Shorter than the frontend's 15 seconds, so an invite still answers when Brevo is slow
TIMEOUT_SECONDS = 8.0

FALLBACK_SENDER_NAME = "Verviq"

BILLING_PATH = "/billing"

# Only an HTML body: Brevo accepts one kind of body for each email.
# The address is also shown as text, for apps that block links
EMAIL_BODY = """\
<p>{intro}</p>
<p><a href="{link}">{button}</a></p>
<p>If the link does not open, copy this address into your browser:<br>{link}</p>
<p>{note}</p>
"""

# For messages to candidates, which are plain text
CANDIDATE_BODY = "<p>{body}</p>\n"
CANDIDATE_BUTTON = '<p><a href="{link}">Open your page</a></p>\n'
