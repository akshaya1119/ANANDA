import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Course, Paper, Semester, Subject


def test_paper_code_uniqueness_enforced(db_session):
    course = Course(code="BSC-CS", name="B.Sc. Computer Science")
    db_session.add(course)
    db_session.flush()
    sem = Semester(course_id=course.id, number=1, name="Sem I")
    subj = Subject(code="305", name="Data Structures")
    db_session.add_all([sem, subj])
    db_session.flush()
    db_session.add(
        Paper(
            semester_id=sem.id,
            subject_id=subj.id,
            paper_code="230503",
            max_marks=100,
            pass_marks=40,
            credits=4,
        )
    )
    db_session.commit()
    db_session.add(
        Paper(
            semester_id=sem.id,
            subject_id=subj.id,
            paper_code="230503",
            max_marks=100,
            pass_marks=40,
            credits=4,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
