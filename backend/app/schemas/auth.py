import re
from datetime import datetime, timezone

from email_validator import EmailNotValidError, validate_email
from marshmallow import RAISE, Schema, ValidationError, fields, post_load, validate, validates, validates_schema

from app.security.passwords import password_problems

_BAD_NAME = re.compile(r"[<>\x00-\x1f]")


def normalise_email(value: str) -> str:
    try:
        return validate_email(value, check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        raise ValidationError("Enter a valid email address.")


class RegisterSchema(Schema):
    class Meta:
        unknown = RAISE  # a forged "role" field is rejected, not ignored

    email = fields.Str(required=True, validate=validate.Length(max=254))
    full_name = fields.Str(required=True, validate=validate.Length(min=2, max=100))
    password = fields.Str(required=True, load_only=True)

    @validates("email")
    def _email(self, value, **kw):
        normalise_email(value)

    @validates("full_name")
    def _name(self, value, **kw):
        if _BAD_NAME.search(value):
            raise ValidationError("Name contains characters that are not allowed.")

    @validates_schema
    def _password(self, data, **kw):
        if "password" in data:
            problems = password_problems(data["password"], data.get("email", ""))
            if problems:
                raise ValidationError(problems, field_name="password")

    @post_load
    def _clean(self, data, **kw):
        data["email"] = normalise_email(data["email"])
        data["full_name"] = " ".join(data["full_name"].split())
        return data


class LoginSchema(Schema):
    class Meta:
        unknown = RAISE

    email = fields.Str(required=True, validate=validate.Length(min=3, max=254))
    password = fields.Str(required=True, validate=validate.Length(min=1, max=128))

    @post_load
    def _clean(self, data, **kw):
        data["email"] = data["email"].strip().lower()
        return data


class ProfileUpdateSchema(Schema):
    class Meta:
        unknown = RAISE

    phone_number = fields.Str(allow_none=True, validate=validate.Length(max=32))
    gender = fields.Str(allow_none=True, validate=validate.OneOf(["", "male", "female", "non_binary", "other", "prefer_not_to_say"]))
    location = fields.Str(allow_none=True, validate=validate.Length(max=120))
    date_of_birth = fields.Date(allow_none=True)
    theme = fields.Str(validate=validate.OneOf(["LIGHT", "DARK"]))

    @validates_schema
    def _validate_profile(self, data, **kw):
        if not data:
            raise ValidationError("Provide at least one profile field.")
        phone = data.get("phone_number")
        if phone and phone.strip() and not re.fullmatch(r"[+()0-9.\-\s]{7,32}", phone.strip()):
            raise ValidationError({"phone_number": ["Enter a valid phone number."]})
        dob = data.get("date_of_birth")
        if dob and dob > datetime.now(timezone.utc).date():
            raise ValidationError({"date_of_birth": ["Date of birth cannot be in the future."]})

    @post_load
    def _clean_profile(self, data, **kw):
        for field in ("phone_number", "gender", "location"):
            if field in data and isinstance(data[field], str):
                data[field] = data[field].strip() or None
        return data


class ChangePasswordSchema(Schema):
    class Meta:
        unknown = RAISE

    current_password = fields.Str(required=True, validate=validate.Length(min=1, max=128))
    new_password = fields.Str(required=True, validate=validate.Length(min=1, max=128))
