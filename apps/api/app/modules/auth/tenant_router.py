"""Tenant administration routes."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status

from app.core.config import Settings, get_settings
from app.modules.auth.dependencies import (
    TenantAuth,
    UnitOfWorkDep,
    enforce_origin,
    ensure_tenant_match,
    require_csrf,
)
from app.modules.auth.schemas import (
    InvitationCreateRequest,
    InvitationResponse,
    MemberResponse,
    MemberRoleUpdateRequest,
    PaginatedAuditEvents,
    PaginatedMembers,
    TenantResponse,
    TenantUpdateRequest,
)
from app.modules.auth.tenant_services import TenantService
from app.utils.pagination import PageParams, get_page_params

router = APIRouter(
    prefix="/tenants",
    tags=["Tenants"],
    dependencies=[Depends(enforce_origin)],
)

SettingsDep = Annotated[Settings, Depends(get_settings)]
PageDep = Annotated[PageParams, Depends(get_page_params)]


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client is not None else None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.get(
    "/{tenant_id}/members",
    response_model=PaginatedMembers,
    summary="List tenant members",
)
async def list_members(
    tenant_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    settings: SettingsDep,
) -> PaginatedMembers:
    ensure_tenant_match(auth, tenant_id)
    return await TenantService(unit.session, settings).list_members(
        auth,
        offset=page.offset,
        limit=page.limit,
    )


@router.post(
    "/{tenant_id}/invitations",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Invite a member to the tenant",
)
async def invite_member(
    tenant_id: UUID,
    payload: InvitationCreateRequest,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    settings: SettingsDep,
) -> InvitationResponse:
    ensure_tenant_match(auth, tenant_id)
    return await TenantService(unit.session, settings).invite(
        auth,
        email=payload.email,
        role=payload.role,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.patch(
    "/{tenant_id}/members/{membership_id}",
    response_model=MemberResponse,
    dependencies=[Depends(require_csrf)],
    summary="Change a member role",
)
async def update_member_role(
    tenant_id: UUID,
    membership_id: UUID,
    payload: MemberRoleUpdateRequest,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    settings: SettingsDep,
) -> MemberResponse:
    ensure_tenant_match(auth, tenant_id)
    return await TenantService(unit.session, settings).update_role(
        auth,
        membership_id=membership_id,
        role=payload.role,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.delete(
    "/{tenant_id}/members/{membership_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Remove a member",
)
async def remove_member(
    tenant_id: UUID,
    membership_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    settings: SettingsDep,
) -> None:
    ensure_tenant_match(auth, tenant_id)
    await TenantService(unit.session, settings).remove_member(
        auth,
        membership_id=membership_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.post(
    "/{tenant_id}/ownership",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Transfer tenant ownership",
)
async def transfer_ownership(
    tenant_id: UUID,
    membership_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    settings: SettingsDep,
) -> None:
    ensure_tenant_match(auth, tenant_id)
    await TenantService(unit.session, settings).transfer_ownership(
        auth,
        membership_id=membership_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.get(
    "/{tenant_id}/audit-events",
    response_model=PaginatedAuditEvents,
    summary="List tenant audit events",
)
async def list_audit_events(
    tenant_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    settings: SettingsDep,
) -> PaginatedAuditEvents:
    ensure_tenant_match(auth, tenant_id)
    return await TenantService(unit.session, settings).list_audit_events(
        auth,
        offset=page.offset,
        limit=page.limit,
    )


@router.patch(
    "/{tenant_id}",
    response_model=TenantResponse,
    dependencies=[Depends(require_csrf)],
    summary="Update tenant details",
)
async def update_tenant(
    tenant_id: UUID,
    payload: TenantUpdateRequest,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    settings: SettingsDep,
) -> TenantResponse:
    ensure_tenant_match(auth, tenant_id)
    return await TenantService(unit.session, settings).update_tenant(
        auth,
        name=payload.name,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.delete(
    "/{tenant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Request tenant deletion",
)
async def request_deletion(
    tenant_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    settings: SettingsDep,
) -> None:
    ensure_tenant_match(auth, tenant_id)
    await TenantService(unit.session, settings).request_deletion(
        auth,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
