import logging
import threading
import time

from app import create_app

app = create_app()


def _purge_expired_documents():
    from app.extensions import db
    from app.services.document_service import purge_expired_documents

    while True:
        time.sleep(3600)
        with app.app_context():
            try:
                purged = purge_expired_documents()
                if purged:
                    app.logger.info("permanently purged %s expired document(s)", purged)
            except Exception:
                db.session.rollback()
                app.logger.exception("scheduled document purge failed")


if __name__ == "__main__":
    threading.Thread(target=_purge_expired_documents, name="document-purger", daemon=True).start()
    app.run(host="127.0.0.1", port=5000)
