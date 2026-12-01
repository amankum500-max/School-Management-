from datetime import date, datetime
import json as _json


class AcademicsManager:
    def __init__(self, db_module):
        self.db = db_module

    def _conn(self):
        return self.db.get_conn()

    def _ay(self):
        if hasattr(self.db, "get_current_academic_year"):
            return self.db.get_current_academic_year()
        today = date.today()
        return f"{today.year}-{today.year + 1}" if today.month >= 4 else f"{today.year - 1}-{today.year}"

    # Sec 51: Homework submissions & grading
    def submit_homework(self, homework_id, student_id, submission_text="", attachment_url=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO homework_submissions
                   (homework_id, student_id, submission_text, attachment_url, status, submitted_at)
                   VALUES (%s,%s,%s,%s,'submitted',NOW())
                   ON CONFLICT (homework_id, student_id) DO UPDATE SET
                     submission_text=EXCLUDED.submission_text,
                     attachment_url=COALESCE(EXCLUDED.attachment_url, homework_submissions.attachment_url),
                     status='submitted', submitted_at=NOW()
                   RETURNING id;""",
                (homework_id, student_id, submission_text or None, attachment_url or None)
            )
            sid = cur.fetchone()[0]; conn.commit(); return sid
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def grade_homework_submission(self, submission_id, marks, teacher_remark="", graded_by=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """UPDATE homework_submissions
                   SET marks=%s, teacher_remark=%s, status='graded', graded_by=%s, graded_at=NOW()
                   WHERE id=%s RETURNING id;""",
                (float(marks) if marks is not None else None, teacher_remark or None, graded_by, submission_id)
            )
            res = cur.fetchone(); conn.commit(); return bool(res)
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_homework_submissions(self, homework_id):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """SELECT hs.id, hs.student_id, s.name, s.roll_no, s.class_name, s.section,
                          hs.submission_text, hs.attachment_url, hs.marks, hs.teacher_remark, hs.status, hs.submitted_at
                   FROM homework_submissions hs JOIN students s ON s.id = hs.student_id
                   WHERE hs.homework_id=%s ORDER BY s.roll_no, s.name;""",
                (homework_id,)
            )
            keys = ["id", "student_id", "student_name", "roll_no", "class_name", "section",
                    "submission_text", "attachment_url", "marks", "teacher_remark", "status", "submitted_at"]
            return [dict(zip(keys, r)) for r in cur.fetchall()]
        finally:
            cur.close(); conn.close()

    # Sec 53: Class & subject teacher allocation
    def assign_class_teacher(self, class_name, section, staff_id, academic_year=None):
        ay = academic_year or self._ay()
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO class_teachers (class_name, section, staff_id, academic_year)
                   VALUES (%s,%s,%s,%s)
                   ON CONFLICT (class_name, section, academic_year) DO UPDATE SET staff_id=EXCLUDED.staff_id
                   RETURNING id;""",
                (class_name, section or "", staff_id, ay)
            )
            cid = cur.fetchone()[0]; conn.commit(); return cid
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_class_teachers(self, academic_year=None):
        ay = academic_year or self._ay()
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """SELECT ct.id, ct.class_name, ct.section, ct.staff_id, s.name, s.phone
                   FROM class_teachers ct JOIN staff s ON s.id = ct.staff_id
                   WHERE ct.academic_year=%s ORDER BY ct.class_name, ct.section;""",
                (ay,)
            )
            return [{"id": r[0], "class_name": r[1], "section": r[2], "staff_id": r[3],
                     "teacher_name": r[4], "phone": r[5]} for r in cur.fetchall()]
        finally:
            cur.close(); conn.close()

    def assign_subject_teacher(self, class_name, section, subject, staff_id):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO subject_allocations (class_name, section, subject, staff_id)
                   VALUES (%s,%s,%s,%s)
                   ON CONFLICT (class_name, section, subject) DO UPDATE SET staff_id=EXCLUDED.staff_id
                   RETURNING id;""",
                (class_name, section or "", subject.strip(), staff_id)
            )
            aid = cur.fetchone()[0]; conn.commit(); return aid
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_subject_allocations(self, class_name=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            q = """SELECT sa.id, sa.class_name, sa.section, sa.subject, sa.staff_id, s.name
                   FROM subject_allocations sa JOIN staff s ON s.id = sa.staff_id WHERE 1=1"""
            params = []
            if class_name:
                q += " AND sa.class_name=%s"; params.append(class_name)
            q += " ORDER BY sa.class_name, sa.section, sa.subject;"
            cur.execute(q, tuple(params))
            return [{"id": r[0], "class_name": r[1], "section": r[2], "subject": r[3],
                     "staff_id": r[4], "teacher_name": r[5]} for r in cur.fetchall()]
        finally:
            cur.close(); conn.close()

    # Sec 62: Bell schedule & holiday checker
    def save_bell_schedule(self, shift_name, period_no, label, start_time, end_time, is_break=False):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO bell_schedules (shift_name, period_no, label, start_time, end_time, is_break)
                   VALUES (%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (shift_name, period_no) DO UPDATE SET
                     label=EXCLUDED.label, start_time=EXCLUDED.start_time,
                     end_time=EXCLUDED.end_time, is_break=EXCLUDED.is_break
                   RETURNING id;""",
                (shift_name, int(period_no), label, start_time, end_time, bool(is_break))
            )
            bid = cur.fetchone()[0]; conn.commit(); return bid
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_bell_schedule(self, shift_name="Morning"):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute("SELECT id, shift_name, period_no, label, start_time, end_time, is_break FROM bell_schedules WHERE shift_name=%s ORDER BY period_no;", (shift_name,))
            keys = ["id", "shift_name", "period_no", "label", "start_time", "end_time", "is_break"]
            return [dict(zip(keys, r)) for r in cur.fetchall()]
        finally:
            cur.close(); conn.close()

    def is_school_holiday(self, date_str=None):
        d_obj = datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else date.today()
        if d_obj.weekday() == 6:
            return {"is_holiday": True, "reason": "Sunday"}
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                "SELECT title FROM events WHERE event_type='holiday' AND %s BETWEEN start_date AND COALESCE(end_date, start_date) LIMIT 1;",
                (d_obj,)
            )
            row = cur.fetchone()
            return {"is_holiday": bool(row), "reason": row[0] if row else None}
        finally:
            cur.close(); conn.close()

    # Sec 63: Study material
    def add_study_material(self, data, admin_id=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO study_materials
                   (class_name, subject, chapter, title, material_type, file_url, video_url, description, uploaded_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;""",
                (data["class_name"], data["subject"], data.get("chapter") or None,
                 data["title"], data.get("material_type") or "pdf",
                 data.get("file_url") or None, data.get("video_url") or None,
                 data.get("description") or None, admin_id)
            )
            mid = cur.fetchone()[0]; conn.commit(); return mid
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_study_materials(self, class_name=None, subject=None, material_type=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            q = "SELECT id, class_name, subject, chapter, title, material_type, file_url, video_url, description, created_at FROM study_materials WHERE 1=1"
            params = []
            if class_name:
                q += " AND class_name=%s"; params.append(class_name)
            if subject:
                q += " AND subject ILIKE %s"; params.append(f"%{subject}%")
            if material_type:
                q += " AND material_type=%s"; params.append(material_type)
            q += " ORDER BY created_at DESC;"
            cur.execute(q, tuple(params))
            keys = ["id", "class_name", "subject", "chapter", "title", "material_type", "file_url", "video_url", "description", "created_at"]
            return [dict(zip(keys, r)) for r in cur.fetchall()]
        finally:
            cur.close(); conn.close()

    def delete_study_material(self, material_id):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute("DELETE FROM study_materials WHERE id=%s;", (material_id,))
            conn.commit(); return True
        except Exception:
            conn.rollback(); return False
        finally:
            cur.close(); conn.close()

    # Sec 64: Lesson plans
    def save_lesson_plan(self, staff_id, class_name, section, subject, plan_date, topic_taught, classwork="", next_plan=""):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO lesson_plans
                   (staff_id, class_name, section, subject, plan_date, topic_taught, classwork, next_plan)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;""",
                (staff_id, class_name, section or "", subject, plan_date, topic_taught, classwork or None, next_plan or None)
            )
            lid = cur.fetchone()[0]; conn.commit(); return lid
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_lesson_plans(self, class_name=None, staff_id=None, date_str=None, limit=100):
        conn = self._conn(); cur = conn.cursor()
        try:
            q = """SELECT lp.id, lp.staff_id, s.name AS teacher_name, lp.class_name, lp.section,
                          lp.subject, lp.plan_date, lp.topic_taught, lp.classwork, lp.next_plan
                   FROM lesson_plans lp LEFT JOIN staff s ON s.id = lp.staff_id WHERE 1=1"""
            params = []
            if class_name:
                q += " AND lp.class_name=%s"; params.append(class_name)
            if staff_id:
                q += " AND lp.staff_id=%s"; params.append(staff_id)
            if date_str:
                q += " AND lp.plan_date=%s"; params.append(date_str)
            q += " ORDER BY lp.plan_date DESC, lp.id DESC LIMIT %s;"; params.append(limit)
            cur.execute(q, tuple(params))
            keys = ["id", "staff_id", "teacher_name", "class_name", "section", "subject", "plan_date", "topic_taught", "classwork", "next_plan"]
            return [dict(zip(keys, r)) for r in cur.fetchall()]
        finally:
            cur.close(); conn.close()

    # Sec 65: Question bank & random paper
    def add_question_to_bank(self, data, admin_id=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO question_bank
                   (class_name, subject, chapter, question_type, difficulty, question_text, options, answer_key, marks, created_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s) RETURNING id;""",
                (data["class_name"], data["subject"], data.get("chapter") or None,
                 data.get("question_type") or "mcq", data.get("difficulty") or "medium",
                 data["question_text"], _json.dumps(data.get("options") or []),
                 data.get("answer_key") or None, float(data.get("marks") or 1), admin_id)
            )
            qid = cur.fetchone()[0]; conn.commit(); return qid
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def generate_random_question_paper(self, class_name, subject, limit=20, difficulty=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            q = "SELECT id, chapter, question_type, difficulty, question_text, options, answer_key, marks FROM question_bank WHERE class_name=%s AND subject=%s"
            params = [class_name, subject]
            if difficulty:
                q += " AND difficulty=%s"; params.append(difficulty)
            q += " ORDER BY RANDOM() LIMIT %s;"; params.append(int(limit))
            cur.execute(q, tuple(params))
            out = []
            for r in cur.fetchall():
                opts = _json.loads(r[5]) if isinstance(r[5], str) else (r[5] or [])
                out.append({"id": r[0], "chapter": r[1], "question_type": r[2], "difficulty": r[3],
                            "question_text": r[4], "options": opts, "answer_key": r[6], "marks": float(r[7] or 1)})
            return out
        finally:
            cur.close(); conn.close()

    # Sec 79: Academic terms
    def create_academic_term(self, academic_year, term_name, start_date, end_date, is_active=False):
        conn = self._conn(); cur = conn.cursor()
        try:
            if is_active:
                cur.execute("UPDATE academic_terms SET is_active=FALSE;")
            cur.execute(
                """INSERT INTO academic_terms (academic_year, term_name, start_date, end_date, is_active)
                   VALUES (%s,%s,%s,%s,%s) RETURNING id;""",
                (academic_year, term_name, start_date, end_date, bool(is_active))
            )
            tid = cur.fetchone()[0]; conn.commit(); return tid
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_academic_terms(self, academic_year=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            q = "SELECT id, academic_year, term_name, start_date, end_date, is_active FROM academic_terms WHERE 1=1"
            params = []
            if academic_year:
                q += " AND academic_year=%s"; params.append(academic_year)
            q += " ORDER BY start_date ASC;"
            cur.execute(q, tuple(params))
            keys = ["id", "academic_year", "term_name", "start_date", "end_date", "is_active"]
            return [dict(zip(keys, r)) for r in cur.fetchall()]
        finally:
            cur.close(); conn.close()

    # Sec 86: Timetable clash detector
    def check_timetable_clash(self, day_of_week, period_no, staff_id=None, room_no=None, exclude_id=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            conflicts = []
            if staff_id:
                q = "SELECT id, class_name, section, subject FROM timetable WHERE day_of_week=%s AND period_no=%s AND staff_id=%s"
                params = [day_of_week, int(period_no), staff_id]
                if exclude_id:
                    q += " AND id != %s"; params.append(exclude_id)
                cur.execute(q, tuple(params))
                for r in cur.fetchall():
                    conflicts.append({"type": "teacher_busy", "slot_id": r[0], "class_name": r[1], "section": r[2], "subject": r[3]})
            if room_no:
                q = "SELECT id, class_name, section, subject FROM timetable WHERE day_of_week=%s AND period_no=%s AND room_no=%s"
                params = [day_of_week, int(period_no), room_no]
                if exclude_id:
                    q += " AND id != %s"; params.append(exclude_id)
                cur.execute(q, tuple(params))
                for r in cur.fetchall():
                    conflicts.append({"type": "room_busy", "slot_id": r[0], "class_name": r[1], "section": r[2], "subject": r[3]})
            return conflicts
        finally:
            cur.close(); conn.close()

    # Sec 92: Substitute teacher duty
    def assign_substitute_teacher(self, duty_date, class_name, section, period_no, absent_staff_id, substitute_staff_id, subject=""):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO substitute_duties
                   (duty_date, class_name, section, period_no, absent_staff_id, substitute_staff_id, subject)
                   VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id;""",
                (duty_date, class_name, section or "", int(period_no), absent_staff_id, substitute_staff_id, subject or None)
            )
            did = cur.fetchone()[0]; conn.commit(); return did
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_substitute_duties(self, date_str=None):
        d_str = date_str or date.today().isoformat()
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """SELECT sd.id, sd.duty_date, sd.class_name, sd.section, sd.period_no,
                          sd.subject, s1.name AS absent_teacher, s2.name AS substitute_teacher
                   FROM substitute_duties sd
                   LEFT JOIN staff s1 ON s1.id = sd.absent_staff_id
                   JOIN staff s2 ON s2.id = sd.substitute_staff_id
                   WHERE sd.duty_date=%s ORDER BY sd.period_no, sd.class_name;""",
                (d_str,)
            )
            keys = ["id", "duty_date", "class_name", "section", "period_no", "subject", "absent_teacher", "substitute_teacher"]
            return [dict(zip(keys, r)) for r in cur.fetchall()]
        finally:
            cur.close(); conn.close()
