import re
import uuid
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from backend.kb import search_policies
from backend.models import (
    ChatRequest,
    ChatResponse,
    CheckEligibilityRequest,
    ExecuteRefundRequest,
    LookupOrderRequest,
)
from backend.tools import (
    check_eligibility,
    execute_refund,
    list_orders,
    list_refunds,
    lookup_order,
)

app = FastAPI(title="OpsLedger")

STATIC_INDEX = Path("backend/static/index.html")

# Simple in-memory session state for multi-turn chat
SESSIONS: dict[str, dict] = {}


def _get_session(session_id: str) -> dict:
    if session_id not in SESSIONS:
        SESSIONS[session_id] = {"order_id": None, "intent": None, "history": []}
    return SESSIONS[session_id]


@app.get("/")
def serve_ui():
    return FileResponse(STATIC_INDEX)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/orders")
def get_orders():
    return list_orders()


@app.get("/refunds")
def get_refunds():
    return list_refunds()


@app.post("/lookup_order")
def lookup_order_endpoint(request: LookupOrderRequest):
    try:
        return lookup_order(request.order_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/check_eligibility")
def check_eligibility_endpoint(request: CheckEligibilityRequest):
    try:
        return check_eligibility(request.order_id, request.customer_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/execute_refund")
def execute_refund_endpoint(request: ExecuteRefundRequest):
    return execute_refund(
        order_id=request.order_id,
        refund_amount=request.refund_amount,
        idempotency_key=request.idempotency_key,
        reason=request.reason,
    )


@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(request: ChatRequest):
    session = _get_session(request.session_id)
    text = request.message.strip()
    lower = text.lower()
    session["history"].append({"role": "user", "text": text})

    # Detect order ID anywhere in the message (allows supplying or switching mid-chat)
    order_match = re.search(r"\bORD-\d{4}\b", text, re.IGNORECASE)
    if order_match:
        session["order_id"] = order_match.group(0).upper()

    if any(w in lower for w in ("refund", "return", "money back")):
        session["intent"] = "refund"
    elif any(w in lower for w in ("status", "lookup", "track", "where", "details")):
        session["intent"] = "lookup"

    # Multi-turn: if user wants a refund or lookup without giving an order ID yet
    if session["intent"] == "refund" and not session["order_id"]:
        reply = "I can help check refund eligibility. Which order ID (e.g. ORD-1001) should I look up?"
        session["history"].append({"role": "assistant", "text": reply})
        return ChatResponse(reply=reply)

    if session["intent"] == "lookup" and not session["order_id"]:
        reply = "Sure — please share the order ID (e.g. ORD-1001) you want to check."
        session["history"].append({"role": "assistant", "text": reply})
        return ChatResponse(reply=reply)

    # Order-based flow (runs rules strictly in Python)
    if session["order_id"] and (session["intent"] in ("refund", "lookup") or order_match):
        try:
            order = lookup_order(session["order_id"])
        except ValueError:
            reply = f"I couldn't find order {session['order_id']}. Please double-check the order ID."
            session["order_id"] = None
            session["history"].append({"role": "assistant", "text": reply})
            return ChatResponse(reply=reply)

        if session["intent"] == "lookup":
            reply = (
                f"Order {order.order_id} is **{order.status}** "
                f"(${order.amount:.2f}, customer {order.customer_id}, {order.tier}"
                f"{', ' + order.regional_exceptions if order.regional_exceptions else ''}, "
                f"shipment {order.shipment_id})."
            )
            session["history"].append({"role": "assistant", "text": reply})
            return ChatResponse(reply=reply)

        elig = check_eligibility(order.order_id, order.customer_id)
        cite_str = " ".join(elig.citations)
        if elig.eligible:
            pending = {
                "order_id": order.order_id,
                "refund_amount": elig.refund_amount,
                "idempotency_key": f"refund-{order.order_id}-{uuid.uuid4().hex[:8]}",
                "reason": f"{elig.reason} {cite_str}".strip(),
            }
            reply = (
                f"Order {order.order_id} is **eligible** for a refund of "
                f"${elig.refund_amount:.2f}. {elig.reason} {cite_str}\n\n"
                "Please confirm in the approval pop-up before I execute the refund."
            )
            session["history"].append({"role": "assistant", "text": reply})
            return ChatResponse(reply=reply, citations=elig.citations, pending_action=pending)

        reply = (
            f"Order {order.order_id} is **not eligible** for a refund. "
            f"{elig.reason} {cite_str}".strip()
        )
        session["history"].append({"role": "assistant", "text": reply})
        return ChatResponse(reply=reply, citations=elig.citations)

    # Otherwise answer from policy documents via keyword search
    hits = search_policies(text, top_k=2)
    if not hits:
        reply = (
            "I don't know — I couldn't find an answer to that in the policy documents. "
            "I'm escalating this ticket to a human ops specialist."
        )
        session["history"].append({"role": "assistant", "text": reply})
        return ChatResponse(reply=reply)

    lines = []
    citations = []
    for h in hits:
        cite = f"[{h['doc_name']}, {h['section']}]"
        citations.append(cite)
        lines.append(f"- {h['content']} {cite}")

    reply = "Here is what the policy documents say:\n" + "\n".join(lines)
    session["history"].append({"role": "assistant", "text": reply})
    return ChatResponse(reply=reply, citations=citations)
