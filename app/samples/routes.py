# app/samples/routes.py
from flask import Blueprint, jsonify, request, url_for

samples_bp = Blueprint("samples", __name__)


def filter_received_ids(samples: list[dict]) -> list[int]:
    return [s["id"] for s in samples if s["status"] == "RECEIVED"]


def get_accession_ids(samples: list[dict]) -> list[str]:
    return [s["accession_id"] for s in samples]


@samples_bp.route("/samples/<int:sample_id>")
def get_sample(sample_id):
    return jsonify(sample_id=sample_id, type=str(type(sample_id)))


@samples_bp.route("/samples", methods=["GET", "POST"])
def sample_collection():
    if request.method == "POST":
        data = request.get_json()
        return jsonify(received=data), 200
    return jsonify(message="Here is where would list all the samples!"), 200


@samples_bp.route("/samples/<string:accession_id>")
def get_accession_id(accession_id):
    return jsonify(accession_id=accession_id, status="RECEIVED"), 200


@samples_bp.route("/samples/intake-form", methods=["POST"])
def intake_form():
    sample_type = request.form.get("sample_type")
    accession_id = request.form.get("accession_id")
    return jsonify(accession_id=accession_id, sample_type=sample_type), 201


@samples_bp.route("/samples/<string:accession_id>/link")
def sample_link(accession_id):
    generated_url = url_for("samples.get_accession_id", accession_id=accession_id)
    return jsonify(generated_url=generated_url), 200