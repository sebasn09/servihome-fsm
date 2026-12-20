"""Address normalization."""

# Other street types are not normalized yet (OQ-10).
STREET_TYPES = {"calle": "Cll", "cll": "Cll", "carrera": "Cr", "cr": "Cr"}


def normalize_address(address: str) -> str:
    """Unify the spaces and the initial street type. The rest of the address does not change."""
    words = address.split()
    if words:
        words[0] = STREET_TYPES.get(words[0].lower(), words[0])
    return " ".join(words)
