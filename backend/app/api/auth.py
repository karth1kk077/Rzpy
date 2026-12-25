from secrets import compare_digest
from typing import Literal

from fastapi import Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

Role = Literal["viewer", "operator"]
bearer = HTTPBearer(auto_error=False)


def authorize(
    request: Request,
    response: Response,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> Role:
    role = None
    if credentials:
        supplied = credentials.credentials.encode("utf-8")
        for candidate_role, token in (
            ("viewer", settings.API_VIEWER_TOKEN),
            ("operator", settings.API_OPERATOR_TOKEN),
        ):
            if token is not None and compare_digest(supplied, token.get_secret_value().encode("ascii")):
                role = candidate_role

    if role is None:
        raise HTTPException(
            status_code=401,
            detail="A valid API access token is required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if role != "operator" and request.method not in {"GET", "HEAD", "OPTIONS"}:
        raise HTTPException(status_code=403, detail="This action requires an operator token")

    response.headers["Cache-Control"] = "no-store"
    return role
