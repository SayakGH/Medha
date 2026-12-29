from collections import defaultdict
from medha.models.practice import PracticeQuestion, PracticeSession
from medha.models.assessment import InitialQuizAttempt
from medha.services.assessment_service import generate_assessment_report, classify_performance
from medha.models.course import Course

def baseline(db, learner_id: int, course_id: int) -> dict[int, float | None]:
    attempt = db.query(InitialQuizAttempt).filter_by(learner_id=learner_id, course_id=course_id, status="submitted").first()
    if not attempt:
        return {}
    course = db.get(Course, course_id)
    report = generate_assessment_report(attempt, course)
    return {x.subtopic_id: x.accuracy for x in report.subtopic_performance}

def metrics(db, learner_id: int, course_id: int, session_id: str | None = None):
    base = baseline(db, learner_id, course_id)
    query = db.query(PracticeQuestion).join(PracticeSession, PracticeQuestion.session_id == PracticeSession.id).filter(
        PracticeSession.learner_id == learner_id, PracticeSession.course_id == course_id,
        PracticeQuestion.answered_at.isnot(None))
    if session_id:
        query = query.filter(PracticeSession.id == session_id)
    grouped = defaultdict(list)
    for q in query.all():
        grouped[q.subtopic_id].append(q)
    output = []
    for topic_id in sorted(set(base) | set(grouped)):
        questions = grouped[topic_id]
        attempted = len(questions)
        correct = sum(q.is_correct is True for q in questions)
        accuracy = round(correct / attempted * 100, 2) if attempted else None
        original = base.get(topic_id)
        label, _ = classify_performance(accuracy)
        output.append(dict(subtopic_id=topic_id, baseline_accuracy=original,
                           practice_accuracy=accuracy,
                           improvement_percentage_points=round(accuracy - original, 2) if accuracy is not None and original is not None else None,
                           attempted=attempted, correct=correct, classification=label))
    return output
