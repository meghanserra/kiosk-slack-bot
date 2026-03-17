from http.server import BaseHTTPRequestHandler
import urllib.parse
import json
import os
import requests
from requests.auth import HTTPBasicAuth

JIRA_DOMAIN      = "toasttab.atlassian.net"
PROJECT_KEY      = "CPPL"
EMAIL            = "meghan.serra@toasttab.com"
PRODUCT_LINE_ID  = "17431"   # POS
PRODUCT_GROUP_ID = "17435"   # POS Payments
ROADMAP_STAGE_ID = "16806"   # Now
PRODUCT_TEAM_ID  = "17417"   # Kiosk
ASSIGNEE_ID      = "62d7fd665eeecd393509f011"  # meghan.serra@toasttab.com

ISSUE_TYPES = {
    "Small Change": "17000",
    "Idea":         "15446",
}

COUNTRIES = {
    "USA":         "19496",
    "Canada":      "19497",
    "UK":          "19498",
    "Ireland":     "19499",
    "Australia":   "21935",
    "New Zealand": "21936",
}

FIX_VERSIONS = {
    "2.86": "20659", "2.87": "20660", "2.88": "20661", "2.89": "20662",
    "2.90": "20663", "2.91": "20664", "2.92": "20665", "2.93": "20666",
    "2.94": "20667", "2.95": "20668", "2.96": "20669", "2.97": "20670",
    "2.98": "20671", "2.99": "20672", "2.100": "24071", "2.102": "25774",
    "2.103": "25775", "2.104": "25776", "2.105": "25777", "2.106": "25778",
    "2.107": "25779", "2.108": "25780", "2.109": "25781", "2.110": "25782",
}


def build_adf(sections):
    content = []
    for heading, body in sections:
        content.append({
            "type": "heading",
            "attrs": {"level": 3},
            "content": [{"type": "text", "text": heading}],
        })
        if body:
            content.append({
                "type": "paragraph",
                "content": [{"type": "text", "text": body}],
            })
        content.append({"type": "paragraph", "content": [{"type": "text", "text": " "}]})
    return {"version": 1, "type": "doc", "content": content}


def refine_summary(raw_text, anthropic_key):
    import anthropic
    client = anthropic.Anthropic(api_key=anthropic_key)
    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=256,
        messages=[{
            "role": "user",
            "content": (
                "Rewrite the following into a single, clear, concise, customer-facing "
                "summary line for a product release note ticket. Keep it under 15 words. "
                "Do not add punctuation at the end. Return only the rewritten text, nothing else.\n\n"
                f"{raw_text}"
            ),
        }],
    )
    return response.content[0].text.strip()


def create_jira_ticket(values):
    jira_token    = os.environ.get("JIRA_TOKEN")
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")

    auth    = HTTPBasicAuth(EMAIL, jira_token)
    headers = {"Accept": "application/json", "Content-Type": "application/json"}

    issue_type_name = values["ticket_type"]["ticket_type_select"]["selected_option"]["value"]
    issue_type_id   = ISSUE_TYPES[issue_type_name]

    summary_raw = values["summary"]["summary_input"]["value"]
    if anthropic_key:
        try:
            summary_raw = refine_summary(summary_raw, anthropic_key)
        except Exception:
            pass
    summary = f"Kiosk Release Notes: {summary_raw}"

    product_change = values["product_change"]["product_change_input"]["value"]
    impact         = values["impact"]["impact_input"]["value"]
    rollout        = values["rollout"]["rollout_input"]["value"]
    goals          = values["goals"]["goals_input"]["value"]
    prd_links      = (values.get("prd_links", {}).get("prd_links_input") or {}).get("value") or ""

    selected_countries = [
        opt["value"]
        for opt in values["countries"]["countries_select"]["selected_options"]
    ]
    country_ids = [{"id": COUNTRIES[c]} for c in selected_countries if c in COUNTRIES]

    fix_ver    = values["fix_version"]["fix_version_select"]["selected_option"]["value"]
    fix_ver_id = FIX_VERSIONS.get(fix_ver)

    sections = [
        ("What is the product change?", product_change),
        ("Who will be impacted by this change?", impact),
        ("When is the change being released to customers, and what is the rollout strategy?", rollout),
        ("What are your goals for this change?", goals),
    ]
    if prd_links:
        sections.append(("Please link any PRDs or SOTs:", prd_links))

    fields = {
        "project":           {"key": PROJECT_KEY},
        "issuetype":         {"id": issue_type_id},
        "summary":           summary,
        "description":       build_adf(sections),
        "customfield_15042": {"id": PRODUCT_LINE_ID},
        "customfield_15043": {"id": PRODUCT_GROUP_ID},
        "customfield_15011": {"id": ROADMAP_STAGE_ID},
        "customfield_14999": {"id": PRODUCT_TEAM_ID},
        "customfield_16873": country_ids,
        "assignee":          {"id": ASSIGNEE_ID},
    }
    if fix_ver_id:
        fields["customfield_17962"] = {"id": fix_ver_id}

    resp = requests.post(
        f"https://{JIRA_DOMAIN}/rest/api/3/issue",
        auth=auth,
        headers=headers,
        json={"fields": fields},
    )

    if resp.status_code == 201:
        return resp.json().get("key"), None
    else:
        return None, resp.text


def send_dm(user_id, text, token):
    requests.post(
        "https://slack.com/api/chat.postMessage",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"channel": user_id, "text": text},
    )


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8")
        params = urllib.parse.parse_qs(body)

        payload = json.loads(urllib.parse.unquote(params.get("payload", ["{}"])[0]))

        # Only handle modal submissions for our modal
        if payload.get("type") != "view_submission" or \
           payload.get("view", {}).get("callback_id") != "kiosk_ticket":
            self.send_response(200)
            self.end_headers()
            return

        values  = payload["view"]["state"]["values"]
        user_id = payload["user"]["id"]
        token   = os.environ.get("SLACK_BOT_TOKEN")

        ticket_key, error = create_jira_ticket(values)

        if ticket_key:
            msg = f"✅ Ticket created: <https://toasttab.atlassian.net/browse/{ticket_key}|{ticket_key}>"
        else:
            msg = f"❌ Failed to create ticket: {error}"

        send_dm(user_id, msg, token)

        # Close the modal
        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, format, *args):
        pass
