from app.errors import ConflictError, IllegalTransitionError, NotFoundError
from app.extensions import db
from app.samples.models import CustodyEvent, Sample, SampleStatus

LEGAL_TRANSITIONS = {
    SampleStatus.REGISTERED: {SampleStatus.RECEIVED, SampleStatus.REJECTED},
    SampleStatus.RECEIVED: {SampleStatus.ACCESSIONED, SampleStatus.REJECTED},
    SampleStatus.ACCESSIONED: {SampleStatus.IN_TESTING, SampleStatus.FAILED_QC},
    SampleStatus.IN_TESTING: {SampleStatus.COMPLETE, SampleStatus.FAILED_QC},
    SampleStatus.COMPLETE: set(),
    SampleStatus.REJECTED: set(),
    SampleStatus.FAILED_QC: set(),
}


def create_sample(data):
    existing = db.session.query(Sample).filter_by(accession_id=data["accession_id"]).first()
    if existing:
        raise ConflictError(f"Sample with accession_id '{data['accession_id']}' already exists.")

    sample = Sample(
        accession_id=data["accession_id"],
        kit_order_id=data["kit_order_id"],
        sample_type=data["sample_type"],
        storage_location_id=data.get("storage_location_id"),
    )
    db.session.add(sample)
    db.session.commit()
    return sample


def get_sample_by_accession(accession_id):
    sample = db.session.query(Sample).filter_by(accession_id=accession_id).first()
    if not sample:
        raise NotFoundError(f"Sample with accession_id '{accession_id}' does not exist.")
    return sample


def list_samples(status=None, page=1, per_page=20):
    query = db.session.query(Sample)
    if status:
        query = query.filter_by(status=SampleStatus[status])
    return query.paginate(page=page, per_page=per_page, error_out=False)


def update_sample(accession_id, data):
    sample = get_sample_by_accession(accession_id)
    if "sample_type" in data:
        sample.sample_type = data["sample_type"]
    if "storage_location_id" in data:
        sample.storage_location_id = data["storage_location_id"]
    db.session.commit()
    return sample


def transition_sample(accession_id, to_status_name, actor, note=None):
    sample = get_sample_by_accession(accession_id)
    to_status = SampleStatus[to_status_name]
    current_status = sample.status

    allowed = LEGAL_TRANSITIONS.get(current_status, set())
    if to_status not in allowed:
        raise IllegalTransitionError(
            f"Cannot transition sample from {current_status.name} to {to_status.name}."
        )

    event = CustodyEvent(
        sample_id=sample.id,
        from_status=current_status,
        to_status=to_status,
        actor=actor,
        note=note,
    )
    sample.status = to_status
    db.session.add(event)
    db.session.commit()
    return sample
