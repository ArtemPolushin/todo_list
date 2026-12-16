from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Credentials for authentication."""

    login: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=1, max_length=128)


class TokenPair(BaseModel):
    """Access and refresh tokens returned after authentication."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    """Payload containing a refresh token."""

    refresh_token: str


class AccessTokenResponse(BaseModel):
    """Response containing a new access token."""

    access_token: str
    token_type: str = "bearer"
