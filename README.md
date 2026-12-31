# MEDHA | AI-Supported Learning Assistant

MEDHA is an AI-supported learning platform being developed with **FastAPI**, **SQLAlchemy**, and **SQLite**. It supports two roles: **admin**, who prepares course content and diagnostic quizzes, and **learner**, who studies courses and will receive personalized assessment and practice support.

## Features implemented

### 1. Authentication and authorization
- User signup and login.
- JWT access tokens and refresh-token rotation.
- Role-based access control (RBAC) for `admin` and `learner`.
- Protected endpoints using existing authentication dependencies such as `get_current_user` and `require_admin`.

### 2. Course management
- Admin creates and updates courses.
- Authenticated users can retrieve course listings and details, subject to publication visibility.
- New courses default to draft (`is_published = false`).
- Learners cannot access draft courses.

### 3. Subtopic management
- Admin creates and updates subtopics within courses.
- Subtopics have a title, description, and `sequence_order`.
- One course can contain many subtopics.
- Learners can view subtopics only for published courses.

### 4. Document management
- Admin uploads PDF, DOCX, and TXT course notes to individual subtopics.
- Files are stored locally under `uploads/<subtopic_id>/` with unique generated filenames.
- Document metadata is stored in SQLite.
- Authenticated users can list and download permitted documents.
- Admin can delete documents.
- The implementation includes extension/MIME checks and a 10 MB file-size limit. These checks are not a replacement for deeper file-content and malware validation.

### 5. Initial quiz question management
- Admin creates MCQs individually or in bulk JSON requests.
- Each question belongs to a subtopic and contains four options, one correct option, an optional explanation, and a difficulty label.
- Admin can list, update, and delete questions.
- A course's initial quiz is assembled from questions across its subtopics; no separate quiz table is currently required.
- Learner-facing quiz responses omit correct answers and explanations.
- The learner quiz retrieval endpoint requires a published course.

## API reference

The following endpoints were implemented through Steps 1–4. All paths are relative to the API host.

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/auth/login` | Public | Authenticate and receive tokens |
| POST | `/courses/` | Admin | Create course |
| GET | `/courses/` | Authenticated | List visible courses |
| GET | `/courses/{course_id}` | Authenticated | Get course |
| PATCH | `/courses/{course_id}` | Admin | Update course |
| POST | `/courses/{course_id}/subtopics` | Admin | Create subtopic |
| GET | `/courses/{course_id}/subtopics` | Authenticated | List visible subtopics |
| GET | `/subtopics/{subtopic_id}` | Authenticated | Get subtopic |
| PATCH | `/subtopics/{subtopic_id}` | Admin | Update subtopic |
| POST | `/subtopics/{subtopic_id}/documents` | Admin | Upload notes |
| GET | `/subtopics/{subtopic_id}/documents` | Authenticated | List notes |
| GET | `/documents/{document_id}/download` | Authenticated | Download notes |
| DELETE | `/documents/{document_id}` | Admin | Delete notes |
| POST | `/subtopics/{subtopic_id}/questions` | Admin | Create one MCQ |
| POST | `/subtopics/{subtopic_id}/questions/bulk` | Admin | Create multiple MCQs |
| GET | `/subtopics/{subtopic_id}/questions` | Admin | List questions with answers |
| PATCH | `/questions/{question_id}` | Admin | Edit MCQ |
| DELETE | `/questions/{question_id}` | Admin | Delete MCQ |
| GET | `/courses/{course_id}/initial-quiz` | Learner | Retrieve quiz without answers |

Other authentication/user endpoints are defined by the existing auth and user routers; consult `/docs` for their exact paths and schemas.

## Data model

- **User:** Account identity and role.
- **RefreshToken:** Refresh-token persistence and rotation.
- **Course:** Title, description, creator, publication flag, creation time.
- **Subtopic:** Parent course, title, description, display order.
- **Document:** Parent subtopic, original filename, storage path, MIME type, uploader, upload time.
- **InitialQuizQuestion:** Parent subtopic, question, four options, correct option, explanation, difficulty.

Relationships: `Course -> Subtopic -> Document` and `Course -> Subtopic -> InitialQuizQuestion`.

## Project structure

Illustrative layout based on the implemented modules (check actual filenames in your repository):

```text
medha/
├── pyproject.toml
├── .env                  # local secrets; do not commit
├── uploads/              # local course documents; do not commit
└── src/
    └── medha/
        ├── main.py
        ├── models/
        │   ├── user.py
        │   ├── refresh_token.py
        │   ├── course.py
        │   ├── subtopic.py
        │   ├── document.py
        │   └── initial_quiz.py
        ├── schemas/
        │   ├── course.py
        │   ├── subtopic.py
        │   ├── document.py
        │   └── initial_quiz.py
        ├── routes/
        │   ├── auth.py
        │   ├── users.py
        │   ├── courses.py
        │   ├── subtopics.py
        │   ├── documents.py
        │   └── initial_quiz.py
        ├── services/
        │   └── document_service.py
        └── middlewares/
            └── dependencies.py
```

## Local setup (Windows PowerShell)

### Prerequisites
- Python version compatible with the project's `pyproject.toml`.
- [`uv`](https://docs.astral.sh/uv/) installed.
- SQLite (used by the configured SQLAlchemy database connection).

```powershell
# From the project root
uv sync
uv run uvicorn medha.main:app --reload
```

Open the [interactive API documentation](http://127.0.0.1:8000/docs).

Copy `.env.example` to `.env` and set the database URL, JWT secret, and provider keys you use. Runtime environment values are read in `src/medha/config/settings.py`. Use a randomly generated secret of at least 32 bytes for HS256:

```powershell
uv run python -c "import secrets; print(secrets.token_hex(32))"
```

Keep `.env`, local SQLite databases, and uploaded documents out of source control. Changing the JWT secret invalidates previously signed access tokens.

### Quick API test

1. Start the server.
2. Authenticate as an admin through `/auth/login` and authorize in Swagger UI.
3. Create a course with `POST /courses/`.
4. Add subtopics with `POST /courses/{course_id}/subtopics`.
5. Upload PDF, DOCX, or TXT notes for each subtopic.
6. Create individual or bulk MCQs for each subtopic.
7. Verify the admin can list questions and see correct answers.
8. Verify learner requests cannot modify content or access draft course materials.

Example individual question request:

```json
{
  "question": "Which keyword defines a function in Python?",
  "option_a": "function",
  "option_b": "define",
  "option_c": "def",
  "option_d": "func",
  "correct_option": "C",
  "explanation": "The def keyword defines a function.",
  "difficulty": "easy"
}
```

## Next development phases

### Step 5: Course publishing (designed, completion unconfirmed)
Planned endpoints:
- `GET /courses/{course_id}/publish-status`
- `PATCH /courses/{course_id}/publish`

Publishing validation checks that a course has subtopics, each subtopic has course notes and at least one MCQ, and questions have valid content and answers.

### Step 6: Initial assessment, immutability, and reports (planned)
- **Published-course lock:** Once published, course details, subtopics, documents, and questions cannot be changed through the API. Updates require a new course, e.g. `AI Engineering v2`.
- **One attempt per learner per course:** Enforce with a unique `(learner_id, course_id)` constraint. An unfinished attempt can be resumed; a submitted attempt cannot be retaken.
- **Question snapshots:** Preserve original question content and correct answers with each attempt.
- **Submission:** Evaluate selected MCQ options deterministically, retaining unanswered questions separately.
- **Learner report:** Learners access their own per-course report.
- **Admin reports:** Admins access all reports for a course or a specific learner's report.

Planned assessment endpoints:

| Method | Path | Access |
|---|---|---|
| POST | `/courses/{course_id}/assessment/start` | Learner |
| POST | `/courses/{course_id}/assessment/submit` | Learner |
| GET | `/courses/{course_id}/assessment/report` | Learner |
| GET | `/admin/courses/{course_id}/reports` | Admin |
| GET | `/admin/courses/{course_id}/learners/{learner_id}/report` | Admin |

**Deterministic scoring:** `accuracy = 100 × correct / attempted`; when attempted is zero, report `No attempts` instead of a percentage.

| Accuracy | Study label | Suggested action |
|---|---|---|
| < 60% | Review Needed | Revisit notes and complete a new practice set |
| 60% to < 80% | Practice Recommended | Work through targeted examples and retry |
| ≥ 80% | On Track | Continue periodic review |
| No attempts | No attempts | Complete assessment questions |

### Future AI capabilities (not yet implemented)
- Document ingestion, embeddings, and retrieval-augmented course chat; initially a simple LLM call.
- LangGraph multi-agent adaptive practice based on weak subtopics.
- Learner selection and adjustment of suggested practice topics.
- One-at-a-time AI-generated quizzes with adaptive difficulty.
- Practice sessions of at least 10 questions unless manually stopped.
- Updated weakness profiles, learner progress, and comprehensive summaries.

## Engineering notes

- `Base.metadata.create_all()` creates missing tables but does **not** migrate existing SQLite tables when columns change.
- Course publishing and quiz history require careful content immutability and access checks before production use.
- Validate uploaded file contents, not just filenames and client-supplied MIME types, before processing documents for RAG.
- Add automated tests for RBAC, publishing checks, question-answer leakage, and once-per-course assessment concurrency.

## License

No license has been specified yet.
