from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from medha.database import get_db
from medha.middlewares.dependencies import get_current_user
from medha.models import User
from medha.models.course import Course
from medha.models.subtopic import Subtopic
from medha.models.practice import PracticeSession, PracticeQuestion
from medha.schemas.practice import TopicsRequest, AnswerRequest, PracticeStart, QuestionPublic, AnswerResult, PracticeReport
from medha.services.progress_service import baseline, metrics
from medha.services.difficulty_service import next_difficulty
from medha.workflow.practice_workflow.graph import practice_graph

router = APIRouter(tags=["Adaptive Practice"])

def learner(user):
    if user.role != "learner":
        raise HTTPException(403, "Learner access required")

def course_or_404(db, course_id):
    course = db.query(Course).filter(Course.id == course_id, Course.is_published.is_(True)).first()
    if course is None:
        raise HTTPException(404, "Published course not found")
    return course

def session_or_404(db, session_id, user):
    session = db.query(PracticeSession).filter_by(id=session_id, learner_id=user.id).first()
    if session is None:
        raise HTTPException(404, "Practice session not found")
    return session

def valid_topics(db, course_id, ids):
    ids = list(dict.fromkeys(ids))
    found = db.query(Subtopic).filter(Subtopic.course_id == course_id, Subtopic.id.in_(ids)).count()
    if found != len(ids):
        raise HTTPException(422, "All topics must belong to this course")
    return ids

@router.get("/courses/{course_id}/practice/recommendations")
def recommendations(course_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    learner(user)
    course_or_404(db, course_id)
    original = baseline(db, user.id, course_id)
    if not original:
        raise HTTPException(409, "Complete the initial assessment first")
    current = {x["subtopic_id"]: x for x in metrics(db, user.id, course_id)}
    suggested = [topic for topic, accuracy in original.items()
                 if (current.get(topic, {}).get("practice_accuracy") if current.get(topic, {}).get("practice_accuracy") is not None else accuracy) is None
                 or (current.get(topic, {}).get("practice_accuracy") if current.get(topic, {}).get("practice_accuracy") is not None else accuracy) < 80]
    return {"course_id": course_id, "suggested_topic_ids": suggested, "baseline": original}

@router.post("/courses/{course_id}/practice/start", response_model=PracticeStart)
def start(course_id: int, payload: TopicsRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    learner(user)
    course_or_404(db, course_id)
    if not baseline(db, user.id, course_id):
        raise HTTPException(409, "Complete the initial assessment first")
    topics = valid_topics(db, course_id, payload.topic_ids)
    session = PracticeSession(learner_id=user.id, course_id=course_id, topic_ids=topics)
    db.add(session)
    db.commit()
    db.refresh(session)
    return PracticeStart(session_id=session.id, status=session.status, topic_ids=session.topic_ids)

@router.patch("/practice/{session_id}/topics", response_model=PracticeStart)
def update_topics(session_id: str, payload: TopicsRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    learner(user)
    session = session_or_404(db, session_id, user)
    if session.status != "active":
        raise HTTPException(409, "Session is finished")
    session.topic_ids = valid_topics(db, session.course_id, payload.topic_ids)
    db.commit()
    return PracticeStart(session_id=session.id, status=session.status, topic_ids=session.topic_ids)

@router.get("/practice/{session_id}/question", response_model=QuestionPublic)
def get_question(session_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    learner(user)
    session = session_or_404(db, session_id, user)
    if session.status != "active":
        raise HTTPException(409, "Session is finished")
    questions = db.query(PracticeQuestion).filter_by(session_id=session.id).order_by(PracticeQuestion.position).all()
    if questions and questions[-1].answered_at is None:
        q = questions[-1]
    else:
        position = len(questions) + 1
        topic_id = session.topic_ids[(position - 1) % len(session.topic_ids)]
        topic = db.get(Subtopic, topic_id)
        prior = [x.question for x in questions]
        try:
            generated = practice_graph.invoke({"topic_title": topic.title, "difficulty": session.current_difficulty,
                                               "previous_questions": prior, "generated": {}})["generated"]
        except Exception as exc:
            raise HTTPException(503, "Question generation temporarily unavailable") from exc
        q = PracticeQuestion(session_id=session.id, position=position, subtopic_id=topic_id,
                             difficulty=session.current_difficulty, question=generated["question"],
                             options={k: generated[f"option_{k.lower()}"] for k in "ABCD"},
                             correct_option=generated["correct_option"], explanation=generated["explanation"])
        db.add(q)
        db.commit()
        db.refresh(q)
    return QuestionPublic(id=q.id, position=q.position, subtopic_id=q.subtopic_id,
                          difficulty=q.difficulty, question=q.question, options=q.options)

@router.post("/practice/{session_id}/answer", response_model=AnswerResult)
def answer(session_id: str, payload: AnswerRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    learner(user)
    session = session_or_404(db, session_id, user)
    if session.status != "active":
        raise HTTPException(409, "Session is finished")
    q = db.query(PracticeQuestion).filter_by(id=payload.question_id, session_id=session.id).first()
    if q is None:
        raise HTTPException(404, "Question not found")
    if q.answered_at is not None:
        raise HTTPException(409, "Question already answered")
    latest = db.query(PracticeQuestion).filter_by(session_id=session.id).order_by(PracticeQuestion.position.desc()).first()
    if latest.id != q.id:
        raise HTTPException(409, "Answer the current question")
    correct = payload.selected_option == q.correct_option
    q.selected_option = payload.selected_option
    q.is_correct = correct
    q.answered_at = datetime.now(timezone.utc)
    session.current_difficulty = next_difficulty(q.difficulty, correct)
    db.commit()
    count = db.query(PracticeQuestion).filter(PracticeQuestion.session_id == session.id, PracticeQuestion.answered_at.isnot(None)).count()
    return AnswerResult(correct=correct, explanation=q.explanation, next_difficulty=session.current_difficulty, answered_count=count)

@router.post("/practice/{session_id}/finish", response_model=PracticeReport)
def finish(session_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    learner(user)
    session = session_or_404(db, session_id, user)
    if session.status == "active":
        session.status = "finished"
        session.finished_at = datetime.now(timezone.utc)
        db.commit()
    return report(session_id, db, user)

@router.get("/practice/{session_id}/report", response_model=PracticeReport)
def report(session_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    learner(user)
    session = session_or_404(db, session_id, user)
    questions = db.query(PracticeQuestion).filter(PracticeQuestion.session_id == session.id, PracticeQuestion.answered_at.isnot(None)).all()
    count = len(questions)
    correct = sum(q.is_correct is True for q in questions)
    return PracticeReport(session_id=session.id, status=session.status, total_answered=count,
                          correct=correct, accuracy=round(correct / count * 100, 2) if count else None,
                          topics=metrics(db, user.id, session.course_id, session.id))

@router.get("/courses/{course_id}/practice/history")
def history(course_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    learner(user)
    course_or_404(db, course_id)
    sessions = db.query(PracticeSession).filter_by(course_id=course_id, learner_id=user.id).order_by(PracticeSession.created_at.desc()).all()
    return [{"session_id": s.id, "status": s.status, "topic_ids": s.topic_ids, "created_at": s.created_at} for s in sessions]

@router.get("/courses/{course_id}/progress")
def progress(course_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    learner(user)
    course_or_404(db, course_id)
    return {"course_id": course_id, "topics": metrics(db, user.id, course_id)}
