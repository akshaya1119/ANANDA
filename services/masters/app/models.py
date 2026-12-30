from sqlalchemy import Boolean, Column, ForeignKey, Integer, Unicode, UniqueConstraint

from app.database import Base


class Course(Base):
    __tablename__ = "courses"

    id = Column(Integer, primary_key=True)
    code = Column(Unicode(50), unique=True, nullable=False)
    name = Column(Unicode(200), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)


class Semester(Base):
    __tablename__ = "semesters"
    __table_args__ = (UniqueConstraint("course_id", "number", name="uq_semester_course_number"),)

    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    number = Column(Integer, nullable=False)
    name = Column(Unicode(100), nullable=False)


class Subject(Base):
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True)
    code = Column(Unicode(50), unique=True, nullable=False)
    name = Column(Unicode(200), nullable=False)


class Paper(Base):
    __tablename__ = "papers"

    id = Column(Integer, primary_key=True)
    semester_id = Column(Integer, ForeignKey("semesters.id"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False)
    paper_code = Column(Unicode(50), unique=True, nullable=False)
    max_marks = Column(Integer, nullable=False)
    pass_marks = Column(Integer, nullable=False)
    credits = Column(Integer, nullable=False)


class College(Base):
    __tablename__ = "colleges"

    id = Column(Integer, primary_key=True)
    code = Column(Unicode(50), unique=True, nullable=False)
    name = Column(Unicode(200), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)


class ExamCentre(Base):
    __tablename__ = "exam_centres"

    id = Column(Integer, primary_key=True)
    code = Column(Unicode(50), unique=True, nullable=False)
    name = Column(Unicode(200), nullable=False)
    college_id = Column(Integer, ForeignKey("colleges.id"), nullable=True)


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True)
    code = Column(Unicode(50), unique=True, nullable=False)
    name = Column(Unicode(200), nullable=False)
