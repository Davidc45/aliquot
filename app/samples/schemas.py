from marshmallow import Schema, fields, validate

from app.samples.models import SampleStatus


class SampleCreateSchema(Schema):
    accession_id = fields.Str(required=True, validate=validate.Length(min=1, max=50))
    kit_order_id = fields.Int(required=True)
    sample_type = fields.Str(required=True, validate=validate.Length(min=1, max=50))
    storage_location_id = fields.Int(required=False, allow_none=True)


class SampleUpdateSchema(Schema):
    sample_type = fields.Str(required=False, validate=validate.Length(min=1, max=50))
    storage_location_id = fields.Int(required=False, allow_none=True)


class SampleTransitionSchema(Schema):
    to_status = fields.Str(
        required=True,
        validate=validate.OneOf([s.name for s in SampleStatus]),
    )
    actor = fields.Str(required=True, validate=validate.Length(min=1, max=120))
    note = fields.Str(required=False, allow_none=True)
