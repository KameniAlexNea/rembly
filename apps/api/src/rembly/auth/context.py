from dataclasses import dataclass

from rembly.models.organization import Organization
from rembly.models.user import User


@dataclass(frozen=True, slots=True)
class AuthContext:
    organization: Organization
    user: User
