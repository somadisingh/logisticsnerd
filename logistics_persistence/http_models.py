"""Shared strict input primitives for authenticated HTTP adapters."""
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictInt

# Every id, quantity and price column is PostgreSQL bigint. A larger value
# can never match a row or be stored, so reject it as invalid input instead
# of letting the driver fail the whole request as backend-unavailable.
MAX_BIGINT = 2**63 - 1

PositiveInt = Annotated[StrictInt, Field(gt=0, le=MAX_BIGINT)]
PositivePathInt = Annotated[int, Field(gt=0, le=MAX_BIGINT)]
NonNegativeInt = Annotated[StrictInt, Field(ge=0, le=MAX_BIGINT)]
RequestKey = Annotated[str, Field(min_length=1, max_length=200, pattern=r"^\S+$")]
Currency = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Command(Input):
    idempotency_key: RequestKey
