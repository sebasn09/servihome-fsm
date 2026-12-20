"""Unit tests for address normalization (BR-005). All the addresses are fictional."""

import pytest

from app.services.addresses import normalize_address


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("Calle 0 # 0-00", "Cll 0 # 0-00"),
        ("Cll 0 # 0-00", "Cll 0 # 0-00"),
        ("cALLE 0 # 0-00", "Cll 0 # 0-00"),
        ("CLL 0 # 0-00", "Cll 0 # 0-00"),
        ("Carrera 0 # 0-00", "Cr 0 # 0-00"),
        ("Cr 0 # 0-00", "Cr 0 # 0-00"),
        ("CARRERA 0 # 0-00", "Cr 0 # 0-00"),
        ("cr 0 # 0-00", "Cr 0 # 0-00"),
        ("  \t Calle 0 # 0-00", "Cll 0 # 0-00"),
    ],
)
def test_street_types_are_normalized(address: str, expected: str) -> None:
    """TC-003-05: the approved variations have the same result, regardless of case."""
    assert normalize_address(address) == expected


def test_spaces_are_normalized() -> None:
    """TC-003-13: surrounding and repeated spaces are removed."""
    assert normalize_address("  Calle   0 \t #  0-00\n") == "Cll 0 # 0-00"


@pytest.mark.parametrize(
    "address",
    [
        "Callejón 0",
        "Lacalle 0",
        "Crucero 0",
        "Carreras 0",
        "Crédito 0",
        "Calle0",
        "Calle-Real 0",
        "Cra 0",
        "Kr 0",
        "Avenida 0",
        "Diagonal 0",
    ],
)
def test_other_words_do_not_change(address: str) -> None:
    """TC-003-14: parts of words and street types that are not approved are preserved."""
    assert normalize_address(address) == address


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("CALLE 45 # 20-30", "Cll 45 # 20-30"),
        ("carrera 50 # 10-20", "Cr 50 # 10-20"),
        ("Calle 45 # 20-30 Edificio La Carrera", "Cll 45 # 20-30 Edificio La Carrera"),
        ("Carrera 0 con calle 00", "Cr 0 con calle 00"),
        ("Calle Calle 0", "Cll Calle 0"),
        ("Edificio Carrera, Calle 0", "Edificio Carrera, Calle 0"),
        ("Avenida 0 con Cll 00", "Avenida 0 con Cll 00"),
    ],
)
def test_only_the_initial_street_type_changes(address: str, expected: str) -> None:
    """TC-003-16: a street type in any other position is preserved."""
    assert normalize_address(address) == expected


def test_remaining_information_is_preserved() -> None:
    """TC-003-15: the other words, symbols and letter case do not change."""
    assert normalize_address("Calle 0A Bis # 0-00 SUR, Ñandú") == "Cll 0A Bis # 0-00 SUR, Ñandú"
