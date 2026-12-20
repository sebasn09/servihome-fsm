"""Field types shared by the schemas and endpoints."""

from typing import Annotated

from pydantic import AfterValidator, Field, StringConstraints

RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
TrimmedText = Annotated[str, StringConstraints(strip_whitespace=True)]
# Empty text becomes null, so that a missing value is always stored in the same way.
OptionalText = Annotated[TrimmedText | None, AfterValidator(lambda value: value or None)]

# SQLite integers have 64 bits. A value outside this range causes an internal error.
RecordId = Annotated[int, Field(ge=-(2**63), le=2**63 - 1)]
