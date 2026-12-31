from pydantic import BaseModel, Field


class SubtopicPublishingStatus(BaseModel):
    subtopic_id: int
    title: str

    document_count: int
    question_count: int

    is_ready: bool
    issues: list[str] = Field(default_factory=list)


class CoursePublishingStatus(BaseModel):
    course_id: int
    course_title: str

    is_published: bool
    can_publish: bool

    total_subtopics: int
    total_documents: int
    total_questions: int

    subtopics: list[SubtopicPublishingStatus] = Field(
        default_factory=list
    )

    issues: list[str] = Field(default_factory=list)