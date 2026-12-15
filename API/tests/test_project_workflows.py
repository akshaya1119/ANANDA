import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, UploadFile
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

API_ROOT = Path(__file__).resolve().parent.parent
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.database import Base  # noqa: E402
from app.models import ExamMark, RegData, Users  # noqa: E402
from app.routers import auth as auth_router  # noqa: E402
from app.routers import copy_workflow as cw_router  # noqa: E402
from app.routers import project_barcodes as pb_router  # noqa: E402
from app.routers import project_reports as pr_router  # noqa: E402
from app.routers import projects as proj_router  # noqa: E402
from app.security import decode_access_token, require_admin  # noqa: E402
from app.services.dat_decoder import DatFormatSpec, decode_dat_content, resolve_dat_format  # noqa: E402
from app.services.omr_allocation_service import generate_omr_sequence  # noqa: E402


class ProjectWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(self.tmpdir.name) / "test_ananda.db"
        self.engine = create_engine(
            f"sqlite:///{db_path}", connect_args={"check_same_thread": False}
        )
        Base.metadata.create_all(bind=self.engine)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.db = self.SessionLocal()

        self.db.add_all([
            Users(
                userid="u-admin",
                fullname="AKMISH Admin",
                username="akmish",
                password="Admin@123",
                role="admin",
                status=True,
            ),
            Users(
                userid="u-op",
                fullname="AKSHAYA Operator",
                username="AKSHAYA",
                password="Op@123",
                role="operator",
                status=True,
            ),
        ])
        self.db.commit()

        admin_login = auth_router.login(
            auth_router.LoginRequest(UserName="akmish", Password="Admin@123"), self.db
        )
        op_login = auth_router.login(
            auth_router.LoginRequest(UserName="AKSHAYA", Password="Op@123"), self.db
        )
        self.admin_claims = decode_access_token(admin_login["Token"])
        self.op_claims = decode_access_token(op_login["Token"])

    def tearDown(self):
        self.db.close()
        self.engine.dispose()
        self.tmpdir.cleanup()

    def test_omr_allocation_logic(self):
        allocs = generate_omr_sequence(52, "200001")
        self.assertEqual(len(allocs), 52)
        self.assertEqual(allocs[0], ("200001", 1, 1))
        self.assertEqual(allocs[23], ("200001", 24, 24))
        self.assertEqual(allocs[24], ("200001", 25, 25))
        self.assertEqual(allocs[25], ("200002", 1, 26))
        self.assertEqual(allocs[49], ("200002", 25, 50))
        self.assertEqual(allocs[50], ("200003", 1, 51))
        self.assertEqual(allocs[51], ("200003", 2, 52))

        with self.assertRaises(ValueError):
            generate_omr_sequence(5, "12345")

    def test_dat_decoder_sample_line_and_bad_reads(self):
        sample = (
            "011000001001112426001Y  5330     1    S 541302015842421*41309522145541302212RF\n"
            "011000001001112426001Y  5330     1    S 541302015852433141306940000000000000RF\n"
            "011000001001112426001Y  5330     1    S 541302*1586243314130695000000000000RF\n"
        )
        rows = decode_dat_content(sample, DatFormatSpec())
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0].barcode, "54130201584")
        self.assertEqual(rows[0].paper_code, "541302")
        self.assertFalse(rows[0].is_valid)
        self.assertTrue(rows[1].is_valid)
        self.assertEqual(rows[1].barcode, "54130201585")
        self.assertEqual(rows[1].rollno, "243314130694")
        self.assertFalse(rows[2].is_valid)

        # Verify DATA_94, DATA_102, DATA_131 presets
        line_94 = (" " * 40) + "21102500513" + (" " * 19) + "510101" + "243314130694" + "RF"
        rec94 = decode_dat_content(line_94, resolve_dat_format({}, {"preset": "DATA_94"}))[0]
        self.assertTrue(rec94.is_valid)
        self.assertEqual(rec94.barcode, "21102500513")
        self.assertEqual(rec94.paper_code, "510101")
        self.assertEqual(rec94.rollno, "243314130694")

        line_102 = (" " * 40) + "21102500514" + (" " * 28) + "510102" + "243314130695" + "RF"
        rec102 = decode_dat_content(line_102, resolve_dat_format({}, {"preset": "DATA_102"}))[0]
        self.assertTrue(rec102.is_valid)
        self.assertEqual(rec102.barcode, "21102500514")
        self.assertEqual(rec102.paper_code, "510102")
        self.assertEqual(rec102.rollno, "243314130695")

        line_131 = (" " * 40) + "21102500515" + (" " * 57) + "510103" + "243314130696" + "RF"
        rec131 = decode_dat_content(line_131, resolve_dat_format({}, {"preset": "DATA_131"}))[0]
        self.assertTrue(rec131.is_valid)
        self.assertEqual(rec131.barcode, "21102500515")
        self.assertEqual(rec131.paper_code, "510103")
        self.assertEqual(rec131.rollno, "243314130696")

    def test_rbac_and_project_config_validation(self):
        with self.assertRaises(HTTPException) as ctx:
            require_admin(self.op_claims)
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertEqual(require_admin(self.admin_claims)["unique_name"], "akmish")

        res = proj_router.create_project(
            proj_router.CreateProjectDto(
                ProjectName="VKSU-2026",
                ExamName="BBA Sem I",
                ExamSession="2025-2028",
                WorkflowType="STANDARD_COPY_CODING",
            ),
            self.db,
            self.admin_claims,
        )
        pid = res["Project"]["ID"]

        bad_cfg = proj_router.update_project_config(
            pid,
            proj_router.UpdateConfigDto(EnableCopyCoding=True, EnableRollNoCopyCoding=True),
            self.db,
            self.admin_claims,
        )
        self.assertEqual(bad_cfg.status_code, 400)

        bad_digits = proj_router.update_project_config(
            pid,
            proj_router.UpdateConfigDto(PaperCodeDigits=7, SerialDigits=5, TotalCodeLength=11),
            self.db,
            self.admin_claims,
        )
        self.assertEqual(bad_digits.status_code, 400)

    def test_standard_workflow_end_to_end(self):
        res = proj_router.create_project(
            proj_router.CreateProjectDto(
                ProjectName="STD-2026",
                ExamName="B.A. Regular",
                ExamSession="2025-2026",
                WorkflowType="STANDARD_COPY_CODING",
            ),
            self.db,
            self.admin_claims,
        )
        pid = res["Project"]["ID"]

        proj_router.add_centre(
            pid, proj_router.UpsertCentreDto(CentreId="201", CentreName="Centre Alpha"), self.db, self.admin_claims
        )
        proj_router.add_centre(
            pid, proj_router.UpsertCentreDto(CentreId="202", CentreName="Centre Beta"), self.db, self.admin_claims
        )
        proj_router.add_paper(
            pid, proj_router.UpsertPaperDto(PapCode="123456", PapName="Business Comm"), self.db, self.admin_claims
        )

        for i in range(30):
            self.db.add(RegData(project_id=pid, center_id="201", paper_code="123456", rollno=f"2500{i:03d}"))
        self.db.commit()

        bad_recv = cw_router.create_receiving(
            pid,
            cw_router.CreateReceivingDto(CenterCode="201", PaperCode="123456", CopyCount=25, AbsentCount=31),
            self.db,
            self.op_claims,
        )
        self.assertEqual(bad_recv.status_code, 400)

        r1 = cw_router.create_receiving(
            pid,
            cw_router.CreateReceivingDto(CenterCode="201", PaperCode="123456", CopyCount=20, AbsentCount=2),
            self.db,
            self.op_claims,
        )
        self.assertEqual(r1["Record"]["PAPER_NAME"], "Business Comm")

        cw_router.create_receiving(
            pid,
            cw_router.CreateReceivingDto(CenterCode="202", PaperCode="123456", CopyCount=10, AbsentCount=1),
            self.db,
            self.op_claims,
        )

        prev = cw_router.generate_copy_coding(
            pid,
            cw_router.GenerateCopyCodingDto(PaperCode="123456", StartingOMRNo="200001", Preview=True),
            self.db,
            self.op_claims,
        )
        self.assertTrue(prev["Preview"])
        self.assertEqual(prev["FirstCopyCode"], "12345600001")
        self.assertEqual(prev["LastCopyCode"], "12345600030")
        self.assertEqual(prev["EndingOMRNo"], "200002")

        conf = cw_router.generate_copy_coding(
            pid,
            cw_router.GenerateCopyCodingDto(PaperCode="123456", StartingOMRNo="200001", Preview=False),
            self.db,
            self.op_claims,
        )
        self.assertEqual(conf["GeneratedCount"], 30)

        dup = cw_router.generate_copy_coding(
            pid,
            cw_router.GenerateCopyCodingDto(PaperCode="123456", StartingOMRNo="200001", Preview=False),
            self.db,
            self.op_claims,
        )
        self.assertEqual(dup.status_code, 400)

        # DAT extraction formats, preview, and upload (course & folder eliminated)
        fmts = pb_router.list_dat_extraction_formats(pid, self.db, self.op_claims)
        self.assertEqual([p["key"] for p in fmts["Presets"]], ["NEP_FLAP", "DATA_94", "DATA_102", "DATA_131"])

        dat_path = Path(self.tmpdir.name) / "flap.dat"
        dat_path.write_text(
            "011000001001112426001Y  5330     1    S 123456000012433141306940000000000000RF\n"
            "011000001001112426001Y  5330     1    S 123456000022433141306950000000000000RF\n"
            "011000001001112426001Y  5330     1    S 123456000022433141306950000000000000RF\n"
            "011000001001112426001Y  5330     1    S 123456*0003243314130696000000000000RF\n",
            encoding="utf-8",
        )
        with dat_path.open("rb") as fh:
            up_prev = UploadFile(file=fh, filename="flap.dat")
            prev_dat = asyncio.run(
                pb_router.preview_dat_file(
                    pid,
                    file=up_prev,
                    formatConfig=json.dumps({"preset": "NEP_FLAP"}),
                    db=self.db,
                    current_user=self.op_claims,
                )
            )
        self.assertEqual(prev_dat["TotalLines"], 4)
        self.assertEqual(prev_dat["ReadyCount"], 2)
        self.assertEqual(prev_dat["DuplicateCount"], 1)
        self.assertEqual(prev_dat["InvalidCount"], 1)

        with dat_path.open("rb") as fh:
            up = UploadFile(file=fh, filename="flap.dat")
            imp = asyncio.run(
                pb_router.import_dat_file(
                    pid,
                    file=up,
                    formatConfig=json.dumps({"preset": "NEP_FLAP"}),
                    db=self.db,
                    current_user=self.op_claims,
                )
            )
        # All records (valid, duplicate, and invalid) must be imported into barcodes
        self.assertEqual(imp["ImportedCount"], 4)
        self.assertEqual(imp["ValidCount"], 2)
        self.assertEqual(imp["DuplicateCount"], 1)
        self.assertEqual(imp["InvalidCount"], 1)

        listed_bc = pb_router.list_project_barcodes(
            pid, paperCode=None, search=None, page=1, pageSize=50, db=self.db, current_user=self.op_claims
        )
        self.assertEqual(listed_bc["Total"], 4)
        for item in listed_bc["Items"]:
            self.assertEqual(item["PROJECT_ID"], pid)
            self.assertIsNone(item["COURSE"])
            self.assertIsNone(item["FOLDER"])
            self.assertIsNone(item["ERR"])
            self.assertIsNone(item["ER1"])
            self.assertIsNone(item["ER2"])

        # Image correction (with duplicate & not_found folders + in-place rename)
        src_dir = Path(self.tmpdir.name) / "src_imgs"
        out_dir = Path(self.tmpdir.name) / "out_imgs"
        nf_dir = Path(self.tmpdir.name) / "not_found_imgs"
        dup_dir = Path(self.tmpdir.name) / "dup_imgs"
        src_dir.mkdir()
        (src_dir / "wrong_name_1.jpg").write_bytes(b"img1")
        (src_dir / "12345600002.jpg").write_bytes(b"img2")
        (src_dir / "dup_of_2.jpg").write_bytes(b"img2_dup")
        (src_dir / "unknown.jpg").write_bytes(b"img3")

        def fake_detect(path: str):
            name = Path(path).name
            if name == "wrong_name_1.jpg":
                return "12345600001", None
            if name == "dup_of_2.jpg":
                return "12345600002", None
            return "99999999999", None

        with patch("app.services.image_correction_service.detect_barcode_from_image", side_effect=fake_detect):
            proc = pb_router.process_images(
                pid,
                pb_router.ProcessImagesDto(
                    SourceFolder=str(src_dir),
                    OutputFolder=str(out_dir),
                    NotFoundFolder=str(nf_dir),
                    DuplicateFolder=str(dup_dir),
                ),
                self.db,
                self.op_claims,
            )

        log = proc["Log"]
        self.assertEqual(log["CorrectedCount"], 1)
        self.assertEqual(log["UnchangedCount"], 1)
        self.assertEqual(log["UnmatchedCount"], 1)
        self.assertEqual(log["Details"]["DuplicateCount"], 1)
        self.assertTrue((out_dir / "12345600001.jpg").exists())
        self.assertTrue((out_dir / "12345600002.jpg").exists())
        self.assertTrue((nf_dir / "unknown.jpg").exists())
        self.assertTrue((dup_dir / "dup_of_2.jpg").exists())

        # Matched rows get IMG='Y', FOLDER, IMG_PATH; unmatched row (123456*0003) stays untouched
        after_bc = pb_router.list_project_barcodes(
            pid, paperCode=None, search=None, page=1, pageSize=50, db=self.db, current_user=self.op_claims
        )["Items"]
        matched_001 = next(x for x in after_bc if x["BARCODE"] == "12345600001")
        self.assertEqual(matched_001["IMG"], "Y")
        self.assertEqual(matched_001["FOLDER"], out_dir.name)
        self.assertEqual(matched_001["IMG_PATH"], str(out_dir / "12345600001.jpg"))
        self.assertIsNone(matched_001["COURSE"])

        unmatched_star = next(x for x in after_bc if x["BARCODE"] == "123456*0003")
        self.assertIsNone(unmatched_star["IMG"])
        self.assertIsNone(unmatched_star["FOLDER"])
        self.assertIsNone(unmatched_star["IMG_PATH"])

        # In-place mode (OutputFolder=None): renames wrong_name_1.jpg -> 12345600001.jpg inside src_dir
        inplace_src = Path(self.tmpdir.name) / "inplace_imgs"
        inplace_src.mkdir()
        (inplace_src / "wrong_name_1.jpg").write_bytes(b"img1")
        (inplace_src / "12345600002.jpg").write_bytes(b"img2")
        with patch("app.services.image_correction_service.detect_barcode_from_image", side_effect=fake_detect):
            pb_router.process_images(
                pid,
                pb_router.ProcessImagesDto(SourceFolder=str(inplace_src)),
                self.db,
                self.op_claims,
            )
        self.assertFalse((inplace_src / "wrong_name_1.jpg").exists())
        self.assertTrue((inplace_src / "12345600001.jpg").exists())
        self.assertTrue((inplace_src / "12345600002.jpg").exists())

        rep = pr_router.overview_report(pid, self.db, self.op_claims)
        self.assertEqual(rep["Stats"]["TotalCopiesReceived"], 30)
        self.assertEqual(rep["Stats"]["GeneratedCopyCodes"], 30)
        self.assertEqual(rep["Stats"]["OMRAllocations"], 30)

        aud = pr_router.project_audit_logs(pid, None, 1, 50, self.db, self.op_claims)
        self.assertGreaterEqual(aud["Total"], 5)

    def test_rollno_and_three_flap_workflows(self):
        res = proj_router.create_project(
            proj_router.CreateProjectDto(
                ProjectName="ROLL-2026",
                ExamName="KTTV Sem II",
                ExamSession="JUN-2026",
                WorkflowType="ROLL_NUMBER_BASED",
            ),
            self.db,
            self.admin_claims,
        )
        pid = res["Project"]["ID"]

        dat_path = Path(self.tmpdir.name) / "x.dat"
        dat_path.write_bytes(b"test")
        with dat_path.open("rb") as fh:
            up = UploadFile(file=fh, filename="x.dat")
            blocked = asyncio.run(
                pb_router.import_dat_file(pid, file=up, formatConfig=None, db=self.db, current_user=self.op_claims)
            )
        self.assertEqual(blocked.status_code, 403)

        self.db.add_all([
            RegData(project_id=pid, course_id="C2", paper_code="PAP2", center_id="10", college_id="01", rollno="25102"),
            RegData(project_id=pid, course_id="C1", paper_code="PAP1", center_id="10", college_id="01", rollno="25109"),
            RegData(project_id=pid, course_id="C1", paper_code="PAP1", center_id="10", college_id="01", rollno="25101"),
        ])
        self.db.commit()

        rn = cw_router.generate_rollno_copy_coding(
            pid,
            cw_router.GenerateRollNoCopyCodingDto(
                StartingOMRMap={"PAP1": "300001", "PAP2": "400001"}, Preview=False
            ),
            self.db,
            self.op_claims,
        )
        self.assertEqual(rn["GeneratedCount"], 3)

        omr_rep = pr_router.omr_report(pid, None, self.db, self.op_claims)
        allocs = omr_rep["Allocations"]
        self.assertEqual(allocs[0]["RollNo"], "25101")
        self.assertEqual(allocs[0]["OMRNo"], "300001")
        self.assertEqual(allocs[1]["RollNo"], "25109")
        self.assertEqual(allocs[1]["OMRSr"], 2)
        self.assertEqual(allocs[2]["PaperCode"], "PAP2")
        self.assertEqual(allocs[2]["OMRNo"], "400001")
        self.assertEqual(allocs[2]["OMRSr"], 1)

        # Three-Flap project (7+4=11)
        res3 = proj_router.create_project(
            proj_router.CreateProjectDto(
                ProjectName="THREEFLAP-2026",
                ExamName="MSU Sem IV",
                ExamSession="2025-2026",
                WorkflowType="THREE_FLAP",
            ),
            self.db,
            self.admin_claims,
        )
        p3 = res3["Project"]["ID"]
        proj_router.add_centre(
            p3, proj_router.UpsertCentreDto(CentreId="001", CentreName="MSU Main"), self.db, self.admin_claims
        )
        proj_router.add_paper(
            p3, proj_router.UpsertPaperDto(PapCode="1012601", PapName="Human Rights"), self.db, self.admin_claims
        )
        cw_router.create_receiving(
            p3,
            cw_router.CreateReceivingDto(CenterCode="001", PaperCode="1012601", CopyCount=5, AbsentCount=0),
            self.db,
            self.op_claims,
        )
        gen3 = cw_router.generate_copy_coding(
            p3,
            cw_router.GenerateCopyCodingDto(PaperCode="1012601", StartingOMRNo="500001", Preview=False),
            self.db,
            self.op_claims,
        )
        self.assertEqual(gen3["FirstCopyCode"], "10126010001")
        self.assertEqual(gen3["LastCopyCode"], "10126010005")

    def test_exam_marks_copy_coding_and_award_sheet_print(self):
        res = proj_router.create_project(
            proj_router.CreateProjectDto(
                ProjectName="VKSU-SEM-III",
                ExamName="UG Sem III",
                ExamSession="2025-2029",
                WorkflowType="STANDARD_COPY_CODING",
            ),
            self.db,
            self.admin_claims,
        )
        pid = res["Project"]["ID"]

        # Seed exam_marks across 2 centres for paper 310101 (with COADING='Y') and 1 non-coding practical row
        for idx in range(19):
            self.db.add(
                ExamMark(
                    college_id="202",
                    center_id="201",
                    center_name="HARPRASAD DAS JAIN COLLEGE, ARA",
                    adm_session="2025-2029",
                    year="2026",
                    course_name="BACHELOR OF SCIENCE",
                    semester="III",
                    enroll_no=f"25202101{idx:04d}",
                    rollno=f"2520210100{idx:02d}",
                    sub_code="101",
                    sub_name="BOTANY",
                    sub_type="MJC",
                    paper_code="310101",
                    paper_name="MYCOLOGY AND PHYTOPATHOLOGY (T)",
                    pap_type="Theory",
                    mm=70,
                    pm=32,
                    coading="Y",
                )
            )
        for idx in range(12):
            self.db.add(
                ExamMark(
                    college_id="203",
                    center_id="202",
                    center_name="MAHARAJA COLLEGE , ARA",
                    adm_session="2025-2029",
                    year="2026",
                    course_name="BACHELOR OF SCIENCE",
                    semester="III",
                    enroll_no=f"25203101{idx:04d}",
                    rollno=f"2520310100{idx:02d}",
                    sub_code="101",
                    sub_name="BOTANY",
                    sub_type="MJC",
                    paper_code="310101",
                    paper_name="MYCOLOGY AND PHYTOPATHOLOGY (T)",
                    pap_type="Theory",
                    mm=70,
                    pm=32,
                    coading="Y",
                )
            )
        self.db.add(
            ExamMark(
                center_id="203",
                center_name="PRACTICAL ONLY CENTRE",
                paper_code="310199",
                pap_type="Practical",
                coading=None,
            )
        )
        self.db.commit()

        # Centres dropdown must only show centres existing in exam_marks with COADING='Y'
        centres_res = cw_router.receiving_centres(pid, self.db, self.op_claims)
        centre_ids = [c["CENTRE_ID"] for c in centres_res["Centres"]]
        self.assertEqual(centre_ids, ["201", "202"])

        # Papers dropdown for Centre 201
        papers_res = cw_router.receiving_papers(pid, centerCode="201", db=self.db, current_user=self.op_claims)
        self.assertEqual(len(papers_res["Papers"]), 1)
        self.assertEqual(papers_res["Papers"][0]["PAP_CODE"], "310101")
        self.assertEqual(papers_res["Papers"][0]["EXPECTED_COPIES"], 19)

        # Receive 17 copies + 2 absent at Centre 201 first (Centre 202 still pending)
        r201 = cw_router.create_receiving(
            pid,
            cw_router.CreateReceivingDto(CenterCode="201", PaperCode="310101", CopyCount=17, AbsentCount=2),
            self.db,
            self.op_claims,
        )

        partial_sum = cw_router.receiving_summary(pid, self.db, self.op_claims)["Summary"][0]
        self.assertEqual(partial_sum["CENTRES_COUNT"], 1)
        self.assertEqual(partial_sum["EXPECTED_CENTRES_COUNT"], 2)
        self.assertEqual(partial_sum["PENDING_CENTRES_COUNT"], 1)
        self.assertEqual(partial_sum["PENDING_CENTRES"], ["202"])
        self.assertFalse(partial_sum["ALL_CENTRES_RECEIVED"])
        self.assertFalse(partial_sum["READY_FOR_CODING"])

        # Generation must be blocked until ALL centres for paper 310101 are received
        blocked_gen = cw_router.generate_copy_coding(
            pid,
            cw_router.GenerateCopyCodingDto(
                PaperCode="310101",
                StartingOMRNo="224444",
                CodingType="Award Sheet",
                Preview=False,
            ),
            self.db,
            self.op_claims,
        )
        self.assertEqual(blocked_gen.status_code, 400)

        # Now receive 12 copies + 0 absent at Centre 202 (Total = 29 copies across all 2 centres)
        cw_router.create_receiving(
            pid,
            cw_router.CreateReceivingDto(CenterCode="202", PaperCode="310101", CopyCount=12, AbsentCount=0),
            self.db,
            self.op_claims,
        )

        full_sum = cw_router.receiving_summary(pid, self.db, self.op_claims)["Summary"][0]
        self.assertEqual(full_sum["CENTRES_COUNT"], 2)
        self.assertEqual(full_sum["EXPECTED_CENTRES_COUNT"], 2)
        self.assertEqual(full_sum["PENDING_CENTRES_COUNT"], 0)
        self.assertTrue(full_sum["ALL_CENTRES_RECEIVED"])
        self.assertTrue(full_sum["READY_FOR_CODING"])
        self.assertEqual(full_sum["TOTAL_COPIES"], 29)
        self.assertEqual(full_sum["TOTAL_ABSENT"], 2)

        stats_before = cw_router.copy_workflow_stats(pid, self.db, self.op_claims)["Stats"]
        self.assertEqual(stats_before["TotalStudents"], 31)
        self.assertEqual(stats_before["TotalCopies"], 31)
        self.assertEqual(stats_before["TotalCopiesReceived"], 29)
        self.assertEqual(stats_before["TotalCodingCompleted"], 0)

        # Generate Award Sheet copy coding across consolidated 29 copies starting OMR 224444
        gen = cw_router.generate_copy_coding(
            pid,
            cw_router.GenerateCopyCodingDto(
                PaperCode="310101",
                StartingOMRNo="224444",
                CodingType="Award Sheet",
                Preview=False,
            ),
            self.db,
            self.op_claims,
        )
        self.assertEqual(gen["GeneratedCount"], 29)
        self.assertEqual(gen["FirstCopyCode"], "31010100001")
        self.assertEqual(gen["LastCopyCode"], "31010100029")
        self.assertEqual(gen["EndingOMRNo"], "224445")

        next_omr = cw_router.get_next_omr(pid, self.db, self.op_claims)["NextOMRNo"]
        self.assertEqual(next_omr, "224446")

        # Print Award Sheets 224444 -> 224445
        sheets_res = cw_router.get_award_sheets(
            pid,
            omrFrom="224444",
            omrTo="224445",
            codingType="Award Sheet",
            paperCode=None,
            db=self.db,
            current_user=self.op_claims,
        )
        self.assertEqual(sheets_res["TotalSheets"], 2)
        self.assertEqual(sheets_res["TotalCodes"], 29)
        self.assertEqual(sheets_res["Sheets"][0]["OMR_NO"], "224444")
        self.assertEqual(sheets_res["Sheets"][0]["COUNT"], 25)
        self.assertEqual(sheets_res["Sheets"][0]["SUB_TYPE"], "MJC")
        self.assertEqual(sheets_res["Sheets"][0]["MM"], 70)
        self.assertEqual(sheets_res["Sheets"][0]["ADM_SESSION"], "2025-2029")
        self.assertEqual(sheets_res["Sheets"][0]["CODES"][0]["BCODE"], "31010100001")
        self.assertEqual(sheets_res["Sheets"][1]["OMR_NO"], "224445")
        self.assertEqual(sheets_res["Sheets"][1]["COUNT"], 4)
        self.assertEqual(sheets_res["Sheets"][1]["CODES"][-1]["BCODE"], "31010100029")

        # Updating or deleting CopyReceiving after coding is generated must be blocked
        upd_blocked = cw_router.update_receiving(
            pid,
            r201["Record"]["ID"],
            cw_router.UpdateReceivingDto(CopyCount=16, AbsentCount=3),
            self.db,
            self.op_claims,
        )
        self.assertEqual(upd_blocked.status_code, 400)
        del_blocked = cw_router.delete_receiving(
            pid,
            r201["Record"]["ID"],
            self.db,
            self.op_claims,
        )
        self.assertEqual(del_blocked.status_code, 400)


if __name__ == "__main__":
    unittest.main()
