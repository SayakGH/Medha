import os

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_medha.db")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-at-least-32-bytes")
os.environ.setdefault("REDIS_HOSTNAME", "localhost")
os.environ.setdefault("REDIS_ACCESS_KEY", "test-redis-key")

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from medha import models
from medha.config import settings
from medha.database import Base, get_db
from medha.main import app
from medha.models.user import User
from medha.security.password import hash_password


@pytest.fixture(autouse=True)
def isolated_redis(monkeypatch):
    values = {}
    monkeypatch.setattr(Redis, "get", lambda self, key: values.get(key))
    monkeypatch.setattr(Redis, "set", lambda self, key, value, **kwargs: values.__setitem__(key, value))


@pytest.fixture(autouse=True)
def isolated_upload_dir(tmp_path, monkeypatch):
    upload_dir = tmp_path / "uploads"
    chroma_dir = tmp_path / "chroma_db"
    checkpoint_db = tmp_path / "chat_checkpoints.db"
    monkeypatch.setattr(settings, "UPLOAD_DIR", upload_dir)
    monkeypatch.setattr(settings, "CHROMA_PERSIST_DIR", chroma_dir)
    monkeypatch.setattr(settings, "CHAT_CHECKPOINT_DB_PATH", checkpoint_db)
    return upload_dir


@pytest.fixture(autouse=True)
def fake_embeddings(monkeypatch):
    from langchain_core.embeddings import Embeddings

    class DeterministicFakeEmbeddings(Embeddings):
        def _embed(self, text: str) -> list[float]:
            vec = [0.0] * 16
            for idx, ch in enumerate(text.encode("utf-8")):
                vec[idx % 16] += float(ch)
            norm = sum(v * v for v in vec) ** 0.5 or 1.0
            return [v / norm for v in vec]

        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            return [self._embed(t) for t in texts]

        def embed_query(self, text: str) -> list[float]:
            return self._embed(text)

    fake = DeterministicFakeEmbeddings()
    monkeypatch.setattr(
        "medha.services.ingestion_service.get_embedding_model",
        lambda: fake,
    )
    return fake


@pytest.fixture()
def db_session(tmp_path):
    db_file = tmp_path / "test_medha.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_user(db_session):
    user = User(
        username="admin_test",
        email="admin@test.com",
        hashed_password=hash_password("AdminPass123!"),
        role="admin",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def learner_a(db_session):
    user = User(
        username="learner_a",
        email="learner_a@test.com",
        hashed_password=hash_password("LearnerPass123!"),
        role="learner",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def learner_b(db_session):
    user = User(
        username="learner_b",
        email="learner_b@test.com",
        hashed_password=hash_password("LearnerPass123!"),
        role="learner",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def login_and_get_headers(client, email, password):
    response = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_headers(client, admin_user):
    return login_and_get_headers(client, "admin@test.com", "AdminPass123!")


@pytest.fixture()
def learner_a_headers(client, learner_a):
    return login_and_get_headers(client, "learner_a@test.com", "LearnerPass123!")


@pytest.fixture()
def learner_b_headers(client, learner_b):
    return login_and_get_headers(client, "learner_b@test.com", "LearnerPass123!")


@pytest.fixture()
def draft_course(client, admin_headers):
    response = client.post(
        "/courses/",
        json={"title": "AI Engineering", "description": "Core AI concepts"},
        headers=admin_headers,
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture()
def subtopic(client, admin_headers, draft_course):
    response = client.post(
        f"/courses/{draft_course['id']}/subtopics",
        json={
            "title": "Prompt Engineering",
            "description": "Designing effective prompts",
            "sequence_order": 1,
        },
        headers=admin_headers,
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture()
def sample_pdf_bytes():
    return b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"


@pytest.fixture()
def sample_question_payload():
    return {
        "question": "What does LLM stand for?",
        "option_a": "Large Language Model",
        "option_b": "Linear Logic Machine",
        "option_c": "Local Learning Module",
        "option_d": "Layered Language Memory",
        "correct_option": "A",
        "explanation": "LLM stands for Large Language Model.",
        "difficulty": "easy",
    }
