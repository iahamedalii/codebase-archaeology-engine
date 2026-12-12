from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class Identity:
    """What a verified access token proves. Built only by ``TokenVerifier``."""

    subject: UUID  # the identity provider's stable user id (the token's "sub")
    provider: str  # "google" or "github"
    email: str | None
    display_name: str | None  # chosen by the user at the provider: display only, never trusted
