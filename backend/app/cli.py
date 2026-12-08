import click
from flask import current_app
from marshmallow import ValidationError

from app.models.user import ROLE_ADMIN
from app.schemas.auth import RegisterSchema
from app.security.sessions import cleanup_expired_sessions
from app.services.auth_service import register_user
from app.utils import ApiError


def register_cli(app):
    @app.cli.command("create-admin")
    @click.option("--email", prompt=True)
    @click.option("--full-name", prompt=True)
    @click.password_option()
    def create_admin(email, full_name, password):
        """Create the first and only administrator account."""
        try:
            data = RegisterSchema().load({"email": email, "full_name": full_name, "password": password})
            user = register_user(data["email"], data["full_name"], data["password"], role=ROLE_ADMIN)
        except ValidationError as err:
            raise click.ClickException(str(err.messages))
        except ApiError as err:
            raise click.ClickException(err.message)
        click.echo(f"Administrator created: {user.email}")

    @app.cli.command("cleanup-sessions")
    def cleanup_sessions():
        """Delete expired server-side sessions (run from cron or a scheduler)."""
        click.echo(f"Removed {cleanup_expired_sessions()} expired session(s).")


def register_audit_cli(app):
    import json

    from app.services import audit
    from app.services.document_service import purge_expired_documents

    @app.cli.command("audit-anchor")
    def audit_anchor():
        """Append the current audit chain head to AUDIT_ANCHOR_PATH. Store that file OUTSIDE the database host."""
        click.echo(json.dumps(audit.write_anchor()))

    @app.cli.command("audit-verify")
    def audit_verify():
        """Verify the whole audit chain; exits non-zero if tampering is detected."""
        result = audit.verify_chain()
        click.echo(json.dumps(result))
        raise SystemExit(0 if result["valid"] else 1)

    @app.cli.command("purge-expired-documents")
    def purge_documents():
        """Permanently remove file bytes for documents past their seven-day recovery period."""
        total = 0
        while True:
            batch = purge_expired_documents()
            total += batch
            if batch == 0:
                break
        click.echo(f"Permanently purged {total} expired document(s).")
