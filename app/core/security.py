"""Password hashing and session tokens."""

import base64
import hashlib
import hmac
import secrets
import unicodedata

# N, r and p recommended by the OWASP Password Storage Cheat Sheet. Each hash uses 128 MiB of memory.
SCRYPT_PARAMETERS = (2**17, 8, 1)
# Stored hashes with any other parameters are rejected without calculating anything. After changing the
# parameters above, keep the previous ones here while there are hashes that use them.
SUPPORTED_PARAMETERS = (SCRYPT_PARAMETERS,)
SCRYPT_MAX_MEMORY = 2**28
SALT_BYTES = 16
HASH_BYTES = 32
TOKEN_BYTES = 32


def normalize_password(password: str) -> str:
    """Use the same characters for texts that look the same but were typed differently."""
    return unicodedata.normalize("NFC", password)


def hash_password(password: str) -> str:
    """Hash a password with a new salt. The result has the parameters, so they can change later."""
    salt = secrets.token_bytes(SALT_BYTES)
    return _encode(salt, _scrypt(password, salt, SCRYPT_PARAMETERS))


def verify_password(password: str, password_hash: str) -> bool:
    """Whether a password matches a hash. A damaged or unsupported hash matches no password."""
    try:
        parameters, salt, expected = _decode(password_hash)
        actual = _scrypt(password, salt, parameters)
    except ValueError:
        return False
    return hmac.compare_digest(actual, expected)


def unmatchable_hash() -> str:
    """A valid hash of no known password. Checking it takes the same time as checking a real one."""
    return _encode(bytes(SALT_BYTES), bytes(HASH_BYTES))


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def hash_token(token: str) -> str:
    """Hash a session token. It is random and long, so it does not need a slow hash like a password."""
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def _encode(salt: bytes, digest: bytes) -> str:
    encoded = [base64.b64encode(value).decode("ascii") for value in (salt, digest)]
    return "$".join(["scrypt", *map(str, SCRYPT_PARAMETERS), *encoded])


def _decode(password_hash: str) -> tuple[tuple[int, int, int], bytes, bytes]:
    """Read a stored hash. Everything is checked here, before the slow calculation."""
    algorithm, n, r, p, salt, digest = password_hash.split("$")
    # Compared as text, because int() also accepts other ways to write the same number.
    supported = {tuple(map(str, parameters)): parameters for parameters in SUPPORTED_PARAMETERS}
    if algorithm != "scrypt" or (n, r, p) not in supported:
        raise ValueError("Unsupported password hash")
    return supported[n, r, p], _decode_bytes(salt, SALT_BYTES), _decode_bytes(digest, HASH_BYTES)


def _decode_bytes(text: str, length: int) -> bytes:
    value = base64.b64decode(text, validate=True)
    # Encoding it again rejects other texts with the same value.
    if len(value) != length or base64.b64encode(value).decode("ascii") != text:
        raise ValueError("Damaged password hash")
    return value


def _scrypt(password: str, salt: bytes, parameters: tuple[int, int, int]) -> bytes:
    n, r, p = parameters
    data = normalize_password(password).encode("utf-8")
    return hashlib.scrypt(
        data, salt=salt, n=n, r=r, p=p, maxmem=SCRYPT_MAX_MEMORY, dklen=HASH_BYTES
    )
