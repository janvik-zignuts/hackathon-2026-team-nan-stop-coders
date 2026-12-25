from datetime import timedelta
from string import Template

BREVO_SEND_URL = "https://api.brevo.com/v3/smtp/email"
# Shorter than the frontend's 15 seconds, so an invite still answers when Brevo is slow
TIMEOUT_SECONDS = 8.0
# Brevo says in how many seconds it accepts emails again
RESET_HEADER = "x-sib-ratelimit-reset"
MIN_WAIT = timedelta(seconds=5)
MAX_WAIT = timedelta(hours=1)
# Of Brevo: the emails of the plan are used up, for example those of today
NO_EMAILS_LEFT_CODE = "not_enough_credits"
NO_EMAILS_LEFT_WAIT = timedelta(hours=1)
# Of Brevo: an email with this key was accepted before
DUPLICATE_CODES = frozenset({"duplicate_parameter", "duplicate_request"})

FALLBACK_SENDER_NAME = "Verviq AI"

BILLING_PATH = "/billing"

TEAM_CLOSING = ("Kind regards,", "The Verviq AI team")
CREDIT_NOTE = "One credit is one candidate's interview."

# The line above an address in a message to a candidate, and the label of its button.
# The empty one is for a personal link with another line above it
CANDIDATE_BUTTONS = {
    "Open your personal page here:": "Open your page",
    "Join the meeting here:": "Join the meeting",
    "Open your interview here:": "Open your interview",
    "": "Open your page",
}

PREVIEW_LENGTH = 110

# Characters and not pictures, because email apps block pictures. The first match is used
ICONS: tuple[tuple[str, frozenset[str]], ...] = (
    ("&#128274;", frozenset({"link", "share", "private", "password"})),
    ("&#128187;", frozenset({"computer", "laptop", "internet"})),
    ("&#127908;", frozenset({"voice", "microphone", "speak"})),
    ("&#128337;", frozenset({"time", "days", "minutes", "moment", "early"})),
    ("&#128172;", frozenset({"questions", "discuss", "talk"})),
)
DEFAULT_ICON = "&#10003;"

# The shared look. The colours are those of frontend/design.md. Tables and inline styles,
# because Outlook and Gmail ignore most other CSS. The classes only add what an app may
# leave out: phone sizes and dark colours
_FONT = "font-family:Nunito,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;"
_TABLE = 'role="presentation" cellpadding="0" cellspacing="0" border="0"'


def _logo_bar(top: int, colour: str, class_name: str) -> str:
    return (
        f'<td valign="top" style="padding:{top}px 2px 0 0;"><table {_TABLE}><tr>'
        f'<td class="{class_name}" width="4" height="15" bgcolor="{colour}" '
        f'style="width:4px;height:15px;background-color:{colour};border-radius:2px;'
        'font-size:0;line-height:0;">&nbsp;</td></tr></table></td>'
    )


# The five bars of the logo in frontend/src/components/logo.tsx
_LOGO = (
    f'<table {_TABLE}><tr><td valign="top" height="27" style="height:27px;">'
    f'<table {_TABLE} aria-hidden="true"><tr>'
    + _logo_bar(1, "#0B6B63", "bar")
    + _logo_bar(6, "#0B6B63", "bar")
    + _logo_bar(11, "#F5B91F", "bar-middle")
    + _logo_bar(6, "#0B6B63", "bar")
    + _logo_bar(1, "#0B6B63", "bar")
    + '</tr></table></td><td class="text" valign="middle" style="padding-left:7px;'
    + _FONT
    + "font-size:21px;line-height:27px;font-weight:800;letter-spacing:-0.5px;"
    'color:#10302D;">Verviq AI</td></tr></table>'
)

# $preview is hidden: an inbox shows it next to the subject. The empty characters after it
# keep the rest of the email out of that line
DOCUMENT_HTML = Template(
    """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="supported-color-schemes" content="light dark">
<meta name="format-detection" content="telephone=no, date=no, address=no, email=no">
<title>$heading</title>
<style>
:root { color-scheme: light dark; supported-color-schemes: light dark; }
@media (max-width: 480px) {
  .around { padding: 16px 10px !important; }
  .card { padding: 26px 20px !important; }
  .heading { font-size: 23px !important; line-height: 29px !important; }
}
@media (prefers-color-scheme: dark) {
  .page { background-color: #0C1F1D !important; }
  .card { background-color: #15302D !important; }
  .mint { background-color: #1F4540 !important; }
  .text { color: #EAF5F3 !important; }
  .muted { color: #B4CDC9 !important; }
  .link { color: #8FD9CD !important; }
  .bar { background-color: #FFFFFF !important; }
  .bar-middle { background-color: #FFD45E !important; }
}
</style>
</head>
<body class="page" bgcolor="#E8F5F2" \
style="margin:0;padding:0;background-color:#E8F5F2;-webkit-text-size-adjust:100%;">
<div style="display:none;max-height:0;overflow:hidden;mso-hide:all;font-size:1px;\
line-height:1px;opacity:0;">$preview"""
    + "&#847;&zwnj;&nbsp;" * 60
    + f"""</div>
<table {_TABLE} width="100%" class="page" bgcolor="#E8F5F2" \
style="width:100%;background-color:#E8F5F2;">
<tr><td class="around" align="center" style="padding:36px 16px;">
<!--[if mso]><table {_TABLE} width="560"><tr><td><![endif]-->
<table {_TABLE} width="100%" style="width:100%;max-width:560px;">
<tr><td class="card" align="left" bgcolor="#FFFFFF" \
style="padding:36px 36px;background-color:#FFFFFF;border-radius:28px;">
{_LOGO}
<h1 class="heading text" style="margin:24px 0 10px;{_FONT}font-size:26px;\
line-height:32px;font-weight:800;letter-spacing:-0.4px;color:#10302D;\
word-break:break-word;">$heading</h1>
$blocks$closing</td></tr>
</table>
<!--[if mso]></td></tr></table><![endif]-->
</td></tr>
</table>
</body>
</html>
"""
)

PARAGRAPH_HTML = f"""\
<p class="text" style="margin:0 0 16px;{_FONT}font-size:16px;line-height:24px;\
color:#10302D;word-break:break-word;">{{text}}</p>
"""
SMALL_PARAGRAPH_HTML = f"""\
<p class="muted" style="margin:0 0 16px;{_FONT}font-size:14px;line-height:21px;\
color:#456360;word-break:break-word;">{{text}}</p>
"""
LINK_HTML = (
    '<a class="link" href="{link}" style="color:#0B6B63;font-weight:700;'
    'word-break:break-word;">{link}</a>'
)

DETAILS_HTML = f"""\
<table {_TABLE} width="100%" style="width:100%;margin:4px 0 20px;">
<tr><td class="mint" bgcolor="#D9F1EC" \
style="padding:12px 20px;background-color:#D9F1EC;border-radius:16px;">
<table {_TABLE} width="100%" style="width:100%;">
{{rows}}</table>
</td></tr>
</table>
"""
DETAIL_ROW_HTML = f"""\
<tr>
<td class="text" align="left" valign="top" style="padding:6px 14px 6px 0;{_FONT}\
font-size:15px;line-height:22px;color:#10302D;white-space:nowrap;">{{label}}</td>
<td class="text" align="right" valign="top" style="padding:6px 0;{_FONT}\
font-size:15px;line-height:22px;font-weight:700;color:#10302D;\
word-break:break-word;">{{value}}</td>
</tr>
"""

# The same colours in dark mode: dark text on yellow stays easy to read
HIGHLIGHT_HTML = f"""\
<table {_TABLE} width="100%" style="width:100%;margin:4px 0 20px;">
<tr><td bgcolor="#FFE9A8" \
style="padding:16px 20px;background-color:#FFE9A8;border-radius:16px;{_FONT}\
font-size:14px;line-height:21px;color:#3D2C00;">
<strong>{{title}}</strong><br>
<span style="font-size:30px;line-height:40px;font-weight:800;letter-spacing:0.5px;">\
{{value}}</span><br>
{{note}}</td></tr>
</table>
"""

TIPS_HTML = f"""\
<table {_TABLE} style="margin:0 0 14px;">
{{rows}}</table>
"""
TIP_HTML = f"""\
<tr>
<td class="link" width="28" valign="top" aria-hidden="true" style="width:28px;\
padding:4px 0;{_FONT}font-size:15px;line-height:22px;font-weight:700;\
color:#0B6B63;">{{icon}}</td>
<td class="text" valign="top" style="padding:4px 0;{_FONT}font-size:15px;\
line-height:22px;color:#10302D;word-break:break-word;">{{text}}</td>
</tr>
"""

# The address is also shown as text, for apps that block links
BUTTON_HTML = f"""\
<table {_TABLE} style="margin:4px 0 14px;">
<tr><td align="center" bgcolor="#0B6B63" \
style="background-color:#0B6B63;border-radius:26px;">
<a href="{{link}}" style="display:inline-block;padding:14px 28px;\
border:1px solid #0B6B63;border-radius:26px;{_FONT}font-size:16px;line-height:20px;\
font-weight:800;color:#FFFFFF;text-decoration:none;">{{label}}</a>
</td></tr>
</table>
<p class="muted" style="margin:0 0 18px;{_FONT}font-size:14px;line-height:20px;\
color:#456360;">If the button does not work, copy this address into your browser:<br>
<a class="link" href="{{link}}" style="color:#0B6B63;word-break:break-all;">{{link}}</a></p>
"""

CLOSING_HTML = f"""\
<p class="text" style="margin:22px 0 0;{_FONT}font-size:15px;line-height:22px;\
color:#10302D;word-break:break-word;">{{text}}</p>
"""
