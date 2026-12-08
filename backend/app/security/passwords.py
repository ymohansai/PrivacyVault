"""Argon2id hashing and password policy."""
import re

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from flask import current_app

_SYMBOL = re.compile(r"[^A-Za-z0-9]")


def _hasher() -> PasswordHasher:
    c = current_app.config
    return PasswordHasher(time_cost=c["ARGON2_TIME_COST"], memory_cost=c["ARGON2_MEMORY_COST"],
                          parallelism=c["ARGON2_PARALLELISM"])  # Argon2id is the library default


def hash_password(password: str) -> str:
    return _hasher().hash(password)


def verify_password(stored_hash: str, password: str) -> bool:
    try:
        return _hasher().verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(stored_hash: str) -> bool:
    return _hasher().check_needs_rehash(stored_hash)


def dummy_hash() -> str:
    """Hash verified when the email is unknown, so response time doesn't reveal registration."""
    cache = current_app.extensions.setdefault("pv_dummy", {})
    if "hash" not in cache:
        cache["hash"] = hash_password("privacyvault-timing-equaliser")
    return cache["hash"]


def password_problems(password: str, email: str = "") -> list[str]:
    problems = []
    minimum = current_app.config["PASSWORD_MIN_LENGTH"]
    if len(password) < minimum:
        problems.append(f"Use at least {minimum} characters.")
    if len(password) > 128:
        problems.append("Use at most 128 characters.")
    if not re.search(r"[a-z]", password):
        problems.append("Add a lowercase letter.")
    if not re.search(r"[A-Z]", password):
        problems.append("Add an uppercase letter.")
    if not re.search(r"\d", password):
        problems.append("Add a number.")
    if not _SYMBOL.search(password):
        problems.append("Add a symbol.")
    squash = lambda v: re.sub(r"[^a-z0-9]", "", v.lower())  # noqa: E731
    local = squash(email.split("@")[0])
    if len(local) >= 4 and local in squash(password):
        problems.append("Do not include your email name in the password.")
    return problems
