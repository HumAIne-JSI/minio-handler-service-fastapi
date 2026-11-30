# routes/auth.py
from fastapi import APIRouter, Form
from services.keycloak import get_keycloak_token

router = APIRouter()

@router.post("/auth")
async def login(username: str = Form(...), password: str = Form(...)):
    """
    Authenticates the user with Keycloak and returns an access token.
    The token is then used as a bearer token for subsequent API calls.
    """
    token = get_keycloak_token(username, password)
    return {"access_token": token, "token_type": "bearer"}
