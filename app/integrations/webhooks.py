import hashlib
import hmac
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request

from app.errors import AuthError, ValidationError
from app.extensions import db
from app.orders.models import Customer, KitOrder
from app.samples.models import Sample

webhooks_bp = Blueprint("webhooks", __name__)


def _verify_signature(raw_body, signature_header, secret):
    if not signature_header:
        return False
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


@webhooks_bp.route("/kit-orders", methods=["POST"])
def kit_order_webhook():
    raw_body = request.get_data()
    signature = request.headers.get("X-Signature")
    secret = current_app.config["WEBHOOK_SECRET"]

    if not _verify_signature(raw_body, signature, secret):
        raise AuthError("Invalid or missing webhook signature.")

    payload = request.get_json(silent=True)
    if not payload:
        raise ValidationError("Malformed JSON payload.")

    required_fields = ["external_order_id", "ordered_at", "customer", "samples"]
    missing = [f for f in required_fields if f not in payload]
    if missing:
        raise ValidationError(f"Missing required fields: {', '.join(missing)}")

    try:
        ordered_at = datetime.fromisoformat(payload["ordered_at"])
    except (TypeError, ValueError):
        raise ValidationError(
            "Invalid 'ordered_at' value.",
            details=[{"field": "ordered_at", "issue": "Must be an ISO 8601 datetime string."}],
        )

    external_order_id = payload["external_order_id"]

    existing = db.session.query(KitOrder).filter_by(external_order_id=external_order_id).first()
    if existing:
        return jsonify({"status": "ignored", "reason": "duplicate delivery"}), 200

    customer_data = payload["customer"]
    customer = db.session.query(Customer).filter_by(email=customer_data["email"]).first()
    if not customer:
        customer = Customer(
            name=customer_data["name"],
            email=customer_data["email"],
            external_ref=customer_data.get("external_ref"),
        )
        db.session.add(customer)
        db.session.flush()

    kit_order = KitOrder(
        external_order_id=external_order_id,
        customer_id=customer.id,
        ordered_at=ordered_at,
        raw_payload=payload,
    )
    db.session.add(kit_order)
    db.session.flush()

    created_samples = []
    for sample_data in payload["samples"]:
        sample = Sample(
            accession_id=sample_data["accession_id"],
            kit_order_id=kit_order.id,
            sample_type=sample_data["sample_type"],
        )
        db.session.add(sample)
        created_samples.append(sample)

    db.session.commit()

    return jsonify({
        "status": "created",
        "kit_order_id": kit_order.id,
        "sample_count": len(created_samples),
    }), 201
