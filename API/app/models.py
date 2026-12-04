from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.database import Base


def _iso(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


class Users(Base):
    __tablename__ = "users"

    userid = Column("userid", String(128), primary_key=True)
    fullname = Column("fullname", String(255), nullable=False)
    username = Column("username", String(128), nullable=False, unique=True, index=True)
    password = Column("password", String(255), nullable=False)
    status = Column("status", Boolean, nullable=False, default=True)

    def to_dict(self) -> dict:
        return {
            "UserId": self.userid,
            "FullName": self.fullname,
            "UserName": self.username,
            "Status": self.status,
        }


class AdminLog(Base):
    __tablename__ = "adminlogs"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    adminuserid = Column("adminuserid", String(128), ForeignKey("users.userid"), nullable=True, index=True)
    adminusername = Column("adminusername", String(150), nullable=False, default="")
    studentid = Column("studentid", Integer, nullable=False)
    studentname = Column("studentname", String(255), nullable=False, default="")
    fieldname = Column("fieldname", String(120), nullable=False, default="")
    oldvalue = Column("oldvalue", Text, nullable=True)
    newvalue = Column("newvalue", Text, nullable=True)
    remarks = Column("remarks", Text, nullable=True)
    updatedat = Column("updatedat", DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    admin_user = relationship("Users")

    def to_dict(self) -> dict:
        return {
            "Id": self.id,
            "AdminUserId": self.adminuserid,
            "AdminUserName": self.adminusername,
            "StudentId": self.studentid,
            "StudentName": self.studentname,
            "FieldName": self.fieldname,
            "OldValue": self.oldvalue,
            "NewValue": self.newvalue,
            "Remarks": self.remarks,
            "UpdatedAt": _iso(self.updatedat),
        }


class BarcodeRecord(Base):
    __tablename__ = "barcodes"

    id = Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    course = Column("course", String(100), nullable=True)
    folder = Column("folder", String(150), nullable=True)
    img = Column("img", String(20), nullable=True)
    img_path = Column("img_path", Text, nullable=True)
    barcode = Column("barcode", String(50), nullable=True)
    copy_code = Column("copy_code", String(50), nullable=True)
    paper_code = Column("paper_code", String(30), nullable=True)
    rollno = Column("rollno", String(50), nullable=True)
    crby = Column("crby", String(100), nullable=True)
    crat = Column("crat", DateTime(timezone=True), nullable=True)
    reg = Column("reg", String(20), nullable=True)
    err = Column("err", String(20), nullable=True)
    chk = Column("chk", String(20), nullable=True)
    exam = Column("exam", String(50), nullable=True)
    er1 = Column("er1", String(20), nullable=True)
    er2 = Column("er2", String(20), nullable=True)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "COURSE": self.course,
            "FOLDER": self.folder,
            "IMG": self.img,
            "IMG_PATH": self.img_path,
            "BARCODE": self.barcode,
            "COPY_CODE": self.copy_code,
            "PAPER_CODE": self.paper_code,
            "ROLLNO": self.rollno,
            "CRBY": self.crby,
            "CRAT": _iso(self.crat),
            "REG": self.reg,
            "ERR": self.err,
            "CHK": self.chk,
            "EXAM": self.exam,
            "ER1": self.er1,
            "ER2": self.er2,
        }


class RegData(Base):
    __tablename__ = "regdata"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    college_id = Column("college_id", String(50), nullable=True)
    semester = Column("semester", String(30), nullable=True)
    center_id = Column("center_id", String(50), nullable=True)
    center_name = Column("center_name", Text, nullable=True)
    course_id = Column("course_id", String(50), nullable=True)
    enroll_no = Column("enroll_no", String(60), nullable=True)
    rollno = Column("rollno", String(60), nullable=True)
    name = Column("name", String(255), nullable=True)
    sub_type = Column("sub_type", String(50), nullable=True)
    sub_code = Column("sub_code", String(50), nullable=True)
    sub_name = Column("sub_name", String(255), nullable=True)
    pcode = Column("pcode", String(50), nullable=True)
    paper_code = Column("paper_code", String(50), nullable=True)
    mm = Column("mm", Integer, nullable=True)
    pm = Column("pm", Integer, nullable=True)
    barcode = Column("barcode", String(50), nullable=True)
    omr_no = Column("omr_no", String(50), nullable=True)
    omr_sr = Column("omr_sr", String(50), nullable=True)
    marks = Column("marks", String(50), nullable=True)
    status = Column("status", String(50), nullable=True)
    transfer = Column("transfer", String(50), nullable=True)
    checked = Column("checked", String(50), nullable=True)
    marks2 = Column("marks2", String(50), nullable=True)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "COLLEGE_ID": self.college_id,
            "SEMESTER": self.semester,
            "CENTER_ID": self.center_id,
            "CENTER_NAME": self.center_name,
            "COURSE_ID": self.course_id,
            "ENROLL_NO": self.enroll_no,
            "ROLLNO": self.rollno,
            "NAME": self.name,
            "SUB_TYPE": self.sub_type,
            "SUB_CODE": self.sub_code,
            "SUB_NAME": self.sub_name,
            "PCODE": self.pcode,
            "PAPER_CODE": self.paper_code,
            "MM": self.mm,
            "PM": self.pm,
            "BARCODE": self.barcode,
            "OMR_NO": self.omr_no,
            "OMR_SR": self.omr_sr,
            "MARKS": self.marks,
            "STATUS": self.status,
            "TRANSFER": self.transfer,
            "CHECKED": self.checked,
            "MARKS2": self.marks2,
        }


class CopyCoding(Base):
    __tablename__ = "copy_coding"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    paper_code = Column("paper_code", String(50), nullable=True)
    barcode = Column("barcode", String(50), nullable=True)
    bcode = Column("bcode", String(50), nullable=True)
    rollno = Column("rollno", String(60), nullable=True)
    omr_no = Column("omr_no", String(50), nullable=True)
    omr_sr = Column("omr_sr", String(50), nullable=True)
    crat = Column("crat", DateTime(timezone=True), nullable=True)
    crby = Column("crby", String(100), nullable=True)
    adm_session = Column("adm_session", String(50), nullable=True)
    cd_type = Column("cd_type", String(50), nullable=True)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "PAPER_CODE": self.paper_code,
            "BARCODE": self.barcode,
            "BCODE": self.bcode,
            "ROLLNO": self.rollno,
            "OMR_NO": self.omr_no,
            "OMR_SR": self.omr_sr,
            "CRAT": _iso(self.crat),
            "CRBY": self.crby,
            "adm_session": self.adm_session,
            "CD_TYPE": self.cd_type,
        }


class BarcodeCorrectionLog(Base):
    __tablename__ = "barcode_correction_log"

    id = Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    barcode_id = Column("barcode_id", BigInteger, nullable=False)
    barcode = Column("barcode", String(50), nullable=True)
    field_name = Column("field_name", String(60), nullable=False)
    old_value = Column("old_value", Text, nullable=True)
    new_value = Column("new_value", Text, nullable=True)
    corrected_by = Column("corrected_by", String(120), nullable=True)
    corrected_at = Column("corrected_at", DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    remarks = Column("remarks", Text, nullable=True)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "BARCODE_ID": self.barcode_id,
            "BARCODE": self.barcode,
            "FIELD_NAME": self.field_name,
            "OLD_VALUE": self.old_value,
            "NEW_VALUE": self.new_value,
            "CORRECTED_BY": self.corrected_by,
            "CORRECTED_AT": _iso(self.corrected_at),
            "REMARKS": self.remarks,
        }


class BarcodeLock(Base):
    __tablename__ = "barcode_locks"

    barcode_id = Column("barcode_id", BigInteger, primary_key=True)
    locked_by = Column("locked_by", String(100), nullable=False)
    locked_at = Column("locked_at", DateTime(timezone=True), nullable=False)
    expires_at = Column("expires_at", DateTime(timezone=True), nullable=False)

    def to_dict(self) -> dict:
        return {
            "BARCODE_ID": self.barcode_id,
            "LOCKED_BY": self.locked_by,
            "LOCKED_AT": _iso(self.locked_at),
            "EXPIRES_AT": _iso(self.expires_at),
        }
