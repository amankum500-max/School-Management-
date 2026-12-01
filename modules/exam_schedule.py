class ExamScheduleManager:
    def __init__(self, db_module):
        self.db = db_module

    def _conn(self):
        return self.db.get_conn()

    def ensure_tables(self):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS exam_schedules (
                    id SERIAL PRIMARY KEY,
                    exam_id INTEGER REFERENCES exams(id) ON DELETE CASCADE,
                    subject VARCHAR(80) NOT NULL,
                    exam_date DATE NOT NULL,
                    start_time VARCHAR(20),
                    end_time VARCHAR(20),
                    max_marks NUMERIC(6,2) DEFAULT 100,
                    room_no VARCHAR(40),
                    UNIQUE(exam_id, subject)
                );
                CREATE TABLE IF NOT EXISTS admit_cards (
                    id SERIAL PRIMARY KEY,
                    exam_id INTEGER REFERENCES exams(id) ON DELETE CASCADE,
                    student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
                    hall_ticket_no VARCHAR(50) UNIQUE NOT NULL,
                    status VARCHAR(20) DEFAULT 'issued',
                    verified_at TIMESTAMP,
                    UNIQUE(exam_id, student_id)
                );
            """)
            conn.commit()
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def upsert_subject_schedule(self, exam_id, subject, exam_date, start_time=None, end_time=None, max_marks=100, room_no=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO exam_schedules (exam_id, subject, exam_date, start_time, end_time, max_marks, room_no)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (exam_id, subject) DO UPDATE SET
                     exam_date=EXCLUDED.exam_date, start_time=EXCLUDED.start_time,
                     end_time=EXCLUDED.end_time, max_marks=EXCLUDED.max_marks, room_no=EXCLUDED.room_no
                   RETURNING id;""",
                (int(exam_id), subject.strip(), exam_date, start_time, end_time, float(max_marks or 100), room_no)
            )
            sid = cur.fetchone()[0]; conn.commit(); return sid
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_schedule(self, exam_id):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """SELECT id, exam_id, subject, exam_date, start_time, end_time, max_marks, room_no
                   FROM exam_schedules WHERE exam_id=%s
                   ORDER BY exam_date ASC, start_time ASC, id ASC;""",
                (int(exam_id),)
            )
            keys = ["id", "exam_id", "subject", "exam_date", "start_time", "end_time", "max_marks", "room_no"]
            out = []
            for r in cur.fetchall():
                d = dict(zip(keys, r))
                d["max_marks"] = float(d["max_marks"] or 100)
                out.append(d)
            return out
        finally:
            cur.close(); conn.close()

    def issue_admit_cards(self, exam_id):
        exam = self.db.get_exam(exam_id) if hasattr(self.db, "get_exam") else None
        if not exam:
            raise ValueError("Exam nahi mila")
        class_name = exam[2]
        conn = self._conn(); cur = conn.cursor()
        issued = 0
        try:
            cur.execute("SELECT id, roll_no FROM students WHERE status='active' AND class_name=%s;", (class_name,))
            for sid, roll in cur.fetchall():
                hall_no = f"HT-{exam_id}-{roll or sid}"
                cur.execute(
                    """INSERT INTO admit_cards (exam_id, student_id, hall_ticket_no, status)
                       VALUES (%s, %s, %s, 'issued')
                       ON CONFLICT (exam_id, student_id) DO NOTHING;""",
                    (int(exam_id), sid, hall_no)
                )
                if cur.rowcount > 0:
                    issued += 1
            conn.commit(); return issued
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()
