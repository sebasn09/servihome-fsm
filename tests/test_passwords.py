"""Unit tests for password hashing and the rules for new passwords. All of them are fictional."""

import base64
import hashlib
import secrets
import unicodedata

import pytest

from app.core import security
from app.core.security import hash_password, verify_password
from app.main import STATIC_DIRECTORY
from app.services import passwords
from app.services.passwords import WEAK_PASSWORDS_FILE, InvalidPasswordError, check_new_password


def check(password: str) -> None:
    check_new_password(password, username="fictional.administrator", name="María  Ficticia Inventada")


def test_hash_uses_the_approved_parameters() -> None:
    """TC-N001-01: the hash uses the documented parameters, and does not include the password."""
    password = secrets.token_urlsafe(20)

    password_hash = hash_password(password)

    algorithm, n, r, p, salt, digest = password_hash.split("$")
    assert (algorithm, n, r, p) == ("scrypt", "131072", "8", "1")
    assert (len(salt), len(digest)) == (24, 44)  # 16 and 32 bytes in Base64.
    assert password not in password_hash
    assert verify_password(password, password_hash)
    assert not verify_password(f"{password}x", password_hash)


@pytest.mark.usefixtures("fast_hashing")
def test_salts_are_different() -> None:
    """TC-N001-02: the same password has a different hash each time."""
    password = secrets.token_urlsafe(20)

    assert hash_password(password) != hash_password(password)


@pytest.mark.usefixtures("fast_hashing")
def test_parameters_are_read_from_the_hash(monkeypatch: pytest.MonkeyPatch) -> None:
    """TC-N001-03: old hashes are still valid after changing the parameters."""
    password = secrets.token_urlsafe(20)
    old_hash = hash_password(password)
    monkeypatch.setattr(security, "SCRYPT_PARAMETERS", (2**5, 8, 1))
    monkeypatch.setattr(security, "SUPPORTED_PARAMETERS", ((2**4, 8, 1), (2**5, 8, 1)))

    new_hash = hash_password(password)
    assert new_hash.startswith("scrypt$32$")
    assert verify_password(password, new_hash)
    assert verify_password(password, old_hash)

    monkeypatch.setattr(security, "SUPPORTED_PARAMETERS", ((2**5, 8, 1),))
    assert not verify_password(password, old_hash)


@pytest.mark.usefixtures("fast_hashing")
def test_only_nfc_equivalents_match() -> None:
    """TC-N001-04: accents typed in two ways are the same, but similar characters are not."""
    password_hash = hash_password("contraseña ficticia ①")

    assert verify_password(unicodedata.normalize("NFD", "contraseña ficticia ①"), password_hash)
    # NFKC would treat them as equal.
    assert not verify_password("contraseña ficticia 1", password_hash)
    assert not verify_password(" contraseña ficticia ①", password_hash)


@pytest.mark.usefixtures("fast_hashing")
def test_damaged_hash_does_not_match() -> None:
    """TC-N001-05: a hash that cannot be read never matches, and does not cause an error."""
    password = secrets.token_urlsafe(20)
    valid = hash_password(password)
    parts = valid.split("$")
    damaged = ["", "scrypt", password, valid[:-6], valid.replace("scrypt", "other")]
    damaged += ["$".join([*parts[:5], ""]), "$".join([parts[0], "x", *parts[2:]])]
    damaged += ["$".join([parts[0], str(2**30), *parts[2:]]), "$".join([*parts[:4], "*", parts[5]])]

    assert [item for item in damaged if verify_password(password, item)] == []
    assert not verify_password("\ud800" * 15, valid)


def forged_hash(password: str, n: str, r: str, p: str, salt: bytes, length: int = 32) -> str:
    """A hash that is calculated correctly, but with values that the application does not use."""
    values = {"n": int(n), "r": int(r), "p": int(p)}
    digest = hashlib.scrypt(password.encode(), salt=salt, dklen=length, maxmem=2**28, **values)
    encoded = [base64.b64encode(value).decode() for value in (salt, digest)]
    return "$".join(["scrypt", n, r, p, *encoded])


@pytest.mark.parametrize(
    ("n", "r", "p", "salt_length", "length"),
    [
        pytest.param("2", "1", "1", 16, 32, id="weak"),
        pytest.param("16384", "8", "1", 16, 32, id="less-memory"),
        pytest.param("131072", "8", "2", 16, 32, id="more-work"),
        pytest.param("131_072", "8", "1", 16, 32, id="underscore"),
        pytest.param("131072", " 8", "1", 16, 32, id="space"),
        pytest.param("131072", "8", "+1", 16, 32, id="sign"),
        pytest.param("0131072", "8", "1", 16, 32, id="zero"),
        pytest.param("131072", "8", "1", 0, 32, id="no-salt"),
        pytest.param("131072", "8", "1", 15, 32, id="short-salt"),
        pytest.param("131072", "8", "1", 1000, 32, id="long-salt"),
        pytest.param("131072", "8", "1", 16, 31, id="short-digest"),
        pytest.param("131072", "8", "1", 16, 64, id="long-digest"),
    ],
)
def test_unsupported_hash_is_rejected_before_hashing(
    monkeypatch: pytest.MonkeyPatch, n: str, r: str, p: str, salt_length: int, length: int
) -> None:
    """TC-N001-15: a hash with other parameters or lengths is rejected, even if it is correct."""
    password = secrets.token_urlsafe(20)
    password_hash = forged_hash(password, n, r, p, b"0" * salt_length, length)

    def unexpected(*_: object, **__: object) -> bytes:
        raise AssertionError("Nothing should be calculated")

    monkeypatch.setattr(security.hashlib, "scrypt", unexpected)
    assert not verify_password(password, password_hash)


@pytest.mark.parametrize(
    ("n", "r", "p"),
    [
        pytest.param(str(2**60), "8", "1", id="memory"),
        pytest.param("131072", "9" * 5000, "1", id="block"),
        pytest.param("131072", "8", str(2**30), id="work"),
        pytest.param("-1", "8", "1", id="negative"),
        pytest.param("", "", "", id="empty"),
        pytest.param("١٣١٠٧٢", "8", "1", id="other-digits"),
    ],
)
def test_oversized_or_malformed_parameters_are_rejected(
    monkeypatch: pytest.MonkeyPatch, n: str, r: str, p: str
) -> None:
    """TC-N001-16: parameters that would block the application are never used."""
    monkeypatch.setattr(security.hashlib, "scrypt", None)
    salt, digest = hash_ending()

    assert not verify_password("frase ficticia", "$".join(["scrypt", n, r, p, salt, digest]))


def hash_ending() -> tuple[str, str]:
    return base64.b64encode(b"0" * 16).decode(), base64.b64encode(b"0" * 32).decode()


@pytest.mark.parametrize(
    "password",
    [
        pytest.param("x7" + "áéíóú frase" + "zz", id="15"),
        pytest.param("una frase ficticia con espacios ", id="spaces"),
        pytest.param("clave ficticia 🔧🏠", id="emojis"),
        pytest.param("ab" + "cdxy" * 31 + "zz", id="128"),
    ],
)
def test_valid_password_is_accepted(password: str) -> None:
    """TC-N001-06: phrases with 15 to 128 characters are accepted, without other conditions."""
    check(password)


@pytest.mark.parametrize("password", ["", "x7 frase corta", "ab" + "cdxy" * 31 + "zzz"])
def test_password_length(password: str) -> None:
    """TC-N001-07: passwords with less than 15 or more than 128 characters are rejected."""
    with pytest.raises(InvalidPasswordError, match="between 15 and 128"):
        check(password)


def test_length_is_measured_after_normalization() -> None:
    """TC-N001-08: a letter and its accent count as one character."""
    decomposed = unicodedata.normalize("NFD", "áéíóú ficticia")
    assert len(decomposed) > 15

    with pytest.raises(InvalidPasswordError, match="between 15 and 128"):
        check(decomposed)


@pytest.mark.parametrize(
    "password", ["frase ficticia\x00H", "frase\tficticia uno", "frase ficticia \ud83d"]
)
def test_control_characters_are_rejected(password: str) -> None:
    """TC-N001-09: characters that a form cannot send, such as the arrow keys, are rejected."""
    with pytest.raises(InvalidPasswordError, match="not valid"):
        check(password)


def test_weak_password_list() -> None:
    """TC-N001-10: the list is complete, private and ready to be compared."""
    entries = WEAK_PASSWORDS_FILE.read_text(encoding="utf-8").splitlines()

    assert len(entries) == len(set(entries)) == 326
    assert all(15 <= len(entry) <= 128 and "@" not in entry for entry in entries)
    assert all(entry == unicodedata.normalize("NFC", entry).casefold() for entry in entries)
    assert not WEAK_PASSWORDS_FILE.is_relative_to(STATIC_DIRECTORY)


def test_only_complete_weak_passwords_are_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    """TC-N001-11: a common password is rejected with any capitals, but can be part of another."""
    monkeypatch.setattr(passwords, "_weak_passwords", lambda: frozenset({"palabra inventada"}))

    for password in ("palabra inventada", "Palabra INVENTADA"):
        with pytest.raises(InvalidPasswordError, match="too common"):
            check(password)
    check("palabra inventada x")


def test_every_listed_password_is_rejected() -> None:
    """TC-N001-12: the real list is applied."""
    for password in WEAK_PASSWORDS_FILE.read_text(encoding="utf-8").splitlines():
        with pytest.raises(InvalidPasswordError, match="too common"):
            check(password.upper() if password.isascii() else password)


@pytest.mark.parametrize(
    "password",
    [
        "Fictional.Administrator",
        "maría ficticia inventada",
        "MaríaFicticiaInventada",
        "servihome solutions",
    ],
)
def test_names_are_rejected(password: str) -> None:
    """TC-N001-13: the password cannot be the username, the name or the product, but can have them."""
    with pytest.raises(InvalidPasswordError, match="name or the username"):
        check(password)
    check(f"{password} 7x")


@pytest.mark.parametrize(
    "password",
    [
        "a" * 15,
        "abc" * 5,
        "Clave 7xClave 7x",
        "xyzwxyzwxyzwxyzwx",
        "1234567890123456",
        "ABCDEFGHIJKLMNOP",
        "zyxwvutsrqponmlk",
    ],
)
def test_repetitions_and_sequences_are_rejected(password: str) -> None:
    """TC-N001-14: the password cannot be only a repetition or a sequence, but can have them."""
    with pytest.raises(InvalidPasswordError, match="too common|repetition or a sequence"):
        check(password)
    check(f"{password}-frase")
