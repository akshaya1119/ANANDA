from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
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
    role = Column("role", String(30), nullable=False, default="operator")
    status = Column("status", Boolean, nullable=False, default=True)

    def to_dict(self) -> dict:
        return {
            "UserId": self.userid,
            "FullName": self.fullname,
            "UserName": self.username,
            "Role": self.role or "operator",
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
    project_id = Column("project_id", Integer, nullable=True, index=True)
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
            "PROJECT_ID": self.project_id,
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
    project_id = Column("project_id", Integer, nullable=True, index=True)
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
            "PROJECT_ID": self.project_id,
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
    project_id = Column("project_id", Integer, nullable=True, index=True)
    paper_code = Column("paper_code", String(50), nullable=True)
    paper_name = Column("paper_name", String(255), nullable=True)
    paper_code_part = Column("paper_code_part", String(30), nullable=True)
    serial_number_part = Column("serial_number_part", String(30), nullable=True)
    serial_int = Column("serial_int", Integer, nullable=True)
    barcode = Column("barcode", String(50), nullable=True)
    bcode = Column("bcode", String(50), nullable=True)
    rollno = Column("rollno", String(60), nullable=True)
    center_code = Column("center_code", String(50), nullable=True)
    course_id = Column("course_id", String(50), nullable=True)
    college_id = Column("college_id", String(50), nullable=True)
    omr_no = Column("omr_no", String(50), nullable=True)
    omr_sr = Column("omr_sr", String(50), nullable=True)
    starting_omr_no = Column("starting_omr_no", String(20), nullable=True)
    workflow_type = Column("workflow_type", String(50), nullable=True)
    status = Column("status", String(30), nullable=True, default="CONFIRMED")
    crat = Column("crat", DateTime(timezone=True), nullable=True)
    crby = Column("crby", String(100), nullable=True)
    adm_session = Column("adm_session", String(50), nullable=True)
    cd_type = Column("cd_type", String(50), nullable=True)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "PROJECT_ID": self.project_id,
            "PAPER_CODE": self.paper_code,
            "PAPER_NAME": self.paper_name,
            "PAPER_CODE_PART": self.paper_code_part,
            "SERIAL_NUMBER_PART": self.serial_number_part,
            "SERIAL_INT": self.serial_int,
            "BARCODE": self.barcode,
            "BCODE": self.bcode,
            "ROLLNO": self.rollno,
            "CENTER_CODE": self.center_code,
            "COURSE_ID": self.course_id,
            "COLLEGE_ID": self.college_id,
            "OMR_NO": self.omr_no,
            "OMR_SR": self.omr_sr,
            "STARTING_OMR_NO": self.starting_omr_no,
            "WORKFLOW_TYPE": self.workflow_type,
            "STATUS": self.status,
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


class AllCollege(Base):
    __tablename__ = "allcolleges"

    college_code = Column("college_code", String(50), primary_key=True)
    college_name = Column("college_name", String(255), nullable=True)
    college_name_h = Column("college_name_h", Text, nullable=True)
    college_type = Column("college_type", String(100), nullable=True)
    student_type = Column("student_type", String(50), nullable=True)
    address1 = Column("address1", Text, nullable=True)
    address2 = Column("address2", Text, nullable=True)
    city = Column("city", String(100), nullable=True)
    state = Column("state", String(100), nullable=True)
    pin = Column("pin", String(20), nullable=True)
    clg_contact = Column("clg_contact", String(50), nullable=True)
    clg_email = Column("clg_email", String(255), nullable=True)
    principal_name = Column("principal_name", String(255), nullable=True)
    principal_mob = Column("principal_mob", String(50), nullable=True)
    principal_email = Column("principal_email", String(255), nullable=True)
    status = Column("status", String(50), nullable=True)
    upat = Column("upat", DateTime(timezone=True), nullable=True)
    upby = Column("upby", String(100), nullable=True)

    def to_dict(self) -> dict:
        return {
            "COLLEGE_CODE": self.college_code,
            "COLLEGE_NAME": self.college_name,
            "COLLEGE_NAME_H": self.college_name_h,
            "COLLEGE_TYPE": self.college_type,
            "STUDENT_TYPE": self.student_type,
            "ADDRESS1": self.address1,
            "ADDRESS2": self.address2,
            "CITY": self.city,
            "STATE": self.state,
            "PIN": self.pin,
            "CLG_CONTACT": self.clg_contact,
            "CLG_EMAIL": self.clg_email,
            "PRINCIPAL_NAME": self.principal_name,
            "PRINCIPAL_MOB": self.principal_mob,
            "PRINCIPAL_EMAIL": self.principal_email,
            "STATUS": self.status,
            "UPAT": _iso(self.upat),
            "UPBY": self.upby,
        }


class Category(Base):
    __tablename__ = "category"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    category = Column("category", String(100), nullable=False)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "CATEGORY": self.category,
        }


class CollegeSubject(Base):
    __tablename__ = "college_subjects"

    pk = Column("pk", Integer, primary_key=True, autoincrement=True)
    faculty = Column("faculty", String(100), nullable=True)
    college_id = Column("college_id", String(50), nullable=True)
    course_id = Column("course_id", String(50), nullable=True)
    semester = Column("semester", String(30), nullable=True)
    sub_code = Column("sub_code", String(50), nullable=True)
    sub_name = Column("sub_name", String(255), nullable=True)
    type = Column("type", String(50), nullable=True)
    shrt = Column("shrt", String(50), nullable=True)
    status = Column("status", String(20), nullable=True)

    def to_dict(self) -> dict:
        return {
            "PK": self.pk,
            "FACULTY": self.faculty,
            "college_id": self.college_id,
            "COURSE_ID": self.course_id,
            "SEMESTER": self.semester,
            "SUB_CODE": self.sub_code,
            "SUB_NAME": self.sub_name,
            "TYPE": self.type,
            "SHRT": self.shrt,
            "STATUS": self.status,
        }


class CopyReceiving(Base):
    __tablename__ = "copyreceiving"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    project_id = Column("project_id", Integer, nullable=True, index=True)
    center_code = Column("center_code", String(50), nullable=True)
    paper_code = Column("paper_code", String(50), nullable=True)
    paper_name = Column("paper_name", String(255), nullable=True)
    copy = Column("copy", Integer, nullable=True)
    absent = Column("absent", Integer, nullable=True)
    rec_by = Column("rec_by", String(100), nullable=True)
    rec_at = Column("rec_at", DateTime(timezone=True), nullable=True)
    updated_by = Column("updated_by", String(100), nullable=True)
    updated_at = Column("updated_at", DateTime(timezone=True), nullable=True)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "PROJECT_ID": self.project_id,
            "CENTER_CODE": self.center_code,
            "PAPER_CODE": self.paper_code,
            "PAPER_NAME": self.paper_name,
            "COPY": self.copy,
            "ABSENT": self.absent,
            "REC_BY": self.rec_by,
            "REC_AT": _iso(self.rec_at),
            "UPDATED_BY": self.updated_by,
            "UPDATED_AT": _iso(self.updated_at),
        }


class ExamCentre(Base):
    __tablename__ = "exam_centre"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    project_id = Column("project_id", Integer, nullable=True, index=True)
    exam_mode = Column("exam_mode", String(20), nullable=True)
    year = Column("year", String(20), nullable=True)
    college_id = Column("college_id", String(50), nullable=True)
    college_name = Column("college_name", String(255), nullable=True)
    course_id = Column("course_id", String(50), nullable=True)
    semester = Column("semester", String(30), nullable=True)
    centre_id = Column("centre_id", String(50), nullable=True)
    centre_name = Column("centre_name", String(255), nullable=True)
    city = Column("city", String(100), nullable=True)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "PROJECT_ID": self.project_id,
            "EXAM_MODE": self.exam_mode,
            "YEAR": self.year,
            "COLLEGE_ID": self.college_id,
            "COLLEGE_NAME": self.college_name,
            "COURSE_ID": self.course_id,
            "SEMESTER": self.semester,
            "CENTRE_ID": self.centre_id,
            "CENTRE_NAME": self.centre_name,
            "CITY": self.city,
        }


class ExamForm(Base):
    __tablename__ = "exam_form"

    id = Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    enroll_no = Column("enroll_no", String(60), nullable=True)
    year = Column("year", String(20), nullable=True)
    exam_mode = Column("exam_mode", String(20), nullable=True)
    course_id = Column("course_id", String(50), nullable=True)
    semester = Column("semester", String(30), nullable=True)
    college_id = Column("college_id", String(50), nullable=True)
    center_id = Column("center_id", String(50), nullable=True)
    std_type = Column("std_type", String(50), nullable=True)
    sub_type = Column("sub_type", String(50), nullable=True)
    sub_code = Column("sub_code", String(50), nullable=True)
    paper_code = Column("paper_code", String(50), nullable=True)
    payment = Column("payment", String(50), nullable=True)
    txn_id = Column("txn_id", String(100), nullable=True)
    verification = Column("verification", String(50), nullable=True)
    verification_by = Column("verification_by", String(100), nullable=True)
    verification_at = Column("verification_at", DateTime(timezone=True), nullable=True)
    remark = Column("remark", Text, nullable=True)
    adm_down = Column("adm_down", String(50), nullable=True)
    admt = Column("admt", String(50), nullable=True)
    std_id = Column("std_id", String(60), nullable=True)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "ENROLL_NO": self.enroll_no,
            "YEAR": self.year,
            "EXAM_MODE": self.exam_mode,
            "COURSE_ID": self.course_id,
            "SEMESTER": self.semester,
            "COLLEGE_ID": self.college_id,
            "CENTER_ID": self.center_id,
            "STD_TYPE": self.std_type,
            "SUB_TYPE": self.sub_type,
            "SUB_CODE": self.sub_code,
            "PAPER_CODE": self.paper_code,
            "PAYMENT": self.payment,
            "TXN_ID": self.txn_id,
            "VERIFICATION": self.verification,
            "VERIFICATION_BY": self.verification_by,
            "VERIFICATION_AT": _iso(self.verification_at),
            "REMARK": self.remark,
            "ADM_DOWN": self.adm_down,
            "ADMT": self.admt,
            "STD_ID": self.std_id,
        }


class ExamMark(Base):
    __tablename__ = "exam_marks"

    id = Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    college_id = Column("college_id", String(50), nullable=True)
    college_name = Column("college_name", String(255), nullable=True)
    center_id = Column("center_id", String(50), nullable=True)
    center_pr = Column("center_pr", String(50), nullable=True)
    center_name = Column("center_name", String(255), nullable=True)
    adm_session = Column("adm_session", String(50), nullable=True)
    year = Column("year", String(20), nullable=True)
    exam_mode = Column("exam_mode", String(20), nullable=True)
    course_id = Column("course_id", String(50), nullable=True)
    course_name = Column("course_name", String(255), nullable=True)
    semester = Column("semester", String(30), nullable=True)
    enroll_no = Column("enroll_no", String(60), nullable=True)
    honsub = Column("honsub", String(100), nullable=True)
    honours = Column("honours", String(100), nullable=True)
    rollno = Column("rollno", String(60), nullable=True)
    student_type = Column("student_type", String(50), nullable=True)
    name = Column("name", String(255), nullable=True)
    fname = Column("fname", String(255), nullable=True)
    mname = Column("mname", String(255), nullable=True)
    gender = Column("gender", String(30), nullable=True)
    dob = Column("dob", String(50), nullable=True)
    category = Column("category", String(50), nullable=True)
    religion = Column("religion", String(50), nullable=True)
    minority = Column("minority", String(20), nullable=True)
    pwd = Column("pwd", String(20), nullable=True)
    mobile = Column("mobile", String(50), nullable=True)
    photo = Column("photo", String(255), nullable=True)
    sign = Column("sign", String(255), nullable=True)
    sub_code = Column("sub_code", String(50), nullable=True)
    sub_name = Column("sub_name", String(255), nullable=True)
    sub_type = Column("sub_type", String(50), nullable=True)
    stype = Column("stype", String(50), nullable=True)
    paper_code = Column("paper_code", String(50), nullable=True)
    conf_code = Column("conf_code", String(50), nullable=True)
    paper_name = Column("paper_name", String(255), nullable=True)
    pap_type = Column("pap_type", String(50), nullable=True)
    mm = Column("mm", Integer, nullable=True)
    pm = Column("pm", Integer, nullable=True)
    verify = Column("verify", String(50), nullable=True)
    mark1 = Column("mark1", String(50), nullable=True)
    mrk1_by = Column("mrk1_by", String(100), nullable=True)
    mrk1_at = Column("mrk1_at", DateTime(timezone=True), nullable=True)
    mark2 = Column("mark2", String(50), nullable=True)
    mrk2_by = Column("mrk2_by", String(100), nullable=True)
    mrk2_at = Column("mrk2_at", DateTime(timezone=True), nullable=True)
    mrk_lock = Column("mrk_lock", String(20), nullable=True)
    mrk_lock_by = Column("mrk_lock_by", String(100), nullable=True)
    mrk_lock_at = Column("mrk_lock_at", DateTime(timezone=True), nullable=True)
    barcode = Column("barcode", String(50), nullable=True)
    omr_no = Column("omr_no", String(50), nullable=True)
    omr_sr = Column("omr_sr", String(50), nullable=True)
    lock = Column("lock", String(20), nullable=True)
    ews = Column("ews", String(20), nullable=True)
    mrk_dt = Column("mrk_dt", String(50), nullable=True)
    course_shrt = Column("course_shrt", String(50), nullable=True)
    rsf = Column("rsf", String(50), nullable=True)
    pap_sr = Column("pap_sr", String(50), nullable=True)
    credit = Column("credit", String(50), nullable=True)
    coading = Column("coading", String(50), nullable=True)
    remark = Column("remark", Text, nullable=True)
    grp = Column("grp", String(50), nullable=True)
    prmrk_last_dt = Column("prmrk_last_dt", String(50), nullable=True)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "COLLEGE_ID": self.college_id,
            "COLLEGE_NAME": self.college_name,
            "CENTER_ID": self.center_id,
            "CENTER_PR": self.center_pr,
            "CENTER_NAME": self.center_name,
            "ADM_SESSION": self.adm_session,
            "YEAR": self.year,
            "EXAM_MODE": self.exam_mode,
            "COURSE_ID": self.course_id,
            "COURSE_NAME": self.course_name,
            "SEMESTER": self.semester,
            "ENROLL_NO": self.enroll_no,
            "HONSUB": self.honsub,
            "HONOURS": self.honours,
            "ROLLNO": self.rollno,
            "STUDENT_TYPE": self.student_type,
            "NAME": self.name,
            "FNAME": self.fname,
            "MNAME": self.mname,
            "GENDER": self.gender,
            "DOB": self.dob,
            "CATEGORY": self.category,
            "RELIGION": self.religion,
            "MINORITY": self.minority,
            "PWD": self.pwd,
            "MOBILE": self.mobile,
            "PHOTO": self.photo,
            "SIGN": self.sign,
            "SUB_CODE": self.sub_code,
            "SUB_NAME": self.sub_name,
            "SUB_TYPE": self.sub_type,
            "STYPE": self.stype,
            "PAPER_CODE": self.paper_code,
            "CONF_CODE": self.conf_code,
            "PAPER_NAME": self.paper_name,
            "PAP_TYPE": self.pap_type,
            "MM": self.mm,
            "PM": self.pm,
            "VERIFY": self.verify,
            "MARK1": self.mark1,
            "MRK1_BY": self.mrk1_by,
            "MRK1_AT": _iso(self.mrk1_at),
            "MARK2": self.mark2,
            "MRK2_BY": self.mrk2_by,
            "MRK2_AT": _iso(self.mrk2_at),
            "MRK_LOCK": self.mrk_lock,
            "MRK_LOCK_BY": self.mrk_lock_by,
            "MRK_LOCK_AT": _iso(self.mrk_lock_at),
            "BARCODE": self.barcode,
            "OMR_NO": self.omr_no,
            "OMR_SR": self.omr_sr,
            "LOCK": self.lock,
            "EWS": self.ews,
            "MRK_DT": self.mrk_dt,
            "COURSE_SHRT": self.course_shrt,
            "RSF": self.rsf,
            "PAP_SR": self.pap_sr,
            "CREDIT": self.credit,
            "COADING": self.coading,
            "REMARK": self.remark,
            "GRP": self.grp,
            "PRMRK_LAST_DT": self.prmrk_last_dt,
        }


class Scheme(Base):
    __tablename__ = "scheme"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    project_id = Column("project_id", Integer, nullable=True, index=True)
    exam_mode = Column("exam_mode", String(20), nullable=True)
    course_id = Column("course_id", String(50), nullable=True)
    course_name = Column("course_name", String(255), nullable=True)
    semester = Column("semester", String(30), nullable=True)
    sub_type = Column("sub_type", String(50), nullable=True)
    sub_code = Column("sub_code", String(50), nullable=True)
    sub_name = Column("sub_name", String(255), nullable=True)
    pap_code = Column("pap_code", String(50), nullable=True)
    pap_name = Column("pap_name", String(255), nullable=True)
    pap_type = Column("pap_type", String(50), nullable=True)
    mm = Column("mm", Integer, nullable=True)
    pm = Column("pm", Integer, nullable=True)
    credit = Column("credit", String(50), nullable=True)
    mrk_fld = Column("mrk_fld", String(50), nullable=True)
    sub_max = Column("sub_max", Integer, nullable=True)
    sub_min = Column("sub_min", Integer, nullable=True)
    elective = Column("elective", String(50), nullable=True)
    elect_count = Column("elect_count", String(50), nullable=True)
    elect_remarks = Column("elect_remarks", Text, nullable=True)
    stype = Column("stype", String(50), nullable=True)
    conf_code = Column("conf_code", String(50), nullable=True)
    sort = Column("sort", Integer, nullable=True)
    grp = Column("grp", String(50), nullable=True)
    comp = Column("comp", String(50), nullable=True)
    exam_date = Column("exam_date", String(50), nullable=True)
    exam_time = Column("exam_time", String(100), nullable=True)
    conf_old = Column("conf_old", String(50), nullable=True)
    pages = Column("pages", String(50), nullable=True)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "PROJECT_ID": self.project_id,
            "EXAM_MODE": self.exam_mode,
            "COURSE_ID": self.course_id,
            "COURSE_NAME": self.course_name,
            "SEMESTER": self.semester,
            "SUB_TYPE": self.sub_type,
            "SUB_CODE": self.sub_code,
            "SUB_NAME": self.sub_name,
            "PAP_CODE": self.pap_code,
            "PAP_NAME": self.pap_name,
            "PAP_TYPE": self.pap_type,
            "MM": self.mm,
            "PM": self.pm,
            "CREDIT": self.credit,
            "MRK_FLD": self.mrk_fld,
            "SUB_MAX": self.sub_max,
            "SUB_MIN": self.sub_min,
            "ELECTIVE": self.elective,
            "ELECT_COUNT": self.elect_count,
            "ELECT_REMARKS": self.elect_remarks,
            "STYPE": self.stype,
            "CONF_CODE": self.conf_code,
            "SORT": self.sort,
            "GRP": self.grp,
            "COMP": self.comp,
            "EXAM_DATE": self.exam_date,
            "EXAM_TIME": self.exam_time,
            "CONF_OLD": self.conf_old,
            "PAGES": self.pages,
        }


# ============================================================================
# Project-Based Examination Copy Management & Workflow Tables
# ============================================================================

class Project(Base):
    __tablename__ = "projects"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    project_name = Column("project_name", String(200), nullable=False, unique=True)
    exam_name = Column("exam_name", String(255), nullable=False)
    exam_session = Column("exam_session", String(100), nullable=False)
    description = Column("description", Text, nullable=True)
    status = Column("status", String(30), nullable=False, default="ACTIVE")  # ACTIVE | DRAFT | ARCHIVED
    created_by = Column("created_by", String(120), nullable=True)
    created_at = Column("created_at", DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column("updated_at", DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    configuration = relationship("ProjectConfiguration", back_populates="project", uselist=False, cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "ProjectName": self.project_name,
            "ExamName": self.exam_name,
            "ExamSession": self.exam_session,
            "Description": self.description,
            "Status": self.status,
            "CreatedBy": self.created_by,
            "CreatedAt": _iso(self.created_at),
            "UpdatedAt": _iso(self.updated_at),
            "Configuration": self.configuration.to_dict() if self.configuration else None,
        }


class ProjectConfiguration(Base):
    __tablename__ = "project_configurations"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    project_id = Column("project_id", Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, unique=True)
    workflow_type = Column("workflow_type", String(50), nullable=False, default="STANDARD_COPY_CODING")
    # Feature toggles
    enable_copy_receiving = Column("enable_copy_receiving", Boolean, nullable=False, default=True)
    enable_copy_coding = Column("enable_copy_coding", Boolean, nullable=False, default=True)
    enable_barcode_import = Column("enable_barcode_import", Boolean, nullable=False, default=True)
    enable_rollno_copy_coding = Column("enable_rollno_copy_coding", Boolean, nullable=False, default=False)
    enable_three_flap = Column("enable_three_flap", Boolean, nullable=False, default=False)
    enable_omr_generation = Column("enable_omr_generation", Boolean, nullable=False, default=True)
    enable_image_correction = Column("enable_image_correction", Boolean, nullable=False, default=True)
    # Configurable Copy Code digit structure
    paper_code_digits = Column("paper_code_digits", Integer, nullable=False, default=6)
    serial_digits = Column("serial_digits", Integer, nullable=False, default=5)
    total_code_length = Column("total_code_length", Integer, nullable=False, default=11)
    # Roll Number sorting configuration
    rollno_sort_order = Column(
        "rollno_sort_order",
        JSON,
        nullable=False,
        default=lambda: ["course_id", "paper_code", "center_id", "college_id", "rollno"],
    )
    # Modular .DAT file decoding layout
    dat_format_config = Column(
        "dat_format_config",
        JSON,
        nullable=False,
        default=lambda: {
            "course": "NEP_V",
            "folder": "NEP_SEM_V_24_28",
            "barcode_start": 41,
            "barcode_length": 11,
            "paper_code_start": 41,
            "paper_code_length": 6,
            "rollno_start": 52,
            "rollno_length": 12,
        },
    )
    updated_by = Column("updated_by", String(120), nullable=True)
    updated_at = Column("updated_at", DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    project = relationship("Project", back_populates="configuration")

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "ProjectId": self.project_id,
            "WorkflowType": self.workflow_type,
            "EnableCopyReceiving": self.enable_copy_receiving,
            "EnableCopyCoding": self.enable_copy_coding,
            "EnableBarcodeImport": self.enable_barcode_import,
            "EnableRollNoCopyCoding": self.enable_rollno_copy_coding,
            "EnableThreeFlap": self.enable_three_flap,
            "EnableOMRGeneration": self.enable_omr_generation,
            "EnableImageCorrection": self.enable_image_correction,
            "PaperCodeDigits": self.paper_code_digits,
            "SerialDigits": self.serial_digits,
            "TotalCodeLength": self.total_code_length,
            "RollNoSortOrder": self.rollno_sort_order or ["course_id", "paper_code", "center_id", "college_id", "rollno"],
            "DatFormatConfig": self.dat_format_config or {},
            "UpdatedBy": self.updated_by,
            "UpdatedAt": _iso(self.updated_at),
        }


class OMRMapping(Base):
    __tablename__ = "omr_mapping"

    id = Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    project_id = Column("project_id", Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    copy_coding_id = Column("copy_coding_id", Integer, nullable=True, index=True)
    paper_code = Column("paper_code", String(50), nullable=False, index=True)
    copy_code = Column("copy_code", String(60), nullable=True, index=True)
    rollno = Column("rollno", String(60), nullable=True, index=True)
    starting_omr_no = Column("starting_omr_no", String(20), nullable=False)
    omr_no = Column("omr_no", String(20), nullable=False, index=True)
    omr_sr = Column("omr_sr", Integer, nullable=False)
    sequence_no = Column("sequence_no", Integer, nullable=False)
    created_by = Column("created_by", String(120), nullable=True)
    created_at = Column("created_at", DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "ProjectId": self.project_id,
            "CopyCodingId": self.copy_coding_id,
            "PaperCode": self.paper_code,
            "CopyCode": self.copy_code,
            "RollNo": self.rollno,
            "StartingOMRNo": self.starting_omr_no,
            "OMRNo": self.omr_no,
            "OMRSr": self.omr_sr,
            "SequenceNo": self.sequence_no,
            "CreatedBy": self.created_by,
            "CreatedAt": _iso(self.created_at),
        }


class ImageProcessingLog(Base):
    __tablename__ = "image_processing_logs"

    id = Column("id", Integer, primary_key=True, autoincrement=True)
    project_id = Column("project_id", Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    source_folder = Column("source_folder", Text, nullable=False)
    output_folder = Column("output_folder", Text, nullable=False)
    exception_folder = Column("exception_folder", Text, nullable=False)
    total_images = Column("total_images", Integer, nullable=False, default=0)
    corrected_count = Column("corrected_count", Integer, nullable=False, default=0)
    unchanged_count = Column("unchanged_count", Integer, nullable=False, default=0)
    unmatched_count = Column("unmatched_count", Integer, nullable=False, default=0)
    missing_count = Column("missing_count", Integer, nullable=False, default=0)
    failed_count = Column("failed_count", Integer, nullable=False, default=0)
    status = Column("status", String(30), nullable=False, default="COMPLETED")
    processed_by = Column("processed_by", String(120), nullable=True)
    processed_at = Column("processed_at", DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    details_json = Column("details_json", JSON, nullable=True)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "ProjectId": self.project_id,
            "SourceFolder": self.source_folder,
            "OutputFolder": self.output_folder,
            "ExceptionFolder": self.exception_folder,
            "TotalImages": self.total_images,
            "CorrectedCount": self.corrected_count,
            "UnchangedCount": self.unchanged_count,
            "UnmatchedCount": self.unmatched_count,
            "MissingCount": self.missing_count,
            "FailedCount": self.failed_count,
            "Status": self.status,
            "ProcessedBy": self.processed_by,
            "ProcessedAt": _iso(self.processed_at),
            "Details": self.details_json,
        }


class ImageMapping(Base):
    __tablename__ = "image_mapping"

    id = Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    project_id = Column("project_id", Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    log_id = Column("log_id", Integer, ForeignKey("image_processing_logs.id", ondelete="CASCADE"), nullable=True, index=True)
    original_filename = Column("original_filename", String(255), nullable=False)
    corrected_filename = Column("corrected_filename", String(255), nullable=True)
    original_path = Column("original_path", Text, nullable=False)
    output_path = Column("output_path", Text, nullable=True)
    detected_barcode = Column("detected_barcode", String(80), nullable=True)
    copy_code = Column("copy_code", String(80), nullable=True)
    barcode_record_id = Column("barcode_record_id", BigInteger().with_variant(Integer, "sqlite"), nullable=True)
    status = Column("status", String(30), nullable=False)  # CORRECTED | UNCHANGED | UNMATCHED | FAILED
    remarks = Column("remarks", Text, nullable=True)
    created_at = Column("created_at", DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "ProjectId": self.project_id,
            "LogId": self.log_id,
            "OriginalFilename": self.original_filename,
            "CorrectedFilename": self.corrected_filename,
            "OriginalPath": self.original_path,
            "OutputPath": self.output_path,
            "DetectedBarcode": self.detected_barcode,
            "CopyCode": self.copy_code,
            "BarcodeRecordId": self.barcode_record_id,
            "Status": self.status,
            "Remarks": self.remarks,
            "CreatedAt": _iso(self.created_at),
        }


class ProcessingException(Base):
    __tablename__ = "processing_exceptions"

    id = Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    project_id = Column("project_id", Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    stage = Column("stage", String(50), nullable=False, index=True)  # DAT_IMPORT | IMAGE_CORRECTION | COPY_CODING | COPY_RECEIVING
    source_reference = Column("source_reference", Text, nullable=True)
    detected_value = Column("detected_value", String(255), nullable=True)
    reason = Column("reason", Text, nullable=False)
    exception_path = Column("exception_path", Text, nullable=True)
    status = Column("status", String(30), nullable=False, default="OPEN")  # OPEN | RESOLVED | IGNORED
    resolved_by = Column("resolved_by", String(120), nullable=True)
    resolved_at = Column("resolved_at", DateTime(timezone=True), nullable=True)
    resolution_notes = Column("resolution_notes", Text, nullable=True)
    created_at = Column("created_at", DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "ProjectId": self.project_id,
            "Stage": self.stage,
            "SourceReference": self.source_reference,
            "DetectedValue": self.detected_value,
            "Reason": self.reason,
            "ExceptionPath": self.exception_path,
            "Status": self.status,
            "ResolvedBy": self.resolved_by,
            "ResolvedAt": _iso(self.resolved_at),
            "ResolutionNotes": self.resolution_notes,
            "CreatedAt": _iso(self.created_at),
        }


class ProjectAuditLog(Base):
    __tablename__ = "project_audit_logs"

    id = Column("id", BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    project_id = Column("project_id", Integer, nullable=True, index=True)
    operation = Column("operation", String(100), nullable=False, index=True)
    module = Column("module", String(80), nullable=False)
    entity_id = Column("entity_id", String(120), nullable=True)
    performed_by = Column("performed_by", String(120), nullable=True)
    performed_at = Column("performed_at", DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    previous_value = Column("previous_value", Text, nullable=True)
    updated_value = Column("updated_value", Text, nullable=True)
    status = Column("status", String(30), nullable=False, default="SUCCESS")
    remarks = Column("remarks", Text, nullable=True)

    def to_dict(self) -> dict:
        return {
            "ID": self.id,
            "ProjectId": self.project_id,
            "Operation": self.operation,
            "Module": self.module,
            "EntityId": self.entity_id,
            "PerformedBy": self.performed_by,
            "PerformedAt": _iso(self.performed_at),
            "PreviousValue": self.previous_value,
            "UpdatedValue": self.updated_value,
            "Status": self.status,
            "Remarks": self.remarks,
        }
