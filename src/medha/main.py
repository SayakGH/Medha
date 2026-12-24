from contextlib import asynccontextmanager

from fastapi import FastAPI

from medha import models  # noqa: F401
from medha.database import Base, engine
from medha.routes import auth, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Authentication and Authorization API",
    description="JWT Authentication with RBAC",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(users.router, prefix="/users", tags=["Users"])


@app.get("/")
def home() -> dict[str, str]:
    return {"message": "Authentication API is running"}
