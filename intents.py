"""
intents.py — Intent detection + conversation flow
Handles: Greeting, Products Catalogue, Custom Order, Track Order, Pricing, Connect to Owner
"""

import re

# In-memory session store: {phone_number: {"step": "...", "order": {...}}}
# Note: resets on server restart. Good enough for MVP.
sessions = {}

# ── Intent keywords ───────────────────────────────────────────────────────────
INTENT_MAP = {
    "greeting":    ["hi", "hello", "hey", "start", "hii", "namaste", "good morning", "good evening"],
    "catalogue":   ["catalogue", "catalog", "products", "designs", "show", "collection", "items", "what do you", "what can"],
    "order":       ["order", "custom", "place", "buy", "want", "need", "customise", "customize", "stitch"],
    "track":       ["track", "status", "where is", "my order", "update", "delivery"],
    "pricing":     ["price", "cost", "rate", "how much", "charges", "fee", "quote"],
    "owner":       ["owner", "human", "person", "contact", "talk to", "call", "manager", "help me"],
}

def detect_intent(text: str) -> str:
    text_lower = text.lower()
    for intent, keywords in INTENT_MAP.items():
        for kw in keywords:
            if kw in text_lower:
                return intent
    return "unknown"


# ── Order flow steps ──────────────────────────────────────────────────────────
ORDER_STEPS = [
    ("customer_name",  "What is your *full name*?"),
    ("item",           "What item do you want embroidered?\n_(e.g. Saree, Blouse, Dupatta, Bed sheet, Cushion cover)_"),
    ("fabric",         "What is the fabric type?\n_(e.g. Silk, Cotton, Georgette, Velvet)_"),
    ("colour",         "What colour thread/design are you looking for?"),
    ("size",           "What size? (Small / Medium / Large or give measurements)"),
    ("budget",         "What is your approximate budget? _(in ₹)_"),
    ("deadline",       "When do you need it by? _(date or number of days)_"),
]

def handle_intent(intent: str, text: str, phone: str) -> dict:
    session = sessions.get(phone, {})

    # ── If user is mid-order, continue order flow regardless of intent ─────
    if session.get("step") == "ordering":
        return continue_order(text, phone, session)

    # ── Route by intent ────────────────────────────────────────────────────
    if intent == "greeting":
        return greeting_response(phone)

    elif intent == "catalogue":
        return catalogue_response()

    elif intent == "order":
        return start_order(phone)

    elif intent == "track":
        return track_order_response(text)

    elif intent == "pricing":
        return pricing_response()

    elif intent == "owner":
        return owner_response()

    else:
        return unknown_response(phone)


# ── Intent handlers ───────────────────────────────────────────────────────────

def greeting_response(phone):
    sessions[phone] = {}  # Reset session on new greeting
    msg = (
        "👋 *Welcome to our Embroidery Studio!*\n\n"
        "I'm your assistant. Here's what I can help you with:\n\n"
        "1️⃣ *Catalogue* — View our designs\n"
        "2️⃣ *Custom Order* — Place a new order\n"
        "3️⃣ *Track Order* — Check order status\n"
        "4️⃣ *Pricing* — Get a price estimate\n"
        "5️⃣ *Contact Owner* — Talk to a person\n\n"
        "Just type what you need! 😊"
    )
    return {
        "message": msg,
        "buttons": [
            {"id": "catalogue", "title": "📖 Catalogue"},
            {"id": "order",     "title": "🧵 Place Order"},
            {"id": "pricing",   "title": "💰 Pricing"},
        ]
    }


def catalogue_response():
    msg = (
        "📖 *Our Embroidery Services*\n\n"
        "✨ *Garments*\n"
        "• Sarees — Zari, Mirror, Thread work\n"
        "• Blouses — Custom neck & sleeve designs\n"
        "• Dupattas — Border & all-over work\n"
        "• Kurtas & Suits\n\n"
        "🏠 *Home Furnishings*\n"
        "• Cushion covers\n"
        "• Bed sheets & pillow covers\n"
        "• Table runners\n\n"
        "🎁 *Accessories*\n"
        "• Pouches & bags\n"
        "• Caps & handkerchiefs\n"
        "• Corporate gifting items\n\n"
        "💬 Want to place a custom order? Just type *order* or *custom*."
    )
    return {"message": msg}


def start_order(phone):
    sessions[phone] = {
        "step":      "ordering",
        "step_idx":  0,
        "order":     {"customer_phone": phone, "status": "New"}
    }
    first_field, first_question = ORDER_STEPS[0]
    msg = (
        "🧵 *Let's set up your custom order!*\n\n"
        "I'll ask you a few quick questions.\n\n"
        f"{first_question}"
    )
    return {"message": msg}


def continue_order(text: str, phone: str, session: dict):
    step_idx = session["step_idx"]
    order    = session["order"]

    # Save answer for current step
    field, _ = ORDER_STEPS[step_idx]
    order[field] = text.strip()
    step_idx += 1

    # If all steps done → complete order
    if step_idx >= len(ORDER_STEPS):
        sessions[phone] = {}  # Clear session
        order["status"] = "Received"

        summary = (
            "✅ *Order Received! Here's your summary:*\n\n"
            f"👤 Name: {order.get('customer_name', '-')}\n"
            f"📱 Phone: {order.get('customer_phone', '-')}\n"
            f"🧵 Item: {order.get('item', '-')}\n"
            f"🪡 Fabric: {order.get('fabric', '-')}\n"
            f"🎨 Colour: {order.get('colour', '-')}\n"
            f"📐 Size: {order.get('size', '-')}\n"
            f"💰 Budget: ₹{order.get('budget', '-')}\n"
            f"📅 Deadline: {order.get('deadline', '-')}\n\n"
            "Our team will confirm your order and contact you within *2 hours*. "
            "Type *track* anytime to check status. Thank you! 🙏"
        )
        return {
            "message":    summary,
            "order_data": order   # This triggers Google Sheets logging
        }

    # Ask next question
    sessions[phone]["step_idx"] = step_idx
    sessions[phone]["order"]    = order
    _, next_question = ORDER_STEPS[step_idx]
    return {"message": next_question}


def track_order_response(text: str):
    # Extract order ID if present
    match = re.search(r'\b(ORD\d+|\d{4,})\b', text, re.IGNORECASE)
    if match:
        order_id = match.group(0).upper()
        msg = (
            f"🔍 *Tracking Order #{order_id}*\n\n"
            "Please allow a moment — our team will update you shortly.\n\n"
            "For fastest response, contact us directly:\n"
            "📞 Type *contact* to reach the owner."
        )
    else:
        msg = (
            "📦 *Track Your Order*\n\n"
            "Please share your *Order ID* (e.g. ORD1234) or your *registered phone number*.\n\n"
            "You can find your Order ID in the confirmation message you received."
        )
    return {"message": msg}


def pricing_response():
    msg = (
        "💰 *Pricing Guide*\n\n"
        "Prices depend on design complexity, fabric & size.\n\n"
        "📊 *Approximate Ranges:*\n"
        "• Blouse work — ₹500 to ₹3,000\n"
        "• Saree border — ₹1,000 to ₹8,000\n"
        "• Full saree — ₹3,000 to ₹20,000\n"
        "• Cushion cover — ₹300 to ₹1,500\n"
        "• Dupatta — ₹800 to ₹5,000\n"
        "• Corporate items — Custom quote\n\n"
        "📝 For an *exact quote*, place a custom order and our team will confirm pricing.\n\n"
        "Type *order* to start! 🧵"
    )
    return {"message": msg}


def owner_response():
    msg = (
        "👤 *Connect to Our Team*\n\n"
        "You'll be connected to our team shortly.\n\n"
        "📞 *Direct contact:*\n"
        "WhatsApp / Call: +91 XXXXXXXXXX\n"
        "🕐 Available: 9 AM – 7 PM, Mon–Sat\n\n"
        "Or leave your query here and we'll reply within 2 hours! 🙏"
    )
    return {"message": msg}


def unknown_response(phone):
    msg = (
        "🤔 Sorry, I didn't quite understand that.\n\n"
        "Here's what I can help with:\n"
        "• Type *catalogue* — View designs\n"
        "• Type *order* — Place a custom order\n"
        "• Type *track* — Check order status\n"
        "• Type *price* — Get pricing info\n"
        "• Type *contact* — Talk to owner\n"
        "• Type *hi* — Start over"
    )
    return {"message": msg}
