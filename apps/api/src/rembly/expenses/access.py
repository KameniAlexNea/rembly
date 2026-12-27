from beanie import PydanticObjectId

from rembly.auth.dependencies import Authenticated


def require_org_id(context: Authenticated) -> PydanticObjectId:
    if context.organization.id is None:
        raise RuntimeError("persisted organization is required")
    return context.organization.id


def require_user_id(context: Authenticated) -> PydanticObjectId:
    if context.user.id is None:
        raise RuntimeError("persisted user is required")
    return context.user.id
