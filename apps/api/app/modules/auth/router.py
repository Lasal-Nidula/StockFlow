"""Authentication routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.config import Settings, get_settings
from app.modules.auth.auth_services import AuthService
from app.modules.auth.cookies import (
    clear_session_cookies,
    set_session_cookies,
)
from app.modules.auth.dependencies import (
    CurrentAuth,
    UnitOfWorkDep,
    enforce_origin,
    require_auth,
    require_csrf,
)
from app.modules.auth.schemas import (
    EmailVerifyRequest,
    InvitationAcceptRequest,
    LoginRequest,
    MessageResponse,
    PasswordChangeRequest,
    PasswordForgotRequest,
    PasswordResetRequest,
    RegisterRequest,
    SessionResponse,
    SwitchTenantRequest,
)

router = APIRouter(
    prefix="/auth",
    tags=["Auth"],
    dependencies=[Depends(enforce_origin)],
)

SettingsDep = Annotated[Settings, Depends(get_settings)]


def _client_ip(request: Request) -> str | None:
    if request.client is None:
        return None
    host = request.client.host
    # TestClient sets host to 'testclient'; real clients have IP addresses
    if host == "testclient":
        return None
    return host


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.post(
    "/register",
    response_model=SessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a user, tenant, and owner membership",
)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> SessionResponse:
    service = AuthService(unit.session, settings)
    issued = await service.register(
        payload,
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


@router.post(
    "/login",
    response_model=SessionResponse,
    summary="Authenticate with email and password",
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> SessionResponse:
    service = AuthService(unit.session, settings)
    issued = await service.login(
        payload,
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


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Revoke the current session",
)
async def logout(
    request: Request,
    response: Response,
    unit: UnitOfWorkDep,
    auth: CurrentAuth,
    settings: SettingsDep,
) -> None:
    await AuthService(unit.session, settings).logout(
        auth,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    clear_session_cookies(response, settings)


@router.get(
    "/session",
    response_model=SessionResponse,
    dependencies=[Depends(require_auth)],
    summary="Return the current session",
)
async def read_session(
    unit: UnitOfWorkDep,
    auth: CurrentAuth,
    settings: SettingsDep,
) -> SessionResponse:
    return await AuthService(unit.session, settings).session_view(auth)


@router.post(
    "/session/tenant",
    response_model=SessionResponse,
    dependencies=[Depends(require_csrf)],
    summary="Switch the active tenant",
)
async def switch_tenant(
    payload: SwitchTenantRequest,
    request: Request,
    unit: UnitOfWorkDep,
    auth: CurrentAuth,
    settings: SettingsDep,
) -> SessionResponse:
    return await AuthService(unit.session, settings).switch_tenant(
        auth,
        payload.tenant_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.post(
    "/password/change",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Change the current password",
)
async def change_password(
    payload: PasswordChangeRequest,
    request: Request,
    unit: UnitOfWorkDep,
    auth: CurrentAuth,
    settings: SettingsDep,
) -> None:
    await AuthService(unit.session, settings).change_password(
        auth,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.post(
    "/password/forgot",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Request a password reset link",
)
async def forgot_password(
    payload: PasswordForgotRequest,
    request: Request,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> MessageResponse:
    await AuthService(unit.session, settings).forgot_password(
        payload.email,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return MessageResponse(
        message="If an account exists for that email, a reset link has been sent."
    )


@router.post(
    "/password/reset",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Consume a password reset token",
)
async def reset_password(
    payload: PasswordResetRequest,
    request: Request,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> None:
    await AuthService(unit.session, settings).reset_password(
        payload.token,
        payload.new_password,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.post(
    "/email/verify",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Verify an email address",
)
async def verify_email(
    payload: EmailVerifyRequest,
    request: Request,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> None:
    await AuthService(unit.session, settings).verify_email(
        payload.token,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.post(
    "/invitations/accept",
    response_model=SessionResponse,
    summary="Accept a tenant invitation",
)
async def accept_invitation(
    payload: InvitationAcceptRequest,
    request: Request,
    response: Response,
    unit: UnitOfWorkDep,
    settings: SettingsDep,
) -> SessionResponse:
    service = AuthService(unit.session, settings)
    issued = await service.accept_invitation(
        payload,
        current=unit.auth,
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
