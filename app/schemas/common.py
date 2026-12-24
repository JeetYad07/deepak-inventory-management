from typing import Annotated, Any, Optional
from pydantic import BeforeValidator, Field


def _blank_to_none(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip() or None
    return value


# Left out or blank: the server generates the next number
DocumentNumber = Annotated[
    Optional[Annotated[str, Field(max_length=100)]],
    BeforeValidator(_blank_to_none),
    Field(description="Leave out to have the next number generated."),
]
