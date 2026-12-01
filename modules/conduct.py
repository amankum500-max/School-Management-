class ConductManager:
    def __init__(self, db_module):
        self.db = db_module

    def _conn(self):
        return self.db.get_conn()

    def ensure_tables(self):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS student_conduct_logs (
                    id SERIAL PRIMARY KEY,
                    student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,
                    entry_type VARCHAR(25) NOT NULL,
                    title VARCHAR(150) NOT NULL,
                    points INTEGER DEFAULT 0,
                    remarks TEXT,
                    recorded_by INTEGER,
                    created_at TIMESTAMP DEFAULT NOW()
                );
            """)
            conn.commit()
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def add_entry(self, student_id, entry_type, title, points=0, remarks="", recorded_by=None):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                """INSERT INTO student_conduct_logs (student_id, entry_type, title, points, remarks, recorded_by)
                   VALUES (%s, %s, %s, %s, %s, %s) RETURNING id;""",
                (int(student_id), entry_type, title, int(points or 0), remarks or None, recorded_by)
            )
            cid = cur.fetchone()[0]; conn.commit(); return cid
        except Exception:
            conn.rollback(); raise
        finally:
            cur.close(); conn.close()

    def get_summary(self, student_id):
        conn = self._conn(); cur = conn.cursor()
        try:
            cur.execute(
                "SELECT id, entry_type, title, points, remarks, created_at FROM student_conduct_logs WHERE student_id=%s ORDER BY created_at DESC;",
                (int(student_id),)
            )
            records = [
                {"id": r[0], "entry_type": r[1], "title": r[2], "points": int(r[3] or 0), "remarks": r[4], "created_at": r[5]}
                for r in cur.fetchall()
            ]
            return {"student_id": int(student_id), "net_points": sum(x["points"] for x in records), "records": records}
        finally:
            cur.close(); conn.close()
