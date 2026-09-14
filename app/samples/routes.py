from flask import Blueprint, jsonify, request

from app.auth.decorators import require_api_key
from app.errors import ValidationError
from app.samples import service
from app.samples.schemas import (
    SampleCreateSchema,
    SampleTransitionSchema,
    SampleUpdateSchema,
)

samples_bp = Blueprint("samples", __name__)

create_schema = SampleCreateSchema()
update_schema = SampleUpdateSchema()
transition_schema = SampleTransitionSchema()


def _serialize_sample(sample):
    return {
        "id": sample.id,
        "accession_id": sample.accession_id,
        "kit_order_id": sample.kit_order_id,
        "sample_type": sample.sample_type,
        "status": sample.status.name,
        "received_at": sample.received_at.isoformat() if sample.received_at else None,
        "storage_location_id": sample.storage_location_id,
    }


@samples_bp.route("", methods=["GET"])
@require_api_key
def list_samples():
    status = request.args.get("status")
    page = request.args.get("page", default=1, type=int)
    per_page = request.args.get("per_page", default=20, type=int)

    paginated = service.list_samples(status=status, page=page, per_page=per_page)
    return jsonify({
        "results": [_serialize_sample(s) for s in paginated.items],
        "page": paginated.page,
        "per_page": paginated.per_page,
        "total": paginated.total,
    })


@samples_bp.route("", methods=["POST"])
@require_api_key
def create_sample():
    errors = create_schema.validate(request.json or {})
    if errors:
        raise ValidationError(
            "Invalid sample data.",
            details=[{"field": k, "issue": v[0]} for k, v in errors.items()],
        )
    sample = service.create_sample(request.json)
    return jsonify(_serialize_sample(sample)), 201


@samples_bp.route("/<string:accession_id>", methods=["GET"])
@require_api_key
def get_sample(accession_id):
    sample = service.get_sample_by_accession(accession_id)
    return jsonify(_serialize_sample(sample))


@samples_bp.route("/<string:accession_id>", methods=["PATCH"])
@require_api_key
def update_sample(accession_id):
    errors = update_schema.validate(request.json or {})
    if errors:
        raise ValidationError(
            "Invalid update data.",
            details=[{"field": k, "issue": v[0]} for k, v in errors.items()],
        )
    sample = service.update_sample(accession_id, request.json)
    return jsonify(_serialize_sample(sample))


@samples_bp.route("/<string:accession_id>/transitions", methods=["POST"])
@require_api_key
def transition_sample(accession_id):
    errors = transition_schema.validate(request.json or {})
    if errors:
        raise ValidationError(
            "Invalid transition data.",
            details=[{"field": k, "issue": v[0]} for k, v in errors.items()],
        )
    payload = request.json
    sample = service.transition_sample(
        accession_id,
        to_status_name=payload["to_status"],
        actor=payload["actor"],
        note=payload.get("note"),
    )
    return jsonify(_serialize_sample(sample))
