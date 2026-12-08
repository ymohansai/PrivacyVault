from datetime import date

from marshmallow import RAISE, Schema, ValidationError, fields, validate, validates_schema

from app.services.files import ALLOWED


class ShareSchema(Schema):
    class Meta:
        unknown = RAISE
    email = fields.Str(required=True, validate=validate.Length(min=3, max=254))
    permission = fields.Str(required=True, validate=validate.OneOf(["VIEW", "DOWNLOAD"]))


class PermissionUpdateSchema(Schema):
    class Meta:
        unknown = RAISE
    permission = fields.Str(required=True, validate=validate.OneOf(["VIEW", "DOWNLOAD"]))


class MetadataSchema(Schema):
    class Meta:
        unknown = RAISE  # owner_id, role, etc. from a forged body are rejected outright
    title = fields.Str(validate=validate.Length(min=1, max=255))
    description = fields.Str(allow_none=True, validate=validate.Length(max=2000))

    @validates_schema
    def _need_one(self, data, **kw):
        if not data:
            raise ValidationError("Provide a title or description.")


class DeleteDocumentSchema(Schema):
    class Meta:
        unknown = RAISE
    password = fields.Str(required=True, validate=validate.Length(min=1, max=128))


class ListQuerySchema(Schema):
    class Meta:
        unknown = RAISE
    page = fields.Int(load_default=1, validate=validate.Range(min=1, max=100000))
    per_page = fields.Int(load_default=20, validate=validate.Range(min=1, max=100))
    q = fields.Str(load_default="", validate=validate.Length(max=100))
    type = fields.Str(load_default="", validate=validate.OneOf([""] + sorted(ALLOWED)))
    date_from = fields.Date(load_default=None)
    date_to = fields.Date(load_default=None)
    sort = fields.Str(load_default="created_at", validate=validate.OneOf(["created_at", "updated_at", "title", "size"]))
    order = fields.Str(load_default="desc", validate=validate.OneOf(["asc", "desc"]))


class AuditQuerySchema(Schema):
    class Meta:
        unknown = RAISE
    page = fields.Int(load_default=1, validate=validate.Range(min=1, max=100000))
    per_page = fields.Int(load_default=20, validate=validate.Range(min=1, max=100))
    q = fields.Str(load_default="", validate=validate.Length(max=100))
    action = fields.Str(load_default="", validate=validate.Length(max=64))
    status = fields.Str(load_default="", validate=validate.OneOf(["", "SUCCESS", "DENIED", "FAILURE"]))
    date_from = fields.Date(load_default=None)
    date_to = fields.Date(load_default=None)


class AdminUserUpdateSchema(Schema):
    class Meta:
        unknown = RAISE
    is_active = fields.Bool()

    @validates_schema
    def _need_one(self, data, **kw):
        if not data:
            raise ValidationError("Provide is_active.")


class AdminUsersQuerySchema(Schema):
    class Meta:
        unknown = RAISE
    page = fields.Int(load_default=1, validate=validate.Range(min=1, max=100000))
    per_page = fields.Int(load_default=20, validate=validate.Range(min=1, max=100))
    q = fields.Str(load_default="", validate=validate.Length(max=100))
