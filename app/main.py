from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from routes import main_ops, auth
from exceptions import (
    TokenExpiredError,
    RateLimitExceededError,
    AuthError,
    ServiceUnavailableError,
    BadRequestError,
)
from rate_limit import RateLimitMiddleware
import logging
import uvicorn

app = FastAPI(title='HumAIne Central Repository')

# Global exception handlers for consistent API error responses
@app.exception_handler(TokenExpiredError)
async def token_expired_handler(request, exc: TokenExpiredError):
    return JSONResponse(
        status_code=401,
        content={"detail": exc.message},
    )

@app.exception_handler(RateLimitExceededError)
async def rate_limit_exceeded_handler(request, exc: RateLimitExceededError):
    return JSONResponse(
        status_code=429,
        content={"detail": exc.message},
    )

@app.exception_handler(AuthError)
async def auth_error_handler(request, exc: AuthError):
    return JSONResponse(
        status_code=401,
        content={"detail": exc.message},
    )

@app.exception_handler(ServiceUnavailableError)
async def service_unavailable_handler(request, exc: ServiceUnavailableError):
    return JSONResponse(
        status_code=503,
        content={"detail": exc.message},
    )

@app.exception_handler(BadRequestError)
async def bad_request_handler(request, exc: BadRequestError):
    return JSONResponse(
        status_code=400,
        content={"detail": exc.message},
    )

# CORS configuration
origins = [
    "http://localhost:3000",
]

# Rate limit runs after CORS; only POST /auth/auth is limited (20/min per IP).
app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def read_root():
    return {
        "message": "Welcome to the HumAIne Central Repository API. Visit /docs for API documentation."
    }

# Register Routes
app.include_router(auth.router, prefix="/auth", tags=["Authenticate with Keycloak"])
app.include_router(main_ops.router, prefix="/main_ops", tags=["Main MinIO Operations API"])

# Optional: entrypoint for running with `python main.py`
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
