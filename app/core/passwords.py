"""What counts as an acceptable password. Supervisors may use a 6-digit PIN."""
from app.core.config import PUBLIC_PASSWORDS
from app.models.user import UserRole

PIN_LENGTH = 6


def is_obvious(pin: str) -> bool:
    steps = {(int(b) - int(a)) % 10 for a, b in zip(pin, pin[1:])}
    counts_up_or_down = steps in ({1}, {9})
    repeats = any(pin == pin[:size] * (len(pin) // size) for size in (1, 2, 3))
    return counts_up_or_down or repeats or pin in {"112233", "332211"}


def check_new_password(password: str, role: UserRole) -> None:
    """Raise ValueError, with a message for the person choosing, if the password is unsuitable."""
    digits = password.isascii() and password.isdigit()
    if role == UserRole.OWNER and (len(password) < 8 or digits):
        raise ValueError("An owner's password needs at least 8 characters and cannot be only digits.")
    if digits:
        if len(password) != PIN_LENGTH:
            raise ValueError("A PIN needs exactly 6 digits.")
        if is_obvious(password):
            raise ValueError("This PIN is too easy to guess. Choose another.")
    elif len(password) < 8:
        raise ValueError("Use a 6-digit PIN, or a password of at least 8 characters.")
    # bcrypt reads no further than this
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password cannot be longer than 72 bytes.")
    if password in PUBLIC_PASSWORDS:
        raise ValueError("This password is a published example. Choose another.")
