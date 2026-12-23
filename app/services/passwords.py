"""Rules for new passwords. They always apply to the complete password, never to a part of it."""

import string
import unicodedata
from functools import cache
from pathlib import Path

from app.core.security import normalize_password

MIN_LENGTH = 15
MAX_LENGTH = 128
# The origin and license of the list are in NOTICE.md, in the same folder.
WEAK_PASSWORDS_FILE = Path(__file__).resolve().parents[1] / "data" / "weak-passwords.txt"
PRODUCT_NAMES = ("ServiHome FSM", "ServiHome Solutions")


class InvalidPasswordError(ValueError):
    """The password does not follow the rules. The message never includes it."""


def check_new_password(password: str, *, username: str, name: str) -> None:
    """Raise an error if the password cannot be used for this person."""
    password = normalize_password(password)
    if not MIN_LENGTH <= len(password) <= MAX_LENGTH:
        raise InvalidPasswordError(
            f"The password must have between {MIN_LENGTH} and {MAX_LENGTH} characters."
        )
    # Control characters, and halves of characters that cannot be stored as text.
    if any(unicodedata.category(character) in ("Cc", "Cs") for character in password):
        raise InvalidPasswordError("The password has characters that are not valid.")

    text = password.casefold()
    if text in _weak_passwords():
        raise InvalidPasswordError("The password is too common.")
    if _without_spaces(text) in {
        _without_spaces(normalize_password(value).casefold())
        for value in (username, name, *PRODUCT_NAMES)
    }:
        raise InvalidPasswordError("The password cannot be a name or the username.")
    if _is_repetition(text) or _is_sequence(text):
        raise InvalidPasswordError("The password cannot be only a repetition or a sequence.")


@cache
def _weak_passwords() -> frozenset[str]:
    return frozenset(WEAK_PASSWORDS_FILE.read_text(encoding="utf-8").splitlines())


def _without_spaces(text: str) -> str:
    return "".join(text.split())


def _is_repetition(text: str) -> bool:
    """Whether a block is repeated from beginning to end. The last repetition can be incomplete."""
    return any(text[size:] == text[:-size] for size in range(1, len(text) // 2 + 1))


def _is_sequence(text: str) -> bool:
    """Whether all the text is consecutive digits or letters, in any direction."""
    for characters in (string.digits, string.ascii_lowercase):
        repeated = characters * (MAX_LENGTH // len(characters) + 2)
        if text in repeated or text in repeated[::-1]:
            return True
    return False
