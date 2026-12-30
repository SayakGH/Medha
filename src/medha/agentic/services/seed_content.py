import hashlib

from sqlalchemy import select

from ...db.database import SessionLocal
from ...db.models import ApprovedContent


def seed_sample_content():
    """
    Insert one synthetic approved Pandas section.
    Avoid inserting duplicates.
    """

    course_id = "AI101"
    topic = "Pandas"
    section_id = "PD-INTRO-001"

    content = (
        "Pandas is a Python library used for data analysis. "
        "A DataFrame is a two-dimensional tabular data structure. "
        "The head() method returns the first five rows by default. "
        "The tail() method returns the last five rows by default. "
        "The read_csv() function reads CSV data into a DataFrame."
    )

    content_hash = hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()

    with SessionLocal() as db:

        existing = db.scalar(
            select(ApprovedContent).where(
                ApprovedContent.section_id == section_id
            )
        )

        if existing is not None:
            return {
                "status": "already_exists",
                "section_id": section_id
            }

        section = ApprovedContent(
            course_id=course_id,
            topic=topic,
            section_id=section_id,
            content=content,
            content_hash=content_hash,
            is_approved=True
        )

        db.add(section)
        db.commit()

        return {
            "status": "created",
            "section_id": section_id
        }


if __name__ == "__main__":
    print(seed_sample_content())