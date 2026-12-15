from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.academic import Subject, Teacher
from app.models.user import User
from app.schemas.academic import (
    SubjectCreate, SubjectResponse, SubjectUpdate,
    TeacherCreate, TeacherResponse, TeacherUpdate,
)

router = APIRouter(prefix="/users/me", tags=["academic"])


def _owned(db, model, item_id, user):
    item = db.scalar(select(model).where(model.id == item_id, model.user_id == user.id).with_for_update())
    if item is None:
        raise HTTPException(404, "Record not found")
    return item


def _teachers(db: Session, user: User, ids: list[str]) -> list[Teacher]:
    if not ids:
        return []
    teachers = list(db.scalars(
        select(Teacher).where(Teacher.user_id == user.id, Teacher.id.in_(ids))
        .order_by(Teacher.id).with_for_update()
    ))
    if len(teachers) != len(set(ids)):
        raise HTTPException(404, "Teacher not found")
    return teachers


@router.get("/teachers")
def list_teachers(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[TeacherResponse]:
    return list(db.scalars(select(Teacher).where(Teacher.user_id == user.id).order_by(Teacher.full_name, Teacher.id)))


@router.post("/teachers", status_code=201)
def create_teacher(
    body: TeacherCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> TeacherResponse:
    teacher = Teacher(user_id=user.id, **body.model_dump())
    db.add(teacher)
    db.commit()
    return TeacherResponse.model_validate(teacher)


@router.patch("/teachers/{teacher_id}")
def update_teacher(
    teacher_id: str, body: TeacherUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> TeacherResponse:
    teacher = _owned(db, Teacher, teacher_id, user)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(teacher, key, value)
    db.commit()
    return TeacherResponse.model_validate(teacher)


@router.delete("/teachers/{teacher_id}", status_code=204)
def delete_teacher(teacher_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, Teacher, teacher_id, user))
    db.commit()


@router.get("/subjects")
def list_subjects(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[SubjectResponse]:
    query = select(Subject).where(Subject.user_id == user.id).options(selectinload(Subject.teachers))
    return list(db.scalars(query.order_by(Subject.name, Subject.id)))


@router.post("/subjects", status_code=201)
def create_subject(
    body: SubjectCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> SubjectResponse:
    subject = Subject(user_id=user.id, name=body.name, teachers=_teachers(db, user, body.teacher_ids))
    db.add(subject)
    db.commit()
    return SubjectResponse.model_validate(subject)


@router.patch("/subjects/{subject_id}")
def update_subject(
    subject_id: str, body: SubjectUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> SubjectResponse:
    subject = _owned(db, Subject, subject_id, user)
    if body.teacher_ids is not None:
        subject.teachers = _teachers(db, user, body.teacher_ids)
    if body.name is not None:
        subject.name = body.name
    db.commit()
    return SubjectResponse.model_validate(subject)


@router.delete("/subjects/{subject_id}", status_code=204)
def delete_subject(subject_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, Subject, subject_id, user))
    db.commit()
