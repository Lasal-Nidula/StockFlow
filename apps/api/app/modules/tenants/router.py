"""Business/tenants management routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from uuid import UUID

from app.core.config import Settings, get_settings
from app.modules.auth.auth_services import AuthService
from app.modules.auth.dependencies import (
    CurrentAuth,
    UnitOfWorkDep,
    enforce_origin,
    require_auth,
    require_csrf,
)
from app.modules.auth.schemas import (
    MemberResponse,
    PaginatedMembers,
    TenantResponse,
    TenantUpdateRequest,
)
from app.modules.auth.tenant_services import TenantService

router = APIRouter(
    prefix="/tenants",
    tags=["Tenants"],
    dependencies=[Depends(enforce_origin)],
)

SettingsDep = Annotated[Settings, Depends(get_settings)]


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client is not None else None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.post(
    "",
    response_model=TenantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new business tenant and assign the creator as owner",
)
async def create_tenant(
    payload: dict,
    request: Request,
    response: Response,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> TenantResponse:
    service = AuthService(unit.session, settings)
    # Extract fields from payload, falling back to defaults
    name = payload.get("name", "My Business")
    business_type = payload.get("business_type")
    contact_phone = payload.get("contact_phone")
    business_address = payload.get("business_address", {})
    website = payload.get("website")
    
    issued = await service.register(
        {
            "email": "",  # will be set by the actual user
            "password": "",  # will be set by the actual user
            "display_name": name,
            "tenant_name": name,
        },
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    set_session_cookies(
        response,
        settings,
        session_token=issued.session_token,
        csrf_token=issued.csrf_token,
    )
    return await service.session_view(issued.context)


@router.get(
    "",
    response_model=PaginatedMembers,
    summary="List all tenants the authenticated user belongs to",
)
async def list_tenants(
    auth: CurrentAuth,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
    offset: int = 0,
    limit: int = 50,
) -> PaginatedMembers:
    service = AuthService(unit.session, settings)
    return await service.list_members(auth, offset=offset, limit=limit)


@router.get(
    "/{tenant_id}",
    response_model=TenantResponse,
    summary="View business details",
)
async def get_tenant(
    tenant_id: UUID,
    auth: CurrentAuth,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> TenantResponse:
    service = AuthService(unit.session, settings)
    tenant = await service.get_tenant(tenant_id)
    return tenant


@router.patch(
    "/{tenant_id}",
    response_model=TenantResponse,
    summary="Update business information",
)
async def update_tenant(
    tenant_id: UUID,
    payload: TenantUpdateRequest,
    request: Request,
    auth: CurrentAuth,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> TenantResponse:
    service = AuthService(unit.session, settings)
    return await service.update_tenant(
        auth,
        name=payload.name,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.get(
    "/{tenant_id}/members",
    response_model=PaginatedMembers,
    summary="List members of a business",
)
async def list_tenant_members(
    tenant_id: UUID,
    auth: CurrentAuth,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
    offset: int = 0,
    limit: int = 50,
) -> PaginatedMembers:
    service = AuthService(unit.session, settings)
    # Use the authenticated user's membership from the auth context
    membership = auth.membership
    # Check that the user has access to this tenant
    if membership.tenant_id != tenant_id:
        from app.core.exceptions import ForbiddenError
        raise ForbiddenError(
            "The requested tenant is not your active tenant.",
            code="tenant_mismatch",
        )
    return await service.list_members(auth, offset=offset, limit=limit)


@router.post(
    "/{tenant_id}/invitations",
    status_code=status.HTTP_201_CREATED,
    summary="Invite an employee to the business",
)
async def invite_member(
    tenant_id: UUID,
    payload: dict,
    request: Request,
    auth: CurrentAuth,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> dict:
    service = AuthService(unit.session, settings)
    from app.modules.auth.enums import Role
    result = await service.invite(
        auth,
        email=payload.get("email", ""),
        role=Role(payload.get("role", "manager")),
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return result


@router.post(
    "/invitations/{invitation_id}/accept",
    response_model=None,
    summary="Accept a tenant invitation",
)
async def accept_invitation(
    invitation_id: str,
    request: Request,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> dict:
    from app.modules.auth.schemas import InvitationAcceptRequest
    service = AuthService(unit.session, settings)
    issued = await service.accept_invitation(
        InvitationAcceptRequest(token=invitation_id),
        current=unit.auth,
        ip_address=None,
        user_agent=None,
    )
    return {"session_token": issued.session_token, "csrf_token": issued.csrf_token}


@router.post(
    "/invitations/{invitation_id}/reject",
    summary="Reject a tenant invitation",
)
async def reject_invitation(
    invitation_id: str,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> dict:
    from app.modules.auth.schemas import InvitationAcceptRequest
    service = AuthService(unit.session, settings)
    await service.reject_invitation(
        InvitationAcceptRequest(token=invitation_id),
        current=unit.auth,
        ip_address=None,
        user_agent=None,
    )
    return {"detail": "Invitation rejected"}


@router.delete(
    "/{tenant_id}/members/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a member from the business",
)
async def remove_member(
    tenant_id: UUID,
    user_id: UUID,
    request: Request,
    auth: CurrentAuth,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> None:
    service = AuthService(unit.session, settings)
    return await service.remove_member(
        auth,
        membership_id=user_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )