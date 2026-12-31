from contextlib import asynccontextmanager
 
from fastapi import FastAPI, Request
 
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
 
from medha import models
from medha.database import Base, engine
 
from medha.routes import (
    auth,
    users,
    courses,
    subtopics,
    documents,
    initial_quiz,
    assessment,
    chat,
    practice,
)
 
 
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["60/minute"],
    storage_uri="memory://",
)

 
@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(
    title="MEDHA - AI Learning Assistant",
    description="AI-supported adaptive learning platform",
    version="1.0.0",
    lifespan=lifespan,
)
 
 
app.state.limiter = limiter
 
app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler,
)
app.add_middleware(
    SlowAPIMiddleware,
)
 
 
app.include_router(
    auth.router,
    prefix="/auth",
    tags=["Authentication"],
)
 
app.include_router(
    users.router,
    prefix="/users",
    tags=["Users"],
)

app.include_router(
    courses.router,
    prefix="/courses",
    tags=["Courses"],
)
 
app.include_router(
    subtopics.router,
    tags=["Subtopics"],
)
 
app.include_router(
    documents.router,
    tags=["Documents"],
)
 
app.include_router(
    initial_quiz.router,
    tags=["Initial Quiz"],
)
 
app.include_router(
    assessment.router,
    tags=["Learner Assessment"],
)
 
app.include_router(
    chat.router,
    tags=["Course RAG Chat"],
)
 
app.include_router(
    practice.router,
    tags=["Adaptive Practice"],
)
 
 
@app.get("/")
def home(request: Request) -> dict[str, str]:
    return {
        "message": "MEDHA API is running"
    }