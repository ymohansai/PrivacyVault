"""Tamper-evident audit trail: an HMAC-SHA256 hash chain.

Each entry's hash = HMAC(secret, previous_hash | canonical_payload). The payload includes the entry's
sequence number, so deleted, reordered, inserted or edited entries break verification. Writes are
serialised by locking the single `audit_chain_state` row, and happen inside the caller's transaction so an
event is committed atomically with the business change it describes.

LIMITS (see docs/THREATS.md): an attacker who has BOTH database write access and the HMAC secret can
rebuild the chain. Truncating the newest entries is only detectable against `audit_chain_state` or an external
anchor, so run `flask audit-anchor` regularly and store its output outside the database (e.g. object-lock bucket).
"""
import hashlib
import hmac
import json
import os
from datetime import timedelta

from flask import current_app
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import AuditChainState, AuditLog
from app.utils import iso, utcnow

CHAIN_ID = "main"
GENESIS = "0" * 64

SUCCESS, DENIED, FAILURE = "SUCCESS", "DENIED", "FAILURE"
CHECKSUM_ACTIONS = {"DOCUMENT_UPLOAD", "DOCUMENT_REPLACE", "DOCUMENT_VERSION_RESTORE"}
DENIED_ACTIONS = {
    "UNAUTHORIZED_DOCUMENT_MODIFICATION", "UNAUTHORIZED_DOCUMENT_DELETION", "UNAUTHORIZED_DOCUMENT_ACCESS",
    "UNAUTHORIZED_PERMISSION_CHANGE", "SESSION_EXPIRED_ACCESS_ATTEMPT",
}
_FORBIDDEN_KEYS = {"password", "password_hash", "secret", "token", "cookie", "session", "content"}


def _canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _hmac(prev_hash: str, payload_json: str) -> str:
    key = current_app.config["AUDIT_HMAC_SECRET"].encode()
    return hmac.new(key, f"{prev_hash}|{payload_json}".encode(), hashlib.sha256).hexdigest()


def _payload(*, uuid, sequence, actor_uuid, action, status, document_uuid, version_uuid, created_at, metadata_json) -> str:
    return _canonical({
        "uuid": uuid, "sequence": sequence, "actor": actor_uuid, "action": action, "status": status,
        "document": document_uuid, "version": version_uuid, "created_at": iso(created_at), "metadata": metadata_json,
    })


def _clean_metadata(meta: dict | None) -> str:
    meta = {k: v for k, v in (meta or {}).items() if k.lower() not in _FORBIDDEN_KEYS}
    text = _canonical(meta)
    return text if len(text) <= 4000 else _canonical({"truncated": True})


def _locked_chain() -> AuditChainState:
    q = select(AuditChainState).where(AuditChainState.chain_id == CHAIN_ID).with_for_update()
    chain = db.session.execute(q).scalar_one_or_none()
    if chain is None:
        try:
            with db.session.begin_nested():
                db.session.add(AuditChainState(chain_id=CHAIN_ID, latest_sequence=0, latest_hash=GENESIS))
        except IntegrityError:  # another request created it first
            pass
        chain = db.session.execute(q).scalar_one()
    return chain


def record(action, *, actor=None, document=None, version=None, status=SUCCESS, metadata=None,
           dedupe_seconds: int = 0) -> AuditLog | None:
    """Append one event inside the caller's transaction (the caller commits). Returns None when deduplicated.

    Define "a successful view": the request was authorised, the file passed integrity verification and the
    response is about to be sent. Repeats by the same user for the same version within `dedupe_seconds` count once.
    """
    if dedupe_seconds and actor is not None and document is not None:
        since = utcnow() - timedelta(seconds=dedupe_seconds)
        q = select(AuditLog.id).where(
            AuditLog.actor_id == actor.id, AuditLog.document_id == document.id, AuditLog.action == action,
            AuditLog.version_id == (version.id if version else None), AuditLog.status == SUCCESS,
            AuditLog.created_at >= since,
        ).limit(1)
        if db.session.execute(q).first():
            return None

    chain = _locked_chain()
    sequence = chain.latest_sequence + 1
    created_at = utcnow().replace(microsecond=0)
    entry = AuditLog(
        sequence=sequence, actor_id=actor.id if actor else None, document_id=document.id if document else None,
        version_id=version.id if version else None, action=action, status=status,
        event_metadata=_clean_metadata(metadata), created_at=created_at, prev_hash=chain.latest_hash, entry_hash="",
    )
    import uuid as _uuid
    entry.uuid = str(_uuid.uuid4())
    payload = _payload(
        uuid=entry.uuid, sequence=sequence, actor_uuid=actor.uuid if actor else None, action=action, status=status,
        document_uuid=document.uuid if document else None, version_uuid=version.uuid if version else None,
        created_at=created_at, metadata_json=entry.event_metadata,
    )
    entry.entry_hash = _hmac(chain.latest_hash, payload)
    db.session.add(entry)
    chain.latest_sequence, chain.latest_hash, chain.updated_at = sequence, entry.entry_hash, utcnow()
    db.session.flush()
    return entry


def record_denied(action, *, actor, document=None, metadata=None):
    """Denied attempts are committed immediately (the request is about to fail with 403)."""
    entry = record(action, actor=actor, document=document, status=DENIED, metadata=metadata)
    db.session.commit()
    return entry


def entry_hash_matches(entry: AuditLog) -> bool:
    payload = _payload(
        uuid=entry.uuid, sequence=entry.sequence, actor_uuid=entry.actor.uuid if entry.actor else None,
        action=entry.action, status=entry.status, document_uuid=entry.document.uuid if entry.document else None,
        version_uuid=entry.version.uuid if entry.version else None, created_at=entry.created_at,
        metadata_json=entry.event_metadata,
    )
    return hmac.compare_digest(_hmac(entry.prev_hash, payload), entry.entry_hash)


def verify_chain() -> dict:
    """Walk the whole chain. Reports the first broken sequence and why."""
    expected, prev, checked = 1, GENESIS, 0
    result = {"valid": True, "checked": 0, "first_invalid_sequence": None, "reason": None}

    def fail(seq, reason):
        result.update(valid=False, first_invalid_sequence=seq, reason=reason)

    for entry in db.session.execute(select(AuditLog).order_by(AuditLog.sequence)).scalars().yield_per(500):
        if entry.sequence != expected:
            fail(expected, "entry missing, inserted or reordered"); break
        if entry.prev_hash != prev:
            fail(entry.sequence, "previous-hash link broken"); break
        if not entry_hash_matches(entry):
            fail(entry.sequence, "entry content or hash was modified"); break
        if entry.action in CHECKSUM_ACTIONS and entry.version is not None:
            audited = json.loads(entry.event_metadata or "{}").get("sha256")
            if audited and audited != entry.version.sha256:  # file AND checksum column rewritten together
                fail(entry.sequence, "stored version checksum differs from the checksum recorded in the audit chain"); break
        prev, expected, checked = entry.entry_hash, expected + 1, checked + 1
    result["checked"] = checked

    chain = db.session.get(AuditChainState, CHAIN_ID)
    latest_seq, latest_hash = (chain.latest_sequence, chain.latest_hash) if chain else (0, GENESIS)
    if result["valid"] and (latest_seq != checked or latest_hash != prev):
        fail(checked + 1, "newest entries were removed or the chain state does not match")
    result.update(latest_sequence=latest_seq, latest_hash=latest_hash, anchors=_check_anchors())
    if not result["anchors"]["ok"] and result["valid"]:
        fail(None, "an external anchor does not match the database")
    return result


def write_anchor() -> dict:
    """Append the current chain head to the external anchor file (ship this file off the database host)."""
    chain = db.session.get(AuditChainState, CHAIN_ID)
    anchor = {"sequence": chain.latest_sequence if chain else 0, "hash": chain.latest_hash if chain else GENESIS,
              "at": iso(utcnow())}
    with open(current_app.config["AUDIT_ANCHOR_PATH"], "a", encoding="utf-8") as fh:
        fh.write(json.dumps(anchor) + "\n")
    return anchor


def _check_anchors() -> dict:
    path = current_app.config["AUDIT_ANCHOR_PATH"]
    if not os.path.exists(path):
        return {"checked": 0, "ok": True}
    checked = 0
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                a = json.loads(line)
            except ValueError:
                continue
            checked += 1
            if a["sequence"] == 0:
                continue
            row = db.session.execute(select(AuditLog.entry_hash).where(AuditLog.sequence == a["sequence"])).first()
            if row is None or row[0] != a["hash"]:
                return {"checked": checked, "ok": False, "failed_sequence": a["sequence"]}
    return {"checked": checked, "ok": True}
