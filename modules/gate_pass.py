from datetime import date, datetime
import random as _random


class GatePassManager:
    def __init__(self, db_module):
        self.db = db_module

    def _conn(self):
        return self.db.get_conn()

    def ensure_tables(self):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS gate_passes (
                    id SERIAL PRIMARY KEY,
                    pass_no VARCHAR(40) UNIQUE NOT NULL,
                    student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
                    reason TEXT NOT NULL,
                    guardian_name VARCHAR(120) NOT NULL,
                    guardian_phone VARCHAR(25) NOT NULL,
                    exit_time TIMESTAMP DEFAULT NOW(),
                    actual_exit_at TIMESTAMP,
                    status VARCHAR(20) DEFAULT 'approved',
                    created_by INTEGER
                );
                CREATE TABLE IF NOT EXISTS visitor_logs (
                    id SERIAL PRIMARY KEY,
                    pass_code VARCHAR(40) UNIQUE NOT NULL,
                    visitor_name VARCHAR(120) NOT NULL,
                    phone VARCHAR(25),
                    purpose VARCHAR(180) NOT NULL,
                    whom_to_meet VARCHAR(120),
                    id_proof VARCHAR(80),
                    vehicle_no VARCHAR(30),
                    status VARCHAR(20) DEFAULT 'inside',
                    entry_at TIMESTAMP DEFAULT NOW(),
                    exit_at TIMESTAMP
                );
            """)
            conn.commit()
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def create_gate_pass(self, student_id, reason, guardian_name, guardian_phone, exit_time=None, created_by=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            pass_no = f"GP-{datetime.now().strftime('%Y%m%d%H%M')}-{_random.randint(100, 999)}"
            cur.execute(
                """INSERT INTO gate_passes
                   (pass_no, student_id, reason, guardian_name, guardian_phone, exit_time, status, created_by)
                   VALUES (%s, %s, %s, %s, %s, %s, 'approved', %s)
                   RETURNING id, pass_no;""",
                (pass_no, int(student_id), reason, guardian_name, guardian_phone, exit_time or datetime.now(), created_by)
            )
            row = cur.fetchone(); conn.commit()
            return {"id": row[0], "pass_no": row[1]}
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def mark_gate_pass_exited(self, pass_id):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute("UPDATE gate_passes SET status='exited', actual_exit_at=NOW() WHERE id=%s RETURNING id;", (int(pass_id),))
            res = cur.fetchone(); conn.commit(); return bool(res)
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_today_gate_passes(self, date_str=None):
        d_str = date_str or date.today().isoformat()
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """SELECT gp.id, gp.pass_no, gp.student_id, s.name, s.class_name, s.section,
                          gp.reason, gp.guardian_name, gp.guardian_phone, gp.status, gp.actual_exit_at
                   FROM gate_passes gp
                   JOIN students s ON s.id = gp.student_id
                   WHERE DATE(gp.exit_time)=%s
                   ORDER BY gp.id DESC;""",
                (d_str,)
            )
            keys = ["id", "pass_no", "student_id", "student_name", "class_name", "section", "reason", "guardian_name", "guardian_phone", "status", "actual_exit_at"]
            return [dict(zip(keys, r)) for r in cur.fetchall()]
        finally:
            cur.close(); conn.close()

    def log_visitor_entry(self, visitor_name, phone, purpose, whom_to_meet, id_proof="", vehicle_no=""):
        conn = self._conn(); cur = conn.cursor()
        try:
            code = f"VIS-{datetime.now().strftime('%m%d%H%M')}-{_random.randint(10, 99)}"
            cur.execute(
                """INSERT INTO visitor_logs
                   (pass_code, visitor_name, phone, purpose, whom_to_meet, id_proof, vehicle_no, status)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, 'inside')
                   RETURNING id, pass_code;""",
                (code, visitor_name, phone, purpose, whom_to_meet, id_proof or None, vehicle_no or None)
            )
            row = cur.fetchone(); conn.commit()
            return {"id": row[0], "pass_code": row[1]}
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def checkout_visitor(self, visitor_id):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute("UPDATE visitor_logs SET status='exited', exit_at=NOW() WHERE id=%s RETURNING id;", (int(visitor_id),))
            res = cur.fetchone(); conn.commit(); return bool(res)
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()
