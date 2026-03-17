from http.server import BaseHTTPRequestHandler
import urllib.parse
import json
import os
import requests

FIX_VERSIONS = [
    "2.86", "2.87", "2.88", "2.89", "2.90", "2.91", "2.92", "2.93",
    "2.94", "2.95", "2.96", "2.97", "2.98", "2.99", "2.100", "2.102",
    "2.103", "2.104", "2.105", "2.106", "2.107", "2.108", "2.109", "2.110",
]

COUNTRIES = ["USA", "Canada", "UK", "Ireland", "Australia", "New Zealand"]


def open_modal(trigger_id):
    fix_version_options = [
        {"text": {"type": "plain_text", "text": v}, "value": v}
        for v in FIX_VERSIONS
    ]
    country_options = [
        {"text": {"type": "plain_text", "text": c}, "value": c}
        for c in COUNTRIES
    ]

    modal = {
        "type": "modal",
        "callback_id": "kiosk_ticket",
        "title": {"type": "plain_text", "text": "Kiosk Release Notes"},
        "submit": {"type": "plain_text", "text": "Create Ticket"},
        "close": {"type": "plain_text", "text": "Cancel"},
        "blocks": [
            {
                "type": "input",
                "block_id": "ticket_type",
                "label": {"type": "plain_text", "text": "Ticket Type"},
                "element": {
                    "type": "static_select",
                    "action_id": "ticket_type_select",
                    "placeholder": {"type": "plain_text", "text": "Select a type"},
                    "options": [
                        {"text": {"type": "plain_text", "text": "Small Change"}, "value": "Small Change"},
                        {"text": {"type": "plain_text", "text": "Idea"}, "value": "Idea"},
                    ],
                },
            },
            {
                "type": "input",
                "block_id": "summary",
                "label": {"type": "plain_text", "text": "Summary"},
                "hint": {"type": "plain_text", "text": "Will be prefixed with 'Kiosk Release Notes:' — paste a rough blurb and AI will tighten it"},
                "element": {
                    "type": "plain_text_input",
                    "action_id": "summary_input",
                    "placeholder": {"type": "plain_text", "text": "e.g. New item spotlight feature on menu screen"},
                },
            },
            {
                "type": "input",
                "block_id": "product_change",
                "label": {"type": "plain_text", "text": "What is the product change?"},
                "hint": {"type": "plain_text", "text": "Today customers do X, and in the future customers will do Y"},
                "element": {
                    "type": "plain_text_input",
                    "action_id": "product_change_input",
                    "multiline": True,
                },
            },
            {
                "type": "input",
                "block_id": "impact",
                "label": {"type": "plain_text", "text": "Who will be impacted by this change?"},
                "hint": {"type": "plain_text", "text": "Customer Count: <1%, <5%, <10%, >20% POS customers, Customer Care, Onboarding, CS & Services"},
                "element": {
                    "type": "plain_text_input",
                    "action_id": "impact_input",
                    "multiline": True,
                },
            },
            {
                "type": "input",
                "block_id": "rollout",
                "label": {"type": "plain_text", "text": "When is the change being released, and what is the rollout strategy?"},
                "hint": {"type": "plain_text", "text": "Phased rollout, elevation plan, etc."},
                "element": {
                    "type": "plain_text_input",
                    "action_id": "rollout_input",
                    "multiline": True,
                },
            },
            {
                "type": "input",
                "block_id": "goals",
                "label": {"type": "plain_text", "text": "What are your goals for this change?"},
                "hint": {"type": "plain_text", "text": "Decrease care tickets by x%, Optimize Operator Flow, Increase Revenue, etc."},
                "element": {
                    "type": "plain_text_input",
                    "action_id": "goals_input",
                    "multiline": True,
                },
            },
            {
                "type": "input",
                "block_id": "prd_links",
                "label": {"type": "plain_text", "text": "PRDs or SOTs"},
                "hint": {"type": "plain_text", "text": "Optional — paste any relevant links"},
                "optional": True,
                "element": {
                    "type": "plain_text_input",
                    "action_id": "prd_links_input",
                },
            },
            {
                "type": "input",
                "block_id": "countries",
                "label": {"type": "plain_text", "text": "Applicable Countries"},
                "element": {
                    "type": "checkboxes",
                    "action_id": "countries_select",
                    "initial_options": country_options,
                    "options": country_options,
                },
            },
            {
                "type": "input",
                "block_id": "fix_version",
                "label": {"type": "plain_text", "text": "Fix Version"},
                "element": {
                    "type": "static_select",
                    "action_id": "fix_version_select",
                    "placeholder": {"type": "plain_text", "text": "Select a version"},
                    "options": fix_version_options,
                },
            },
        ],
    }

    token = os.environ.get("SLACK_BOT_TOKEN")
    resp = requests.post(
        "https://slack.com/api/views.open",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"trigger_id": trigger_id, "view": modal},
    )
    return resp.json()


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8")
        params = urllib.parse.parse_qs(body)

        trigger_id = params.get("trigger_id", [""])[0]
        open_modal(trigger_id)

        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, format, *args):
        pass
