"""
WhatsApp Embroidery Bot — Free Stack
Meta Cloud API + Flask + Render.com + Google Sheets
Author: Built for Umakanth / M/s G Jayanth & Associates
"""

import os
import json
import requests
from flask import Flask, request, jsonify
from sheets import log_order_to_sheet
from intents import detect_intent, handle_intent

app = Flask(__name__)

# ── Env vars (set these in Render dashboard) ──────────────────────────────────
WA_TOKEN        = os.environ.get("WA_TOKEN")         # WhatsApp permanent access token
WA_PHONE_ID     = os.environ.get("WA_PHONE_ID")      # Phone number ID from Meta dashboard
VERIFY_TOKEN    = os.environ.get("VERIFY_TOKEN")     # Any secret string you choose
SHEETS_CREDS    = os.environ.get("SHEETS_CREDS")     # Google service account JSON (stringified)
SHEET_ID        = os.environ.get("SHEET_ID")         # Google Sheet ID from URL


# ── Webhook verification (Meta handshake) ─────────────────────────────────────
@app.route("/webhook", methods=["GET"])
def verify_webhook():
    mode      = request.args.get("hub.mode")
    token     = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        print("✅ Webhook verified!")
        return challenge, 200
    return "Forbidden", 403


# ── Incoming messages ─────────────────────────────────────────────────────────
@app.route("/webhook", methods=["POST"])
def handle_webhook():
    data = request.get_json()

    try:
        entry    = data["entry"][0]
        changes  = entry["changes"][0]
        value    = changes["value"]

        # Ignore status updates (delivery receipts etc.)
        if "messages" not in value:
            return jsonify({"status": "ok"}), 200

        message  = value["messages"][0]
        from_num = message["from"]          # Sender's WhatsApp number
        msg_type = message.get("type")

        # Only handle text messages for now
        if msg_type == "text":
            text = message["text"]["body"].strip()
        elif msg_type == "interactive":
            # Button reply
            text = message["interactive"]["button_reply"]["title"]
        else:
            send_message(from_num, "Sorry, I can only read text messages right now.")
            return jsonify({"status": "ok"}), 200

        print(f"📩 From {from_num}: {text}")

        # Detect intent and build reply
        intent  = detect_intent(text)
        reply   = handle_intent(intent, text, from_num)

        # Send reply back
        send_message(from_num, reply["message"], reply.get("buttons"))

        # If order data collected, log to Google Sheets
        if reply.get("order_data"):
            log_order_to_sheet(reply["order_data"])

    except Exception as e:
        print(f"❌ Error: {e}")

    return jsonify({"status": "ok"}), 200


# ── Send WhatsApp message ─────────────────────────────────────────────────────
def send_message(to, text, buttons=None):
    url     = f"https://graph.facebook.com/v19.0/{WA_PHONE_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WA_TOKEN}",
        "Content-Type":  "application/json"
    }

    if buttons:
        # Interactive button message (max 3 buttons)
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "body": {"text": text},
                "action": {
                    "buttons": [
                        {"type": "reply", "reply": {"id": b["id"], "title": b["title"]}}
                        for b in buttons[:3]
                    ]
                }
            }
        }
    else:
        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {"body": text}
        }

    resp = requests.post(url, headers=headers, json=payload)
    print(f"📤 Sent to {to}: {resp.status_code}")
    return resp


# ── Health check (for UptimeRobot ping) ──────────────────────────────────────
@app.route("/", methods=["GET"])
def health():
    return "Bot is running ✅", 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
