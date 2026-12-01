"""
School Management System — Database Layer (Complete, Merged & FIXED)
============================================================
Single-file consolidation of Phase 1 + Phase 2 + Phase 3.
• No duplicate functions
• Fixed Dashboard Data Formats (Dict vs List)
• Removed recursive Bridge Functions
• Fixed SQL column errors (marks_obtained -> obtained)
"""
import os
import json as _json
import random as _random
import secrets
from datetime import datetime, date, timedelta
from decimal import Decimal
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg2
import psycopg2.extras

from supabase_client import get_conn   # ← ONLY DB connection source

# ============================================================
# CONSTANTS
# ============================================================
BACKUP_TABLES = ["settings","admins","students","fee_structure","fee_payments",
                 "attendance","exams","marks","notices","parents","enquiries",
                 "staff","whatsapp_templates","whatsapp_logs"]
ADMIN_ROLES = ["super_admin","admin","accountant","viewer"]
CERT_TYPES = ["Transfer Certificate","Bonafide Certificate","Character Certificate",
              "Study Certificate","Fee Clearance Certificate"]
CERT_TEMPLATES = {
    "Transfer Certificate": "This is to certify that {name}, son/daughter of {parent_name}, was a student of this school in Class {class_name}{section} (Roll No. {roll}) during the academic year {ay}. His/her conduct and character were found to be satisfactory. All dues have been cleared.",
    "Bonafide Certificate": "This is to certify that {name}, son/daughter of {parent_name}, is a bonafide student of this school, currently studying in Class {class_name}{section} (Roll No. {roll}) during AY {ay}.",
    "Character Certificate": "This is to certify that {name}, son/daughter of {parent_name}, was a student of this school in Class {class_name}{section}. His/her conduct was good and satisfactory.",
    "Study Certificate": "This is to certify that {name}, son/daughter of {parent_name}, is currently studying in Class {class_name}{section} (Roll No. {roll}) at this school during AY {ay}.",
    "Fee Clearance Certificate": "This is to certify that all fees and dues of {name}, son/daughter of {parent_name}, studying in Class {class_name}{section}, have been cleared up to the date of this certificate.",
}
EVENT_TYPES = ["holiday","exam","meeting","sports","cultural","other"]
BOOK_CATEGORIES = ["Textbook","Reference","Fiction","Non-fiction","Magazine","Comics","Biography","Other"]
LIBRARY_FINE_PER_DAY = 2
EXPENSE_CATEGORIES = ["Rent","Utilities","Maintenance","Stationery","Books","Transport",
                      "Food","Events","Marketing","Equipment","Other"]
CLASS_SEQUENCE = ["Nursery","LKG","UKG","1","2","3","4","5","6","7","8","9","10","11","12"]
BLOOD_GROUPS = ["A+","A-","B+","B-","AB+","AB-","O+","O-"]
ROOM_TYPES = ["single","double","triple","shared","dormitory"]
DISCOUNT_CATEGORIES = ["academic","sports","sibling","staff","other","merit","rte","need_based"]
VISITOR_PURPOSES = ["meeting","fee","enquiry","delivery","interview","event","other"]
ADVANCE_TYPES = ["advance","loan"]
DOC_TYPES = [("aadhaar","Aadhaar Card"),("birth_cert","Birth Certificate"),
             ("marksheet","Previous Marksheet"),("tc","Transfer Certificate"),
             ("caste","Caste Certificate"),("income","Income Certificate"),
             ("photo","Photo"),("other","Other")]

# ============================================================
# HELPERS
# ============================================================
def _json_safe(value):
    if value is None: return None
    if isinstance(value, (datetime, date)): return value.isoformat()
    if isinstance(value, Decimal): return float(value)
    if isinstance(value, (list, tuple)): return [_json_safe(v) for v in value]
    if isinstance(value, dict): return {k: _json_safe(v) for k, v in value.items()}
    return value

def _academic_year_for_cert():
    now = datetime.now(); y = now.year
    return f"{y}-{str(y+1)[-2:]}" if now.month >= 4 else f"{y-1}-{str(y)[-2:]}"

def get_current_academic_year(): return _academic_year_for_cert()

def get_academic_year_options():
    today = date.today()
    current_start = today.year if today.month >= 4 else today.year - 1
    return [f"{y}-{str(y+1)[-2:]}" for y in range(current_start, current_start-5, -1)]

def _fy_range(fy_year): return date(fy_year,4,1), date(fy_year+1,3,31)
def _academic_year_range(year_label):
    p = year_label.split("-")
    return date(int(p[0]),4,1), date(int(p[0])+1,3,31)
def _to_bool(val, default=False):
    if val is None: return default
    if isinstance(val, bool): return val
    return str(val).strip().lower() in ("on","true","1","yes","y")

# ============================================================
# SECTION 1 — ADMIN & AUTH
# ============================================================
def create_admin(username, password, full_name=""):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO admins (username, password_hash, full_name) VALUES (%s, %s, %s) RETURNING id;",
                (username, generate_password_hash(password), full_name))
    uid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return uid

def get_admin_by_username(username):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, username, password_hash, full_name, role, is_active FROM admins WHERE username=%s;", (username,))
    row = cur.fetchone(); cur.close(); conn.close(); return row

def verify_admin(username, password):
    row = get_admin_by_username(username)
    if not row or not row[5]: return None
    if check_password_hash(row[2], password):
        return {"id": row[0], "username": row[1], "full_name": row[3], "role": row[4] or "admin"}
    return None

def count_admins():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM admins;"); n = cur.fetchone()[0]
    cur.close(); conn.close(); return n

def get_all_admins():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, username, full_name, role, is_active, created_at FROM admins ORDER BY id;")
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "username": r[1], "full_name": r[2], "role": r[3],
             "is_active": r[4], "created_at": r[5]} for r in rows]

def get_admin(admin_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, username, full_name, role, is_active, created_at FROM admins WHERE id=%s;", (admin_id,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    return {"id": row[0], "username": row[1], "full_name": row[2], "role": row[3],
            "is_active": row[4], "created_at": row[5]}

def get_admin_by_id(admin_id): return get_admin(admin_id)

def update_admin_profile(admin_id, full_name, username):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE admins SET full_name=%s, username=%s WHERE id=%s RETURNING id;",
                    (full_name, username, admin_id))
        res = cur.fetchone(); conn.commit(); return res[0] if res else None
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def change_admin_password(admin_id, old_password, new_password):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT password_hash FROM admins WHERE id=%s;", (admin_id,))
    row = cur.fetchone()
    if not row or not check_password_hash(row[0], old_password):
        cur.close(); conn.close(); return False
    cur.execute("UPDATE admins SET password_hash=%s WHERE id=%s;",
                (generate_password_hash(new_password), admin_id))
    conn.commit(); cur.close(); conn.close(); return True

def update_admin_last_login(admin_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE admins SET last_login=NOW() WHERE id=%s;", (admin_id,))
    conn.commit(); cur.close(); conn.close()

def log_audit(admin_id, username, action, method=None, path=None, details=None, entity=None, ip=None, **kwargs):
    try:
        conn = get_conn(); cur = conn.cursor()
        
        # app.py se aane wale entity aur ip ko details mein jod rahe hain
        final_details = details or ""
        if entity:
            final_details += f" | Entity: {entity}"
        if ip:
            final_details += f" | IP: {ip}"

        cur.execute(
            "INSERT INTO audit_logs (admin_id, admin_username, action, method, path, details) VALUES (%s,%s,%s,%s,%s,%s);",
            (admin_id, username, action, method, path, final_details.strip())
        )
        conn.commit(); cur.close(); conn.close()
    except Exception: 
        pass

def get_audit_logs(limit=100):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, admin_id, admin_username, action, method, path, details, created_at FROM audit_logs ORDER BY created_at DESC LIMIT %s;", (limit,))
        rows = cur.fetchall()
        return [{"id": r[0], "admin_id": r[1], "admin_username": r[2], "action": r[3],
                 "method": r[4], "path": r[5], "details": r[6], "created_at": r[7]} for r in rows]
    finally:
        cur.close(); conn.close()

def create_admin_user(username, password, full_name, role="admin"):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO admins (username, password_hash, full_name, role, is_active) VALUES (%s,%s,%s,%s,TRUE) RETURNING id;",
                    (username, generate_password_hash(password), full_name, role))
        uid = cur.fetchone()[0]; conn.commit(); return uid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def update_admin_user(admin_id, username, full_name, role):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE admins SET username=%s, full_name=%s, role=%s WHERE id=%s RETURNING id;",
                    (username, full_name, role, admin_id))
        res = cur.fetchone(); conn.commit(); return res[0] if res else None
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def delete_admin_user(admin_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM admins WHERE id=%s;", (admin_id,)); conn.commit()
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def reset_admin_password(admin_id, new_password):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE admins SET password_hash=%s WHERE id=%s RETURNING id;",
                    (generate_password_hash(new_password), admin_id))
        res = cur.fetchone(); conn.commit(); return res[0] if res else None
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def toggle_admin_status(admin_id, is_active):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE admins SET is_active=%s WHERE id=%s;", (_to_bool(is_active), admin_id))
        conn.commit()
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 2 — PASSWORD RESET (TOKEN FLOW)
# ============================================================
def create_password_reset_token(admin_id, token):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO password_resets (admin_id, token, expires_at) VALUES (%s, %s, NOW() + INTERVAL '1 hour') RETURNING id;",
                    (admin_id, token))
        rid = cur.fetchone()[0]; conn.commit(); return rid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def verify_reset_token(token):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT admin_id FROM password_resets WHERE token=%s AND expires_at > NOW() AND used=FALSE LIMIT 1;", (token,))
        row = cur.fetchone(); return row[0] if row else None
    finally:
        cur.close(); conn.close()

def update_password_by_token(token, new_password):
    conn = get_conn(); cur = conn.cursor()
    try:
        admin_id = verify_reset_token(token)
        if not admin_id: return False
        cur.execute("UPDATE admins SET password_hash=%s WHERE id=%s;",
                    (generate_password_hash(new_password), admin_id))
        cur.execute("UPDATE password_resets SET used=TRUE WHERE token=%s;", (token,))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 3 — STUDENTS
# ============================================================
def create_student(data):
    conn = get_conn(); cur = conn.cursor()
    # Yahan INSERT mein photo_url add kiya hai aur ek extra %s lagaya hai
    cur.execute("INSERT INTO students (name, roll_no, class_name, section, gender, dob, parent_name, parent_phone, address, admission_date, status, photo_url) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                (data.get("name"), data.get("roll_no"), data.get("class_name"), data.get("section"),
                 data.get("gender"), data.get("dob") or None, data.get("parent_name"),
                 data.get("parent_phone"), data.get("address"),
                 data.get("admission_date") or None, data.get("status") or "active",
                 data.get("photo_url") or None)) # <-- Yahan data.get("photo_url") add kiya
    sid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return sid
def get_students(search=None, class_name=None, status="active"):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, name, roll_no, class_name, section, parent_phone, status FROM students WHERE 1=1"
    params = []
    if status and status != "all":
        q += " AND status=%s"; params.append(status)
    if search:
        q += " AND (name ILIKE %s OR roll_no ILIKE %s OR parent_phone ILIKE %s)"
        like = f"%{search}%"; params += [like, like, like]
    if class_name:
        q += " AND class_name=%s"; params.append(class_name)
    q += " ORDER BY class_name, section, roll_no;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close(); return rows

def get_student(student_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, name, roll_no, class_name, section, gender, dob, parent_name, parent_phone, address, admission_date, status, created_at, photo_url FROM students WHERE id=%s;", (student_id,))
    row = cur.fetchone(); cur.close(); conn.close(); return row

def update_student(student_id, data):
    conn = get_conn(); cur = conn.cursor()
    # Yahan query mein photo_url=%s add kiya hai
    cur.execute("UPDATE students SET name=%s, roll_no=%s, class_name=%s, section=%s, gender=%s, dob=%s, parent_name=%s, parent_phone=%s, address=%s, admission_date=%s, status=%s, photo_url=%s WHERE id=%s RETURNING id;",
                (data.get("name"), data.get("roll_no"), data.get("class_name"), data.get("section"),
                 data.get("gender"), data.get("dob") or None, data.get("parent_name"),
                 data.get("parent_phone"), data.get("address"),
                 data.get("admission_date") or None, data.get("status") or "active", 
                 data.get("photo_url") or None, student_id)) # <-- Yahan data.get("photo_url") add kiya hai
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def delete_student(student_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM students WHERE id=%s;", (student_id,))
    conn.commit(); cur.close(); conn.close()

def count_students():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM students WHERE status='active';"); n = cur.fetchone()[0]
    cur.close(); conn.close(); return n

def get_classes_list():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT DISTINCT class_name FROM students WHERE class_name IS NOT NULL ORDER BY class_name;")
    rows = [r[0] for r in cur.fetchall()]; cur.close(); conn.close(); return rows

def get_students_full(class_name=None, section=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, name, roll_no, class_name, section, gender, dob, parent_name, parent_phone, address, admission_date, status, photo_url FROM students WHERE status='active'"
    params = []
    if class_name: q += " AND class_name=%s"; params.append(class_name)
    if section: q += " AND section=%s"; params.append(section)
    q += " ORDER BY class_name, section, roll_no, name;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    keys = ["id","name","roll_no","class_name","section","gender","dob","parent_name",
            "parent_phone","address","admission_date","status","photo_url"]
    return [dict(zip(keys, r)) for r in rows]

def update_student_photo_url(student_id, photo_url):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE students SET photo_url=%s WHERE id=%s RETURNING id;", (photo_url, student_id))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def get_students_without_photos(class_name=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, name, roll_no, class_name, section FROM students WHERE status='active' AND (photo_url IS NULL OR photo_url = '')"
    params = []
    if class_name: q += " AND class_name=%s"; params.append(class_name)
    q += " ORDER BY class_name, section, roll_no;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "name": r[1], "roll": r[2], "class_name": r[3], "section": r[4]} for r in rows]

def count_students_with_photos():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FILTER (WHERE photo_url IS NOT NULL AND photo_url != ''), COUNT(*) FILTER (WHERE photo_url IS NULL OR photo_url = ''), COUNT(*) FROM students WHERE status='active';")
    r = cur.fetchone(); cur.close(); conn.close()
    return {"with_photo": r[0] or 0, "without_photo": r[1] or 0, "total": r[2] or 0}

# ============================================================
# SECTION 4 — FEES
# ============================================================
def create_fee_structure(class_name, fee_type, amount, frequency):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO fee_structure (class_name, fee_type, amount, frequency) VALUES (%s,%s,%s,%s) RETURNING id;",
                    (class_name, fee_type, amount, frequency))
        fid = cur.fetchone()[0]; conn.commit(); return fid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_fee_structures(class_name=None):
    conn = get_conn(); cur = conn.cursor()
    if class_name:
        cur.execute("SELECT id, class_name, fee_type, amount, frequency FROM fee_structure WHERE class_name=%s ORDER BY fee_type;", (class_name,))
    else:
        cur.execute("SELECT id, class_name, fee_type, amount, frequency FROM fee_structure ORDER BY class_name, fee_type;")
    rows = cur.fetchall(); cur.close(); conn.close(); return rows

def delete_fee_structure(fid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM fee_structure WHERE id=%s;", (fid,))
    conn.commit(); cur.close(); conn.close()

def generate_receipt_no():
    return f"RCPT-{datetime.now().strftime('%Y%m%d')}-{_random.randint(1000,9999)}"

def create_fee_payment(student_id, fee_type, amount, month, mode, note, admin_id):
    conn = get_conn(); cur = conn.cursor()
    receipt_no = generate_receipt_no()
    for _ in range(5):
        cur.execute("SELECT 1 FROM fee_payments WHERE receipt_no=%s;", (receipt_no,))
        if not cur.fetchone(): break
        receipt_no = generate_receipt_no()
    cur.execute("INSERT INTO fee_payments (student_id, fee_type, amount, month, mode, receipt_no, note, recorded_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                (student_id, fee_type, amount, month, mode, receipt_no, note, admin_id))
    pid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close()
    return {"id": pid, "receipt_no": receipt_no}

def get_payment(payment_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT p.id, p.student_id, p.fee_type, p.amount, p.month, p.mode, p.receipt_no, p.note, p.paid_at, s.name, s.roll_no, s.class_name, s.section, s.parent_name, s.parent_phone FROM fee_payments p JOIN students s ON s.id = p.student_id WHERE p.id=%s;", (payment_id,))
    row = cur.fetchone(); cur.close(); conn.close(); return row

def get_payments(student_id=None, month=None, limit=200):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT p.id, p.student_id, s.name, s.class_name, s.section, p.fee_type, p.amount, p.month, p.mode, p.receipt_no, p.paid_at FROM fee_payments p JOIN students s ON s.id = p.student_id WHERE 1=1"
    params = []
    if student_id: q += " AND p.student_id=%s"; params.append(student_id)
    if month: q += " AND p.month=%s"; params.append(month)
    q += " ORDER BY p.paid_at DESC LIMIT %s;"; params.append(limit)
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close(); return rows

def delete_payment(payment_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM fee_payments WHERE id=%s;", (payment_id,))
    conn.commit(); cur.close(); conn.close()

def total_collected(month=None):
    conn = get_conn(); cur = conn.cursor()
    if month: cur.execute("SELECT COALESCE(SUM(amount),0) FROM fee_payments WHERE month=%s;", (month,))
    else: cur.execute("SELECT COALESCE(SUM(amount),0) FROM fee_payments;")
    n = cur.fetchone()[0]; cur.close(); conn.close(); return n

def pending_amount_for_student(student_id, month):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT class_name FROM students WHERE id=%s;", (student_id,))
    row = cur.fetchone()
    if not row or not row[0]:
        cur.close(); conn.close(); return 0
    cur.execute("SELECT COALESCE(SUM(amount),0) FROM fee_structure WHERE class_name=%s;", (row[0],))
    due = cur.fetchone()[0]
    cur.execute("SELECT COALESCE(SUM(amount),0) FROM fee_payments WHERE student_id=%s AND month=%s;", (student_id, month))
    paid = cur.fetchone()[0]
    cur.close(); conn.close(); return max(due - paid, 0)

def get_defaulters(month):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("""SELECT s.id, s.name, s.roll_no, s.class_name, s.section, s.parent_phone,
                          COALESCE(fs.total,0) AS due, COALESCE(fp.paid,0) AS paid
                   FROM students s
                   LEFT JOIN (SELECT class_name, SUM(amount) AS total FROM fee_structure GROUP BY class_name) fs
                       ON fs.class_name = s.class_name
                   LEFT JOIN (SELECT student_id, SUM(amount) AS paid FROM fee_payments WHERE month=%s GROUP BY student_id) fp
                       ON fp.student_id = s.id
                   WHERE s.status='active' AND COALESCE(fs.total,0) > COALESCE(fp.paid,0)
                   ORDER BY s.class_name, s.section, s.roll_no;""", (month,))
    rows = cur.fetchall(); cur.close(); conn.close(); return rows

def get_receipts_for_bulk_print(month, class_name=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT p.id, p.receipt_no, p.paid_at, p.month, p.fee_type, p.amount, p.mode, p.note, s.name, s.roll_no, s.class_name, s.section, s.parent_name, s.parent_phone FROM fee_payments p JOIN students s ON s.id = p.student_id WHERE p.month=%s"
    params = [month]
    if class_name: q += " AND s.class_name=%s"; params.append(class_name)
    q += " ORDER BY s.class_name, s.section, s.roll_no, p.paid_at;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "receipt_no": r[1], "paid_at": r[2], "month": r[3],
             "fee_type": r[4], "amount": float(r[5] or 0), "mode": r[6], "note": r[7],
             "student_name": r[8], "roll": r[9], "class_name": r[10], "section": r[11],
             "parent_name": r[12], "parent_phone": r[13]} for r in rows]

def get_student_fee_dues(student_id):
    month = datetime.now().strftime("%Y-%m")
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT class_name FROM students WHERE id=%s;", (student_id,))
    row = cur.fetchone()
    if not row or not row[0]:
        cur.close(); conn.close(); return {"month": month, "due": 0, "paid": 0, "pending": 0}
    cur.execute("SELECT COALESCE(SUM(amount),0) FROM fee_structure WHERE class_name=%s;", (row[0],))
    due = float(cur.fetchone()[0] or 0)
    cur.execute("SELECT COALESCE(SUM(amount),0) FROM fee_payments WHERE student_id=%s AND month=%s;", (student_id, month))
    paid = float(cur.fetchone()[0] or 0)
    cur.close(); conn.close()
    return {"month": month, "due": due, "paid": paid, "pending": max(due - paid, 0)}

# ============================================================
# SECTION 5 — ATTENDANCE & EXAMS
# ============================================================
def get_attendance_for_date(class_name, section, date_str):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT s.id, s.name, s.roll_no, s.class_name, s.section, a.status FROM students s LEFT JOIN attendance a ON a.student_id = s.id AND a.date=%s WHERE s.status='active' AND s.class_name=%s"
    params = [date_str, class_name]
    if section: q += " AND s.section=%s"; params.append(section)
    q += " ORDER BY s.roll_no, s.name;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close(); return rows

def mark_attendance(student_id, date_str, status, admin_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO attendance (student_id, date, status, marked_by) VALUES (%s,%s,%s,%s) ON CONFLICT (student_id, date) DO UPDATE SET status=%s, marked_by=%s, marked_at=NOW();",
                (student_id, date_str, status, admin_id, status, admin_id))
    conn.commit(); cur.close(); conn.close()

def bulk_mark_attendance(class_name, section, date_str, status, admin_id):
    conn = get_conn(); cur = conn.cursor()
    q = "INSERT INTO attendance (student_id, date, status, marked_by) SELECT id, %s, %s, %s FROM students WHERE status='active' AND class_name=%s"
    params = [date_str, status, admin_id, class_name]
    if section: q += " AND section=%s"; params.append(section)
    q += " ON CONFLICT (student_id, date) DO UPDATE SET status=EXCLUDED.status, marked_by=EXCLUDED.marked_by, marked_at=NOW();"
    cur.execute(q, tuple(params)); conn.commit(); cur.close(); conn.close()

def get_attendance_summary(student_id, month):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FILTER (WHERE status='present'), COUNT(*) FILTER (WHERE status='absent'), COUNT(*) FILTER (WHERE status='late'), COUNT(*) FILTER (WHERE status='leave'), COUNT(*) FROM attendance WHERE student_id=%s AND TO_CHAR(date, 'YYYY-MM')=%s;", (student_id, month))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row:
        return {"present":0,"absent":0,"late":0,"leave":0,"total":0,"percent":0}
    present, total = row[0] or 0, row[4] or 0
    percent = round(((present + (row[2] or 0) * 0.5) / total) * 100, 1) if total else 0
    return {"present": present, "absent": row[1] or 0, "late": row[2] or 0,
            "leave": row[3] or 0, "total": total, "percent": percent}

def get_attendance_calendar(student_id, month):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT date, status FROM attendance WHERE student_id=%s AND TO_CHAR(date, 'YYYY-MM')=%s ORDER BY date;", (student_id, month))
    rows = cur.fetchall(); cur.close(); conn.close()
    return {r[0].strftime("%Y-%m-%d"): r[1] for r in rows}

def class_attendance_today(class_name, section, date_str):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT COUNT(*) FILTER (WHERE a.status='present'), COUNT(*) FILTER (WHERE a.status='absent'), COUNT(*) FILTER (WHERE a.status IS NULL), COUNT(s.id) FROM students s LEFT JOIN attendance a ON a.student_id=s.id AND a.date=%s WHERE s.status='active' AND s.class_name=%s"
    params = [date_str, class_name]
    if section: q += " AND s.section=%s"; params.append(section)
    cur.execute(q, tuple(params)); row = cur.fetchone()
    cur.close(); conn.close()
    return {"present": row[0] or 0, "absent": row[1] or 0, "unmarked": row[2] or 0, "total": row[3] or 0}

def today_attendance_percent(date_str):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FILTER (WHERE status='present'), COUNT(*) FILTER (WHERE status IN ('present','absent','late','leave')) FROM attendance WHERE date=%s;", (date_str,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row or not row[1]: return None
    return round((row[0] / row[1]) * 100, 1)

def create_exam(name, class_name, exam_date, subjects, max_marks=100):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO exams (name, class_name, exam_date, subjects, max_marks) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
                (name, class_name, exam_date or None, subjects, max_marks))
    eid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return eid

def get_exams(class_name=None):
    conn = get_conn(); cur = conn.cursor()
    if class_name:
        cur.execute("SELECT id, name, class_name, exam_date, subjects, max_marks FROM exams WHERE class_name=%s ORDER BY exam_date DESC NULLS LAST, id DESC;", (class_name,))
    else:
        cur.execute("SELECT id, name, class_name, exam_date, subjects, max_marks FROM exams ORDER BY exam_date DESC NULLS LAST, id DESC;")
    rows = cur.fetchall(); cur.close(); conn.close(); return rows

def get_exam(exam_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, name, class_name, exam_date, subjects, max_marks FROM exams WHERE id=%s;", (exam_id,))
    row = cur.fetchone(); cur.close(); conn.close(); return row

def get_exam_details(exam_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT * FROM exams WHERE id=%s;", (exam_id,))
    row = cur.fetchone()
    if not row:
        cur.close(); conn.close(); return None
    cols = [d[0] for d in cur.description]
    cur.close(); conn.close()
    return dict(zip(cols, row))

def delete_exam(exam_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM exams WHERE id=%s;", (exam_id,))
    conn.commit(); cur.close(); conn.close()

def get_marks_grid(exam_id):
    exam = get_exam(exam_id)
    if not exam: return None, [], []
    subjects, class_name = exam[4] or [], exam[2]
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, name, roll_no, section FROM students WHERE status='active' AND class_name=%s ORDER BY section, roll_no, name;", (class_name,))
    students = [{"id": r[0], "name": r[1], "roll": r[2], "section": r[3]} for r in cur.fetchall()]
    cur.execute("SELECT student_id, subject, obtained FROM marks WHERE exam_id=%s;", (exam_id,))
    marks = {}
    for r in cur.fetchall(): marks.setdefault(r[0], {})[r[1]] = r[2]
    cur.close(); conn.close()
    return {"id": exam[0], "name": exam[1], "class_name": exam[2], "exam_date": exam[3],
            "subjects": subjects, "max_marks": exam[5]}, students, marks

def save_mark(exam_id, student_id, subject, obtained):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO marks (exam_id, student_id, subject, obtained) VALUES (%s,%s,%s,%s) ON CONFLICT (exam_id, student_id, subject) DO UPDATE SET obtained=EXCLUDED.obtained;",
                (exam_id, student_id, subject, obtained))
    conn.commit(); cur.close(); conn.close()

def get_student_marks_report(exam_id, student_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT subject, obtained FROM marks WHERE exam_id=%s AND student_id=%s;", (exam_id, student_id))
    rows = cur.fetchall(); cur.close(); conn.close()
    return {r[0]: r[1] for r in rows}

def get_merit_list(exam_id):
    exam = get_exam(exam_id)
    if not exam: return []
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT s.id, s.name, s.roll_no, s.section, COALESCE(SUM(m.obtained), 0) AS total, COUNT(m.id) FROM students s LEFT JOIN marks m ON m.student_id = s.id AND m.exam_id=%s WHERE s.status='active' AND s.class_name=%s GROUP BY s.id, s.name, s.roll_no, s.section ORDER BY total DESC, s.name;",
                (exam_id, exam[2]))
    rows = cur.fetchall(); cur.close(); conn.close(); return rows

def get_exam_stats(exam_id):
    exam = get_exam(exam_id)
    if not exam: return None
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FILTER (WHERE total >= %s * 0.33), COUNT(*) FILTER (WHERE total < %s * 0.33), COALESCE(AVG(total), 0), COALESCE(MAX(total), 0) FROM (SELECT student_id, SUM(obtained) AS total FROM marks WHERE exam_id=%s GROUP BY student_id) t;",
                (exam[5], exam[5], exam_id))
    row = cur.fetchone(); cur.close(); conn.close()
    return {"passed": row[0] or 0, "failed": row[1] or 0,
            "avg": round(float(row[2] or 0), 1), "top": row[3] or 0}

# ============================================================
# SECTION 6 — NOTICES
# ============================================================
def create_notice(data, admin_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO notices (title, content, category, priority, target_class, is_public, published, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                (data["title"], data["content"], data.get("category") or "general",
                 data.get("priority") or "normal", data.get("target_class") or None,
                 _to_bool(data.get("is_public")), _to_bool(data.get("published")), admin_id))
    nid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return nid

def get_notices(public_only=False, category=None, limit=100):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, title, content, category, priority, target_class, is_public, published, created_at FROM notices WHERE 1=1"
    params = []
    if public_only: q += " AND is_public=TRUE AND published=TRUE"
    if category: q += " AND category=%s"; params.append(category)
    q += " ORDER BY priority DESC, created_at DESC LIMIT %s;"; params.append(limit)
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close(); return rows

def get_notice(notice_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, title, content, category, priority, target_class, is_public, published, created_at FROM notices WHERE id=%s;", (notice_id,))
    row = cur.fetchone(); cur.close(); conn.close(); return row

def update_notice(notice_id, data):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE notices SET title=%s, content=%s, category=%s, priority=%s, target_class=%s, is_public=%s, published=%s, updated_at=NOW() WHERE id=%s RETURNING id;",
                (data["title"], data["content"], data.get("category") or "general",
                 data.get("priority") or "normal", data.get("target_class") or None,
                 _to_bool(data.get("is_public")), _to_bool(data.get("published")), notice_id))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def delete_notice(notice_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM notices WHERE id=%s;", (notice_id,))
    conn.commit(); cur.close(); conn.close()

def count_unread_notices(days=7):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM notices WHERE published=TRUE AND created_at > NOW() - INTERVAL '7 days';")
    n = cur.fetchone()[0]; cur.close(); conn.close(); return n

def students_phone_list(class_name=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT name, parent_phone, class_name, section FROM students WHERE status='active' AND parent_phone IS NOT NULL AND parent_phone != ''"
    params = []
    if class_name: q += " AND class_name=%s"; params.append(class_name)
    q += " ORDER BY class_name, section, name;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close(); return rows

# ============================================================
# SECTION 7 — PARENTS (AUTH) + CHILDREN
# ============================================================
def create_parent(phone, password, name=""):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO parents (phone, password_hash, name) VALUES (%s,%s,%s) RETURNING id;",
                    (phone, generate_password_hash(password), name))
        pid = cur.fetchone()[0]; conn.commit(); return pid
    except Exception as e:
        conn.rollback(); raise e
    finally:
        cur.close(); conn.close()

def get_parent_by_phone(phone):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, phone, password_hash, name FROM parents WHERE phone=%s;", (phone,))
    row = cur.fetchone(); cur.close(); conn.close(); return row

def verify_parent(phone, password):
    row = get_parent_by_phone(phone)
    if not row: return None
    if check_password_hash(row[2], password):
        return {"id": row[0], "phone": row[1], "name": row[3]}
    return None

def phone_exists_in_students(phone):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT 1 FROM students WHERE parent_phone=%s LIMIT 1;", (phone,))
    exists = cur.fetchone() is not None
    cur.close(); conn.close(); return exists

def get_children_for_parent(identifier):
    conn = get_conn(); cur = conn.cursor()
    try:
        try:
            cur.execute("SELECT id, name, roll_no, class_name, section, photo_url FROM students WHERE parent_id=%s AND status='active' ORDER BY name;", (identifier,))
            rows = cur.fetchall()
            if rows:
                return [{"id": r[0], "name": r[1], "roll": r[2], "roll_no": r[2],
                         "class_name": r[3], "section": r[4], "photo_url": r[5]} for r in rows]
        except Exception:
            conn.rollback()
        try:
            cur.execute("SELECT s.id, s.name, s.roll_no, s.class_name, s.section, s.photo_url FROM students s JOIN parents p ON s.parent_phone = p.phone WHERE p.id=%s AND s.status='active' ORDER BY s.name;", (identifier,))
            rows = cur.fetchall()
            if rows:
                return [{"id": r[0], "name": r[1], "roll": r[2], "roll_no": r[2],
                         "class_name": r[3], "section": r[4], "photo_url": r[5]} for r in rows]
        except Exception:
            conn.rollback()
        cur.execute("SELECT id, name, roll_no, class_name, section, photo_url FROM students WHERE parent_phone=%s AND status='active' ORDER BY name;", (str(identifier),))
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "roll": r[2], "roll_no": r[2],
                 "class_name": r[3], "section": r[4], "photo_url": r[5]} for r in rows]
    except Exception:
        conn.rollback(); return []
    finally:
        cur.close(); conn.close()

def get_parent_info(parent_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, phone, name, email FROM parents WHERE id=%s;", (parent_id,))
        row = cur.fetchone()
        if not row: return None
        return {"id": row[0], "phone": row[1], "name": row[2] or row[1], "email": row[3]}
    except Exception:
        try:
            cur.execute("SELECT id, phone, name FROM parents WHERE id=%s;", (parent_id,))
            row = cur.fetchone()
            if not row: return None
            return {"id": row[0], "phone": row[1], "name": row[2] or row[1], "email": None}
        except Exception:
            return None
    finally:
        cur.close(); conn.close()

def get_exams_for_class(class_name):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, name, exam_date, subjects, max_marks FROM exams WHERE class_name=%s ORDER BY exam_date DESC NULLS LAST, id DESC;", (class_name,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "name": r[1], "exam_date": r[2], "subjects": r[3] or [], "max_marks": r[4]} for r in rows]

def get_notices_for_class(class_name):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, title, content, category, priority, target_class, created_at FROM notices WHERE published=TRUE AND (is_public=TRUE OR target_class=%s OR target_class IS NULL) ORDER BY priority DESC, created_at DESC LIMIT 50;", (class_name,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "title": r[1], "content": r[2], "category": r[3],
             "priority": r[4], "target_class": r[5], "created_at": r[6]} for r in rows]

# ============================================================
# SECTION 8 — SETTINGS
# ============================================================
def get_settings():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, school_name, tagline, address, phone, email, logo_url FROM settings WHERE id=1;")
    row = cur.fetchone(); cur.close(); conn.close()
    if not row:
        return {"school_name": "My School", "tagline": "", "address": "",
                "phone": "", "email": "", "logo_url": ""}
    return {"school_name": row[1] or "My School", "tagline": row[2] or "",
            "address": row[3] or "", "phone": row[4] or "",
            "email": row[5] or "", "logo_url": row[6] or ""}

def update_settings(data):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE settings SET school_name=%s, tagline=%s, address=%s, phone=%s, email=%s, logo_url=%s, updated_at=NOW() WHERE id=1;",
                (data.get("school_name") or "My School", data.get("tagline") or "",
                 data.get("address") or "", data.get("phone") or "",
                 data.get("email") or "", data.get("logo_url") or ""))
    conn.commit(); cur.close(); conn.close()

# ============================================================
# SECTION 9 — CHARTS & REPORTS
# ============================================================
def get_fees_monthly_trend(months=6):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT month, SUM(amount) AS total FROM fee_payments WHERE month IS NOT NULL AND month != '' GROUP BY month ORDER BY month DESC LIMIT %s;", (months,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"label": r[0], "value": float(r[1] or 0)} for r in reversed(rows)]

def get_attendance_trend(days=7):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT date, COUNT(*) FILTER (WHERE status='present'), COUNT(*) FILTER (WHERE status IN ('present','absent','late','leave')) FROM attendance WHERE date >= CURRENT_DATE - INTERVAL '%s days' GROUP BY date ORDER BY date;", (days,))
    rows = cur.fetchall(); cur.close(); conn.close()
    out = []
    for r in rows:
        total = r[2] or 0
        pct = round((r[1] / total) * 100, 1) if total else 0
        out.append({"label": r[0].strftime("%d %b"), "value": pct})
    return out

def get_students_by_class():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COALESCE(class_name, 'Unassigned'), COUNT(*) FROM students WHERE status='active' GROUP BY class_name ORDER BY class_name NULLS LAST;")
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"label": r[0], "value": r[1]} for r in rows]

def get_fees_summary():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COALESCE(SUM(amount),0), COUNT(*) FROM fee_payments;")
    row = cur.fetchone(); cur.close(); conn.close()
    return {"total": float(row[0] or 0), "payments": row[1] or 0}

def get_fee_report(start_date, end_date, class_name=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT p.id, p.receipt_no, p.paid_at, p.month, p.fee_type, p.amount, p.mode, s.name, s.roll_no, s.class_name, s.section FROM fee_payments p JOIN students s ON s.id = p.student_id WHERE DATE(p.paid_at) BETWEEN %s AND %s"
    params = [start_date, end_date]
    if class_name: q += " AND s.class_name=%s"; params.append(class_name)
    q += " ORDER BY p.paid_at DESC;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "receipt_no": r[1], "paid_at": r[2], "month": r[3],
             "fee_type": r[4], "amount": float(r[5] or 0), "mode": r[6],
             "student_name": r[7], "roll": r[8], "class_name": r[9], "section": r[10]} for r in rows]

def get_fee_report_summary(start_date, end_date, class_name=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT COALESCE(SUM(p.amount),0), COUNT(p.id) FROM fee_payments p JOIN students s ON s.id = p.student_id WHERE DATE(p.paid_at) BETWEEN %s AND %s"
    params = [start_date, end_date]
    if class_name: q += " AND s.class_name=%s"; params.append(class_name)
    cur.execute(q, tuple(params)); row = cur.fetchone()
    total, count = float(row[0] or 0), row[1] or 0
    q2 = "SELECT p.mode, COALESCE(SUM(p.amount),0) FROM fee_payments p JOIN students s ON s.id = p.student_id WHERE DATE(p.paid_at) BETWEEN %s AND %s"
    p2 = [start_date, end_date]
    if class_name: q2 += " AND s.class_name=%s"; p2.append(class_name)
    q2 += " GROUP BY p.mode ORDER BY 2 DESC;"
    cur.execute(q2, tuple(p2))
    modes = [{"mode": r[0], "amount": float(r[1] or 0)} for r in cur.fetchall()]
    cur.close(); conn.close()
    return {"total": total, "count": count, "modes": modes}

def get_attendance_report(month, class_name=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT s.id, s.name, s.roll_no, s.class_name, s.section, COUNT(a.id) FILTER (WHERE a.status='present'), COUNT(a.id) FILTER (WHERE a.status='absent'), COUNT(a.id) FILTER (WHERE a.status='late'), COUNT(a.id) FILTER (WHERE a.status='leave'), COUNT(a.id) FROM students s LEFT JOIN attendance a ON a.student_id = s.id AND TO_CHAR(a.date, 'YYYY-MM') = %s WHERE s.status='active'"
    params = [month]
    if class_name: q += " AND s.class_name=%s"; params.append(class_name)
    q += " GROUP BY s.id, s.name, s.roll_no, s.class_name, s.section ORDER BY s.class_name, s.section, s.roll_no;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    out = []
    for r in rows:
        present, late, total = r[5] or 0, r[7] or 0, r[9] or 0
        pct = round(((present + late * 0.5) / total) * 100, 1) if total else 0
        out.append({"id": r[0], "name": r[1], "roll": r[2], "class_name": r[3], "section": r[4],
                    "present": present, "absent": r[6] or 0, "late": late,
                    "leave": r[8] or 0, "total": total, "percent": pct})
    return out

# ============================================================
# SECTION 10 — STAFF
# ============================================================
def create_staff(data):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO staff (name, role, phone, email, qualification, subjects, classes, salary, join_date, address, status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                (data["name"], data.get("role") or "teacher", data.get("phone") or None,
                 data.get("email") or None, data.get("qualification") or None,
                 data.get("subjects") or [], data.get("classes") or [],
                 float(data["salary"]) if data.get("salary") else None,
                 data.get("join_date") or None, data.get("address") or None,
                 data.get("status") or "active"))
    sid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return sid

def get_staff_list(search=None, role=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, name, role, phone, email, subjects, classes, status, join_date, salary FROM staff WHERE 1=1"
    params = []
    if search:
        q += " AND (name ILIKE %s OR phone ILIKE %s OR email ILIKE %s)"
        like = f"%{search}%"; params += [like, like, like]
    if role: q += " AND role=%s"; params.append(role)
    q += " ORDER BY role, name;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "name": r[1], "role": r[2], "phone": r[3], "email": r[4],
             "subjects": r[5] or [], "classes": r[6] or [], "status": r[7],
             "join_date": r[8], "salary": float(r[9]) if r[9] else 0} for r in rows]

def get_staff(staff_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, name, role, phone, email, qualification, subjects, classes, salary, join_date, address, status, created_at FROM staff WHERE id=%s;", (staff_id,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    keys = ["id","name","role","phone","email","qualification","subjects","classes",
            "salary","join_date","address","status","created_at"]
    d = dict(zip(keys, row)); d["salary"] = float(d["salary"] or 0); return d

def update_staff(staff_id, data):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE staff SET name=%s, role=%s, phone=%s, email=%s, qualification=%s, subjects=%s, classes=%s, salary=%s, join_date=%s, address=%s, status=%s WHERE id=%s RETURNING id;",
                (data["name"], data.get("role") or "teacher", data.get("phone") or None,
                 data.get("email") or None, data.get("qualification") or None,
                 data.get("subjects") or [], data.get("classes") or [],
                 float(data["salary"]) if data.get("salary") else None,
                 data.get("join_date") or None, data.get("address") or None,
                 data.get("status") or "active", staff_id))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def delete_staff(staff_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM staff WHERE id=%s;", (staff_id,))
    conn.commit(); cur.close(); conn.close()

def count_active_staff():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM staff WHERE status='active';")
    n = cur.fetchone()[0]; cur.close(); conn.close(); return n

# ============================================================
# SECTION 11 — BULK STUDENTS
# ============================================================
def check_roll_no_exists(roll_no):
    if not roll_no: return False
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT 1 FROM students WHERE roll_no=%s LIMIT 1;", (roll_no,))
    exists = cur.fetchone() is not None
    cur.close(); conn.close(); return exists

def get_existing_roll_nos(roll_nos):
    if not roll_nos: return set()
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT roll_no FROM students WHERE roll_no = ANY(%s);", (roll_nos,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return {r[0] for r in rows}

def bulk_create_students(rows):
    if not rows: return 0, []
    conn = get_conn(); cur = conn.cursor()
    inserted, failed = 0, []
    for idx, r in enumerate(rows):
        try:
            cur.execute("INSERT INTO students (name, roll_no, class_name, section, gender, dob, parent_name, parent_phone, address, admission_date, status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s);",
                        (r["name"], r.get("roll_no") or None, r.get("class_name") or None,
                         r.get("section") or None, r.get("gender") or None,
                         r.get("dob") or None, r.get("parent_name") or None,
                         r.get("parent_phone") or None, r.get("address") or None,
                         r.get("admission_date") or None, "active"))
            inserted += 1
        except Exception as e:
            failed.append({"row": idx+1, "name": r.get("name","?"), "error": str(e)[:120]})
    conn.commit(); cur.close(); conn.close(); return inserted, failed

def check_duplicate_student(name, roll_no, parent_phone, exclude_id=None):
    conn = get_conn(); cur = conn.cursor()
    conds, params = [], []
    if roll_no: conds.append("roll_no=%s"); params.append(roll_no)
    if parent_phone: conds.append("parent_phone=%s"); params.append(parent_phone)
    if name: conds.append("LOWER(name)=LOWER(%s)"); params.append(name.strip())
    if not conds:
        cur.close(); conn.close(); return []
    q = f"SELECT id, name, roll_no, class_name, section, parent_phone FROM students WHERE ({' OR '.join(conds)})"
    if exclude_id:
        q += " AND id != %s"; params.append(exclude_id)
    q += " LIMIT 10;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "name": r[1], "roll": r[2], "class_name": r[3],
             "section": r[4], "parent_phone": r[5]} for r in rows]

# ============================================================
# SECTION 12 — WHATSAPP
# ============================================================
def get_whatsapp_templates(category=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, name, category, body, created_at FROM whatsapp_templates"
    params = []
    if category: q += " WHERE category=%s"; params.append(category)
    q += " ORDER BY category, name;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "name": r[1], "category": r[2], "body": r[3], "created_at": r[4]} for r in rows]

def get_whatsapp_template(tid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, name, category, body FROM whatsapp_templates WHERE id=%s;", (tid,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    return {"id": row[0], "name": row[1], "category": row[2], "body": row[3]}

def create_whatsapp_template(name, category, body):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO whatsapp_templates (name, category, body) VALUES (%s,%s,%s) RETURNING id;",
                (name, category, body))
    tid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return tid

def update_whatsapp_template(tid, name, category, body):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE whatsapp_templates SET name=%s, category=%s, body=%s WHERE id=%s RETURNING id;",
                (name, category, body, tid))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def delete_whatsapp_template(tid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM whatsapp_templates WHERE id=%s;", (tid,))
    conn.commit(); cur.close(); conn.close()

def log_whatsapp(student_id, template_id, phone, message, admin_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO whatsapp_logs (student_id, template_id, phone, message, sent_by) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
                (student_id, template_id, phone, message, admin_id))
    lid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return lid

def get_recent_whatsapp_logs(limit=50):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT wl.id, wl.sent_at, wl.phone, s.name, s.class_name, wt.name FROM whatsapp_logs wl LEFT JOIN students s ON s.id = wl.student_id LEFT JOIN whatsapp_templates wt ON wt.id = wl.template_id ORDER BY wl.sent_at DESC LIMIT %s;", (limit,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "sent_at": r[1], "phone": r[2], "student_name": r[3],
             "class_name": r[4], "template_name": r[5]} for r in rows]

def was_sent_recently(student_id, template_id, days=7):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT sent_at FROM whatsapp_logs WHERE student_id=%s AND template_id=%s AND sent_at > NOW() - INTERVAL '%s days' ORDER BY sent_at DESC LIMIT 1;",
                (student_id, template_id, days))
    row = cur.fetchone(); cur.close(); conn.close()
    return row[0] if row else None

def get_students_for_reminder(month, min_att_percent=None, only_defaulters=False, class_name=None):
    conn = get_conn(); cur = conn.cursor()
    q = """SELECT s.id, s.name, s.roll_no, s.class_name, s.section, s.parent_name, s.parent_phone,
                  COALESCE(fs.total,0) AS fee_due, COALESCE(fp.paid,0) AS fee_paid,
                  COALESCE(att.att_pct, NULL) AS att_pct
           FROM students s
           LEFT JOIN (SELECT class_name, SUM(amount) AS total FROM fee_structure GROUP BY class_name) fs
               ON fs.class_name = s.class_name
           LEFT JOIN (SELECT student_id, SUM(amount) AS paid FROM fee_payments WHERE month=%s GROUP BY student_id) fp
               ON fp.student_id = s.id
           LEFT JOIN (SELECT student_id, ROUND((COUNT(*) FILTER (WHERE status='present') * 100.0 / NULLIF(COUNT(*),0))::numeric, 1) AS att_pct
                      FROM attendance WHERE TO_CHAR(date, 'YYYY-MM') = %s GROUP BY student_id) att
               ON att.student_id = s.id
           WHERE s.status='active' AND s.parent_phone IS NOT NULL AND s.parent_phone != ''"""
    params = [month, month]
    if class_name: q += " AND s.class_name=%s"; params.append(class_name)
    if only_defaulters: q += " AND COALESCE(fs.total,0) > COALESCE(fp.paid,0)"
    q += " ORDER BY s.class_name, s.section, s.roll_no;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    out = []
    for r in rows:
        due, paid = float(r[7] or 0), float(r[8] or 0)
        att = float(r[9]) if r[9] is not None else None
        if min_att_percent is not None and (att is None or att >= min_att_percent):
            continue
        out.append({"id": r[0], "name": r[1], "roll": r[2], "class_name": r[3],
                    "section": r[4], "parent_name": r[5], "phone": r[6],
                    "pending_fees": max(due - paid, 0), "attendance_pct": att})
    return out

# ============================================================
# SECTION 13 — BACKUP / RESTORE
# ============================================================
def backup_all_tables():
    conn = get_conn(); cur = conn.cursor()
    result = {"backup_at": datetime.now().isoformat(), "tables": {}}
    for table in BACKUP_TABLES:
        try:
            cur.execute(f"SELECT * FROM {table};")
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
            result["tables"][table] = {
                "columns": cols,
                "rows": [{c: _json_safe(v) for c, v in zip(cols, row)} for row in rows],
                "count": len(rows),
            }
        except Exception as e:
            result["tables"][table] = {"error": str(e), "rows": [], "count": 0}
    cur.close(); conn.close(); return result

def restore_table(table, rows):
    if table not in BACKUP_TABLES: return 0, [f"Table '{table}' not allowed"]
    if not rows: return 0, []
    conn = get_conn(); cur = conn.cursor()
    inserted, errors = 0, []
    for idx, row in enumerate(rows):
        cols = list(row.keys())
        placeholders = ",".join(["%s"] * len(cols))
        col_names = ",".join([f'"{c}"' for c in cols])
        try:
            cur.execute(f'INSERT INTO "{table}" ({col_names}) VALUES ({placeholders})',
                        [row[c] for c in cols])
            inserted += 1
        except Exception as e:
            errors.append({"row": idx+1, "error": str(e)[:150]})
    conn.commit(); cur.close(); conn.close()
    try: _reset_sequence(table)
    except Exception: pass
    return inserted, errors

def _reset_sequence(table):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), COALESCE((SELECT MAX(id) FROM {table}), 1), true);")
        conn.commit()
    except Exception:
        conn.rollback()
    finally:
        cur.close(); conn.close()

def count_all_rows():
    conn = get_conn(); cur = conn.cursor()
    result = {}
    for table in BACKUP_TABLES:
        try:
            cur.execute(f"SELECT COUNT(*) FROM {table};")
            result[table] = cur.fetchone()[0]
        except Exception:
            result[table] = "?"
    cur.close(); conn.close(); return result

# ============================================================
# SECTION 14 — BILLS
# ============================================================
def generate_bills_for_class(class_name, month, section=None):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT fee_type, amount FROM fee_structure WHERE class_name=%s ORDER BY fee_type;", (class_name,))
    items = [{"fee_type": r[0], "amount": float(r[1])} for r in cur.fetchall()]
    if not items:
        cur.close(); conn.close()
        return {"created": 0, "skipped": 0, "error": "Fee structure nahi hai"}
    base_total = sum(item["amount"] for item in items)
    items_json = _json.dumps(items)
    q = "SELECT id FROM students WHERE status='active' AND class_name=%s"
    params = [class_name]
    if section: q += " AND section=%s"; params.append(section)
    cur.execute(q, tuple(params))
    student_ids = [r[0] for r in cur.fetchall()]
    created, skipped, total_discounted = 0, 0, 0.0
    for sid in student_ids:
        try:
            discount_amount, discount_items = 0, []
            final_total = max(base_total - discount_amount, 0)
            disc_json = _json.dumps(discount_items)
            cur.execute("INSERT INTO bills (student_id, month, total_amount, base_amount, discount_amount, discount_items, items, status) VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,'pending');",
                        (sid, month, final_total, base_total, discount_amount, disc_json, items_json))
            created += 1; total_discounted += discount_amount
        except Exception:
            skipped += 1; conn.rollback(); continue
    conn.commit(); cur.close(); conn.close()
    return {"created": created, "skipped": skipped, "error": None,
            "total_students": len(student_ids), "total_amount": base_total,
            "total_discounted": total_discounted}

def get_bills(month, status=None, class_name=None, search=None):
    conn = get_conn(); cur = conn.cursor()
    q = """SELECT b.id, b.student_id, b.month, b.total_amount, b.status, b.generated_at,
                  s.name, s.roll_no, s.class_name, s.section, s.parent_name, s.parent_phone,
                  COALESCE(p.paid, 0) AS paid_amount
           FROM bills b JOIN students s ON s.id = b.student_id
           LEFT JOIN (SELECT student_id, SUM(amount) AS paid FROM fee_payments WHERE month=%s GROUP BY student_id) p
               ON p.student_id = b.student_id
           WHERE b.month=%s"""
    params = [month, month]
    if class_name: q += " AND s.class_name=%s"; params.append(class_name)
    if search:
        q += " AND (s.name ILIKE %s OR s.roll_no ILIKE %s)"
        like = f"%{search}%"; params += [like, like]
    q += " ORDER BY s.class_name, s.section, s.roll_no, s.name;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    out = []
    for r in rows:
        total, paid = float(r[3] or 0), float(r[12] or 0)
        if paid >= total and total > 0: cstatus = "paid"
        elif paid > 0: cstatus = "partial"
        else: cstatus = "pending"
        if status and status != cstatus: continue
        out.append({"id": r[0], "student_id": r[1], "month": r[2], "total": total,
                    "status": cstatus, "generated_at": r[5], "student_name": r[6],
                    "roll": r[7], "class_name": r[8], "section": r[9],
                    "parent_name": r[10], "phone": r[11], "paid": paid,
                    "pending": max(total - paid, 0)})
    return out

def get_bill(bill_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT b.id, b.student_id, b.month, b.total_amount, b.base_amount, b.discount_amount, b.discount_items, b.items, b.generated_at, s.name, s.roll_no, s.class_name, s.section, s.parent_name, s.parent_phone, s.address, COALESCE((SELECT SUM(amount) FROM fee_payments WHERE student_id=b.student_id AND month=b.month), 0) AS paid FROM bills b JOIN students s ON s.id = b.student_id WHERE b.id=%s;", (bill_id,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    items = _json.loads(row[7]) if isinstance(row[7], str) else row[7]
    discount_items = _json.loads(row[6]) if isinstance(row[6], str) else row[6]
    return {"id": row[0], "student_id": row[1], "month": row[2],
            "total": float(row[3] or 0), "base": float(row[4] or 0),
            "discount": float(row[5] or 0), "discount_items": discount_items or [],
            "items": items or [], "generated_at": row[8], "student_name": row[9],
            "roll": row[10], "class_name": row[11], "section": row[12],
            "parent_name": row[13], "phone": row[14], "address": row[15],
            "paid": float(row[16] or 0)}

def delete_bills_for_month(month, class_name=None):
    conn = get_conn(); cur = conn.cursor()
    if class_name:
        cur.execute("DELETE FROM bills WHERE month=%s AND student_id IN (SELECT id FROM students WHERE class_name=%s);", (month, class_name))
    else:
        cur.execute("DELETE FROM bills WHERE month=%s;", (month,))
    deleted = cur.rowcount; conn.commit(); cur.close(); conn.close(); return deleted

def get_bills_summary(month):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*), COALESCE(SUM(b.total_amount), 0) FROM bills b WHERE b.month=%s;", (month,))
    row = cur.fetchone(); total_bills, total_amount = row[0] or 0, float(row[1] or 0)
    cur.execute("SELECT COALESCE(SUM(amount), 0) FROM fee_payments WHERE month=%s;", (month,))
    collected = float(cur.fetchone()[0] or 0)
    cur.close(); conn.close()
    return {"total_bills": total_bills, "total_amount": total_amount,
            "collected": collected, "pending": max(total_amount - collected, 0)}

def check_bills_exist(month, class_name=None):
    conn = get_conn(); cur = conn.cursor()
    if class_name:
        cur.execute("SELECT COUNT(*) FROM bills b JOIN students s ON s.id=b.student_id WHERE b.month=%s AND s.class_name=%s;", (month, class_name))
    else:
        cur.execute("SELECT COUNT(*) FROM bills WHERE month=%s;", (month,))
    n = cur.fetchone()[0]; cur.close(); conn.close(); return n

# ============================================================
# SECTION 15 — TIMETABLE
# ============================================================
def get_timetable_grid(class_name, section=''):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT t.day_of_week, t.period_no, t.subject, t.staff_id, s.name FROM timetable t LEFT JOIN staff s ON s.id = t.staff_id WHERE t.class_name=%s AND t.section=%s;",
                (class_name, section or ''))
    rows = cur.fetchall(); cur.close(); conn.close()
    return {(r[0], r[1]): {"subject": r[2], "staff_id": r[3], "staff_name": r[4]} for r in rows}

def save_timetable_cell(class_name, section, day, period, subject, staff_id):
    conn = get_conn(); cur = conn.cursor()
    section, subject = section or '', (subject or '').strip()
    if not subject:
        cur.execute("DELETE FROM timetable WHERE class_name=%s AND section=%s AND day_of_week=%s AND period_no=%s;",
                    (class_name, section, day, period))
    else:
        cur.execute("INSERT INTO timetable (class_name, section, day_of_week, period_no, subject, staff_id) VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (class_name, section, day_of_week, period_no) DO UPDATE SET subject=EXCLUDED.subject, staff_id=EXCLUDED.staff_id, updated_at=NOW();",
                    (class_name, section, day, period, subject, staff_id or None))
    conn.commit(); cur.close(); conn.close()

def get_teacher_timetable(staff_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT day_of_week, period_no, class_name, section, subject FROM timetable WHERE staff_id=%s ORDER BY day_of_week, period_no;", (staff_id,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return rows  # <-- YEH LINE ADD KARNA ZAROORI THI

# --- NAYA FUNCTION: Absent Teachers Fetch Karne Ke Liye ---
def get_absent_teachers(date_str):
    """Us specific date par absent teachers ki ID list return karta hai"""
    conn = get_conn(); cur = conn.cursor()
    try:
        # Yahan apne database column ka naam check kar lein (teacher_id ya staff_id)
        cur.execute("""
            SELECT teacher_id 
            FROM teacher_attendance 
            WHERE date = %s AND status = 'Absent'
        """, (date_str,))
        rows = cur.fetchall()
        return [row[0] for row in rows]
    except Exception as e:
        print(f"Error fetching absent teachers: {e}")
        return []
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 16 — SALARY
# ============================================================
def _gen_slip_no():
    return f"SAL-{datetime.now().strftime('%Y%m%d')}-{_random.randint(1000,9999)}"

def generate_salary_for_month(month, staff_ids=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, salary FROM staff WHERE status='active' AND salary IS NOT NULL AND salary > 0"
    params = []
    if staff_ids: q += " AND id = ANY(%s)"; params.append(staff_ids)
    cur.execute(q, tuple(params)); staff_rows = cur.fetchall()
    created, skipped = 0, 0
    for sid, base in staff_rows:
        try:
            base_f = float(base)
            cur.execute("INSERT INTO salary_records (staff_id, month, base_salary, bonus, deductions, net_amount, status, note) VALUES (%s,%s,%s,0,%s,%s,'pending',%s);",
                        (sid, month, base_f, 0, base_f, None))
            created += 1
        except Exception:
            skipped += 1; conn.rollback()
    conn.commit(); cur.close(); conn.close()
    return {"created": created, "skipped": skipped, "total_staff": len(staff_rows)}

def get_salary_records(month, status=None, search=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT sr.id, sr.staff_id, sr.month, sr.base_salary, sr.bonus, sr.deductions, sr.net_amount, sr.status, sr.paid_at, sr.mode, sr.slip_no, s.name, s.role, s.phone FROM salary_records sr JOIN staff s ON s.id = sr.staff_id WHERE sr.month=%s"
    params = [month]
    if status: q += " AND sr.status=%s"; params.append(status)
    if search: q += " AND s.name ILIKE %s"; params.append(f"%{search}%")
    q += " ORDER BY s.role, s.name;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "staff_id": r[1], "month": r[2], "base": float(r[3] or 0),
             "bonus": float(r[4] or 0), "deductions": float(r[5] or 0),
             "net": float(r[6] or 0), "status": r[7], "paid_at": r[8],
             "mode": r[9], "slip_no": r[10], "name": r[11], "role": r[12],
             "phone": r[13]} for r in rows]

def get_salary_record(rid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT sr.id, sr.staff_id, sr.month, sr.base_salary, sr.bonus, sr.deductions, sr.net_amount, sr.status, sr.paid_at, sr.mode, sr.note, sr.slip_no, sr.created_at, s.name, s.role, s.phone, s.email, s.qualification FROM salary_records sr JOIN staff s ON s.id = sr.staff_id WHERE sr.id=%s;", (rid,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    keys = ["id","staff_id","month","base","bonus","deductions","net","status",
            "paid_at","mode","note","slip_no","created_at","name","role",
            "phone","email","qualification"]
    d = dict(zip(keys, row))
    for k in ["base","bonus","deductions","net"]: d[k] = float(d[k] or 0)
    return d

def update_salary_adjustments(rid, bonus, deductions):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE salary_records SET bonus=%s, deductions=%s, net_amount = base_salary + %s - %s WHERE id=%s AND status='pending' RETURNING id;",
                (float(bonus or 0), float(deductions or 0), float(bonus or 0), float(deductions or 0), rid))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def mark_salary_paid(rid, mode, note, admin_id):
    conn = get_conn(); cur = conn.cursor()
    slip_no = _gen_slip_no()
    for _ in range(5):
        cur.execute("SELECT 1 FROM salary_records WHERE slip_no=%s;", (slip_no,))
        if not cur.fetchone(): break
        slip_no = _gen_slip_no()
    cur.execute("UPDATE salary_records SET status='paid', paid_at=NOW(), mode=%s, note=%s, slip_no=%s, recorded_by=%s WHERE id=%s AND status='pending' RETURNING slip_no;",
                (mode, note or "", slip_no, admin_id, rid))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def delete_salary_record(rid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM salary_records WHERE id=%s AND status='pending';", (rid,))
    n = cur.rowcount; conn.commit(); cur.close(); conn.close(); return n

def get_salary_summary(month):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*), COUNT(*) FILTER (WHERE status='paid'), COUNT(*) FILTER (WHERE status='pending'), COALESCE(SUM(net_amount) FILTER (WHERE status='paid'),0), COALESCE(SUM(net_amount) FILTER (WHERE status='pending'),0) FROM salary_records WHERE month=%s;", (month,))
    r = cur.fetchone(); cur.close(); conn.close()
    return {"total": r[0] or 0, "paid_count": r[1] or 0, "pending_count": r[2] or 0,
            "paid_amount": float(r[3] or 0), "pending_amount": float(r[4] or 0)}

def get_staff_salary_history(staff_id, limit=12):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, month, net_amount, status, paid_at, slip_no FROM salary_records WHERE staff_id=%s ORDER BY month DESC LIMIT %s;", (staff_id, limit))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "month": r[1], "net": float(r[2] or 0), "status": r[3],
             "paid_at": r[4], "slip_no": r[5]} for r in rows]

def get_staff_attendance_summary(staff_id, month):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FILTER (WHERE status='present'), COUNT(*) FILTER (WHERE status='absent'), COUNT(*) FILTER (WHERE status='half_day'), COUNT(*) FILTER (WHERE status='leave'), COUNT(*) FILTER (WHERE status='holiday'), COUNT(*) FROM staff_attendance WHERE staff_id=%s AND TO_CHAR(date, 'YYYY-MM')=%s;",
                (staff_id, month))
    r = cur.fetchone(); cur.close(); conn.close()
    if not r:
        return {"present":0,"absent":0,"half_day":0,"leave":0,"holiday":0,
                "total_marked":0,"working_days":0,"percent":0}
    present, absent, half, leave_c = r[0] or 0, r[1] or 0, r[2] or 0, r[3] or 0
    total_working = present + absent + half + leave_c
    pct = round(((present + half * 0.5) / total_working) * 100, 1) if total_working > 0 else 0
    return {"present": present, "absent": absent, "half_day": half, "leave": leave_c,
            "holiday": r[4] or 0, "total_marked": r[5] or 0,
            "working_days": total_working, "percent": pct}

def get_staff_attendance_for_salary(staff_id, month):
    s = get_staff_attendance_summary(staff_id, month)
    return {"absent_days": s["absent"], "half_days": s["half_day"],
            "unpaid_leave": s["leave"],
            "total_deduction_days": s["absent"] + (s["half_day"] * 0.5) + s["leave"]}

# ============================================================
# SECTION 17 — HOMEWORK
# ============================================================
def create_homework(data, admin_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO homework (class_name, section, subject, title, description, due_date, attachment_url, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                (data["class_name"], data.get("section") or '', data["subject"],
                 data["title"], data.get("description") or None,
                 data.get("due_date") or None, data.get("attachment_url") or None, admin_id))
    hid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return hid

def get_homework_list(class_name=None, section=None, subject=None, search=None, limit=100):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, class_name, section, subject, title, description, due_date, attachment_url, created_at FROM homework WHERE 1=1"
    params = []
    if class_name: q += " AND class_name=%s"; params.append(class_name)
    if section is not None and section != '':
        q += " AND (section=%s OR section='')"; params.append(section)
    if subject: q += " AND subject ILIKE %s"; params.append(f"%{subject}%")
    if search:
        q += " AND (title ILIKE %s OR description ILIKE %s)"
        like = f"%{search}%"; params += [like, like]
    q += " ORDER BY COALESCE(due_date, created_at::date) DESC, created_at DESC LIMIT %s;"; params.append(limit)
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "class_name": r[1], "section": r[2] or '', "subject": r[3],
             "title": r[4], "description": r[5], "due_date": r[6],
             "attachment_url": r[7], "created_at": r[8]} for r in rows]

def get_homework(hid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, class_name, section, subject, title, description, due_date, attachment_url, created_at, updated_at FROM homework WHERE id=%s;", (hid,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    keys = ["id","class_name","section","subject","title","description",
            "due_date","attachment_url","created_at","updated_at"]
    return dict(zip(keys, row))

def update_homework(hid, data):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE homework SET class_name=%s, section=%s, subject=%s, title=%s, description=%s, due_date=%s, attachment_url=%s, updated_at=NOW() WHERE id=%s RETURNING id;",
                (data["class_name"], data.get("section") or '', data["subject"],
                 data["title"], data.get("description") or None,
                 data.get("due_date") or None, data.get("attachment_url") or None, hid))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def delete_homework(hid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM homework WHERE id=%s;", (hid,))
    conn.commit(); cur.close(); conn.close()

def get_homework_for_class(class_name, section='', limit=20):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, subject, title, description, due_date, attachment_url, created_at FROM homework WHERE class_name=%s AND (section=%s OR section='') ORDER BY COALESCE(due_date, created_at::date) DESC, created_at DESC LIMIT %s;",
                (class_name, section or '', limit))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "subject": r[1], "title": r[2], "description": r[3],
             "due_date": r[4], "attachment_url": r[5], "created_at": r[6]} for r in rows]

def count_homework_this_week():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM homework WHERE created_at > NOW() - INTERVAL '7 days';")
    n = cur.fetchone()[0]; cur.close(); conn.close(); return n

# ============================================================
# SECTION 18 — TRANSPORT
# ============================================================
def create_bus_route(data):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO bus_routes (name, driver_name, driver_phone, vehicle_no, capacity, fee_per_month, status) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                (data["name"], data.get("driver_name") or None,
                 data.get("driver_phone") or None, data.get("vehicle_no") or None,
                 int(data.get("capacity") or 40),
                 float(data.get("fee_per_month") or 0),
                 data.get("status") or "active"))
    rid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return rid

def get_bus_routes(search=None, status=None):
    conn = get_conn(); cur = conn.cursor()
    q = """SELECT r.id, r.name, r.driver_name, r.driver_phone, r.vehicle_no,
                  r.capacity, r.fee_per_month, r.status,
                  (SELECT COUNT(*) FROM bus_stops WHERE route_id=r.id) AS stop_count,
                  (SELECT COUNT(*) FROM student_transport WHERE route_id=r.id AND status='active') AS student_count
           FROM bus_routes r WHERE 1=1"""
    params = []
    if search:
        q += " AND (r.name ILIKE %s OR r.vehicle_no ILIKE %s OR r.driver_name ILIKE %s)"
        like = f"%{search}%"; params += [like, like, like]
    if status: q += " AND r.status=%s"; params.append(status)
    q += " ORDER BY r.name;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "name": r[1], "driver_name": r[2], "driver_phone": r[3],
             "vehicle_no": r[4], "capacity": r[5], "fee_per_month": float(r[6] or 0),
             "status": r[7], "stop_count": r[8], "student_count": r[9]} for r in rows]

def get_bus_route(rid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, name, driver_name, driver_phone, vehicle_no, capacity, fee_per_month, status, created_at FROM bus_routes WHERE id=%s;", (rid,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    keys = ["id","name","driver_name","driver_phone","vehicle_no","capacity",
            "fee_per_month","status","created_at"]
    d = dict(zip(keys, row)); d["fee_per_month"] = float(d["fee_per_month"] or 0); return d

def update_bus_route(rid, data):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE bus_routes SET name=%s, driver_name=%s, driver_phone=%s, vehicle_no=%s, capacity=%s, fee_per_month=%s, status=%s WHERE id=%s RETURNING id;",
                (data["name"], data.get("driver_name") or None,
                 data.get("driver_phone") or None, data.get("vehicle_no") or None,
                 int(data.get("capacity") or 40),
                 float(data.get("fee_per_month") or 0),
                 data.get("status") or "active", rid))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def delete_bus_route(rid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM bus_routes WHERE id=%s;", (rid,))
    conn.commit(); cur.close(); conn.close()

def get_bus_stops(route_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, route_id, name, pickup_time, drop_time, sequence FROM bus_stops WHERE route_id=%s ORDER BY sequence, name;", (route_id,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "route_id": r[1], "name": r[2], "pickup_time": r[3],
             "drop_time": r[4], "sequence": r[5]} for r in rows]

def get_bus_stop(sid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, route_id, name, pickup_time, drop_time, sequence FROM bus_stops WHERE id=%s;", (sid,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    return {"id": row[0], "route_id": row[1], "name": row[2],
            "pickup_time": row[3], "drop_time": row[4], "sequence": row[5]}

def create_bus_stop(route_id, name, pickup_time, drop_time, sequence):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO bus_stops (route_id, name, pickup_time, drop_time, sequence) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
                (route_id, name, pickup_time or None, drop_time or None, sequence or 1))
    sid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return sid

def update_bus_stop(sid, name, pickup_time, drop_time, sequence):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE bus_stops SET name=%s, pickup_time=%s, drop_time=%s, sequence=%s WHERE id=%s RETURNING id;",
                (name, pickup_time or None, drop_time or None, sequence or 1, sid))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def delete_bus_stop(sid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM bus_stops WHERE id=%s;", (sid,))
    conn.commit(); cur.close(); conn.close()

def assign_student_transport(student_id, route_id, stop_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO student_transport (student_id, route_id, stop_id, status) VALUES (%s,%s,%s,'active') ON CONFLICT (student_id) DO UPDATE SET route_id=EXCLUDED.route_id, stop_id=EXCLUDED.stop_id, status='active';",
                (student_id, route_id, stop_id or None))
    conn.commit(); cur.close(); conn.close()

def remove_student_transport(student_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM student_transport WHERE student_id=%s;", (student_id,))
    conn.commit(); cur.close(); conn.close()

def get_students_on_route(route_id, search=None):
    conn = get_conn(); cur = conn.cursor()
    q = """SELECT st.id, st.student_id, st.stop_id, st.status, s.name, s.roll_no,
                  s.class_name, s.section, s.parent_phone, bs.name AS stop_name,
                  bs.pickup_time, bs.drop_time
           FROM student_transport st
           JOIN students s ON s.id = st.student_id
           LEFT JOIN bus_stops bs ON bs.id = st.stop_id
           WHERE st.route_id=%s"""
    params = [route_id]
    if search:
        q += " AND (s.name ILIKE %s OR s.roll_no ILIKE %s)"
        like = f"%{search}%"; params += [like, like]
    q += " ORDER BY bs.sequence NULLS LAST, s.class_name, s.section, s.roll_no;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "student_id": r[1], "stop_id": r[2], "status": r[3],
             "name": r[4], "roll": r[5], "class_name": r[6], "section": r[7],
             "phone": r[8], "stop_name": r[9], "pickup_time": r[10],
             "drop_time": r[11]} for r in rows]

def get_student_transport(student_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT st.id, st.route_id, st.stop_id, r.name, r.driver_name, r.driver_phone, r.vehicle_no, bs.name, bs.pickup_time, bs.drop_time FROM student_transport st LEFT JOIN bus_routes r ON r.id = st.route_id LEFT JOIN bus_stops bs ON bs.id = st.stop_id WHERE st.student_id=%s AND st.status='active';", (student_id,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    return {"id": row[0], "route_id": row[1], "stop_id": row[2], "route_name": row[3],
            "driver_name": row[4], "driver_phone": row[5], "vehicle_no": row[6],
            "stop_name": row[7], "pickup_time": row[8], "drop_time": row[9]}

def count_transport_students():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM student_transport WHERE status='active';")
    n = cur.fetchone()[0]; cur.close(); conn.close(); return n

def get_all_routes_with_stops():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, name, driver_name, driver_phone, vehicle_no, capacity, fee_per_month, status FROM bus_routes WHERE status='active' ORDER BY name;")
    routes_raw = cur.fetchall()
    routes = []
    for r in routes_raw:
        cur.execute("SELECT id, route_id, name, pickup_time, drop_time, sequence FROM bus_stops WHERE route_id=%s ORDER BY sequence, name;", (r[0],))
        stops = [{"id": s[0], "route_id": s[1], "name": s[2], "pickup_time": s[3],
                  "drop_time": s[4], "sequence": s[5]} for s in cur.fetchall()]
        routes.append({"id": r[0], "name": r[1], "driver_name": r[2],
                       "driver_phone": r[3], "vehicle_no": r[4], "capacity": r[5],
                       "fee_per_month": float(r[6] or 0), "status": r[7], "stops": stops})
    cur.close(); conn.close(); return routes

# ============================================================
# SECTION 19 — EXPENSES
# ============================================================
def create_expense(data, admin_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO expenses (category, description, amount, expense_date, vendor, payment_mode, receipt_no, note, recorded_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                (data["category"], data.get("description") or None, float(data["amount"]),
                 data.get("expense_date") or None, data.get("vendor") or None,
                 data.get("payment_mode") or "cash", data.get("receipt_no") or None,
                 data.get("note") or None, admin_id))
    eid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return eid

def get_expenses(month=None, category=None, search=None, limit=200):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, category, description, amount, expense_date, vendor, payment_mode, receipt_no, note, created_at FROM expenses WHERE 1=1"
    params = []
    if month: q += " AND TO_CHAR(expense_date, 'YYYY-MM')=%s"; params.append(month)
    if category: q += " AND category=%s"; params.append(category)
    if search:
        q += " AND (description ILIKE %s OR vendor ILIKE %s OR receipt_no ILIKE %s)"
        like = f"%{search}%"; params += [like, like, like]
    q += " ORDER BY expense_date DESC, id DESC LIMIT %s;"; params.append(limit)
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "category": r[1], "description": r[2], "amount": float(r[3] or 0),
             "expense_date": r[4], "vendor": r[5], "payment_mode": r[6],
             "receipt_no": r[7], "note": r[8], "created_at": r[9]} for r in rows]

def get_expense(eid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, category, description, amount, expense_date, vendor, payment_mode, receipt_no, note, created_at FROM expenses WHERE id=%s;", (eid,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    keys = ["id","category","description","amount","expense_date","vendor",
            "payment_mode","receipt_no","note","created_at"]
    d = dict(zip(keys, row)); d["amount"] = float(d["amount"] or 0); return d

def update_expense(eid, data):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE expenses SET category=%s, description=%s, amount=%s, expense_date=%s, vendor=%s, payment_mode=%s, receipt_no=%s, note=%s WHERE id=%s RETURNING id;",
                (data["category"], data.get("description") or None, float(data["amount"]),
                 data.get("expense_date") or None, data.get("vendor") or None,
                 data.get("payment_mode") or "cash", data.get("receipt_no") or None,
                 data.get("note") or None, eid))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def delete_expense(eid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM expenses WHERE id=%s;", (eid,))
    conn.commit(); cur.close(); conn.close()

def get_expense_summary(month):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT category, COUNT(*), SUM(amount) FROM expenses WHERE TO_CHAR(expense_date, 'YYYY-MM')=%s GROUP BY category ORDER BY 3 DESC;", (month,))
    rows = cur.fetchall(); cur.close(); conn.close()
    cats = [{"category": r[0], "count": r[1], "total": float(r[2] or 0)} for r in rows]
    return {"categories": cats, "total": sum(c["total"] for c in cats), "count": len(cats)}

def get_pnl(month):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COALESCE(SUM(amount), 0), COUNT(*) FROM fee_payments WHERE month=%s;", (month,))
    fee_row = cur.fetchone(); fees_collected, fee_count = float(fee_row[0] or 0), fee_row[1] or 0
    cur.execute("SELECT COALESCE(SUM(net_amount) FILTER (WHERE status='paid'), 0), COALESCE(SUM(net_amount) FILTER (WHERE status='pending'), 0), COUNT(*) FILTER (WHERE status='paid'), COUNT(*) FILTER (WHERE status='pending') FROM salary_records WHERE month=%s;", (month,))
    sal_row = cur.fetchone(); salary_paid, salary_pending = float(sal_row[0] or 0), float(sal_row[1] or 0)
    cur.execute("SELECT COALESCE(SUM(amount), 0), COUNT(*) FROM expenses WHERE TO_CHAR(expense_date, 'YYYY-MM')=%s;", (month,))
    exp_row = cur.fetchone(); expenses_total, expenses_count = float(exp_row[0] or 0), exp_row[1] or 0
    cur.execute("SELECT category, SUM(amount) FROM expenses WHERE TO_CHAR(expense_date, 'YYYY-MM')=%s GROUP BY category ORDER BY 2 DESC;", (month,))
    exp_cats = [{"category": r[0], "amount": float(r[1] or 0)} for r in cur.fetchall()]
    cur.close(); conn.close()
    total_outflow = salary_paid + expenses_total; net = fees_collected - total_outflow
    return {"month": month, "fees_collected": fees_collected, "fee_count": fee_count,
            "salary_paid": salary_paid, "salary_pending": salary_pending,
            "salary_paid_count": sal_row[2] or 0, "salary_pending_count": sal_row[3] or 0,
            "expenses_total": expenses_total, "expenses_count": expenses_count,
            "expense_categories": exp_cats, "total_outflow": total_outflow,
            "net": net, "profit": net >= 0}

def get_expense_monthly_trend(months=6):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT TO_CHAR(expense_date, 'YYYY-MM'), SUM(amount) FROM expenses WHERE expense_date >= CURRENT_DATE - INTERVAL '%s months' GROUP BY 1 ORDER BY 1;", (months,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"label": r[0], "value": float(r[1] or 0)} for r in rows]

def count_expenses_this_month():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE TO_CHAR(expense_date, 'YYYY-MM') = TO_CHAR(NOW(), 'YYYY-MM');")
    n = float(cur.fetchone()[0] or 0); cur.close(); conn.close(); return n

# ============================================================
# SECTION 20 — CERTIFICATES
# ============================================================
def _build_default_body(cert_type, student):
    tpl = CERT_TEMPLATES.get(cert_type, "")
    if not tpl: return ""
    return tpl.format(name=student.get("name",""),
        parent_name=student.get("parent_name") or "___",
        class_name=student.get("class_name") or "___",
        section=f"-{student.get('section')}" if student.get("section") else "",
        roll=student.get("roll_no") or "___",
        ay=_academic_year_for_cert())

def _generate_cert_no(cert_type):
    year = datetime.now().year
    prefix = "".join([w[0] for w in cert_type.split()[:2]]).upper() or "CERT"
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM certificates WHERE cert_type=%s AND EXTRACT(YEAR FROM created_at)=%s;", (cert_type, year))
    n = (cur.fetchone()[0] or 0) + 1
    cur.close(); conn.close(); return f"{prefix}-{year}-{n:04d}"

def create_certificate(student_id, cert_type, body, remarks, admin_id, issue_date=None):
    row = get_student(student_id)
    if not row: raise ValueError("Student nahi mila")
    keys = ["id","name","roll_no","class_name","section","gender","dob",
            "parent_name","parent_phone","address","admission_date",
            "status","created_at","photo_url"]
    student = dict(zip(keys, row))
    if not body or not body.strip(): body = _build_default_body(cert_type, student)
    conn = get_conn(); cur = conn.cursor()
    cert_no = _generate_cert_no(cert_type)
    for _ in range(6):
        try:
            cur.execute("INSERT INTO certificates (student_id, cert_type, cert_no, issue_date, body, remarks, issued_by) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id, cert_no;",
                        (student_id, cert_type, cert_no, issue_date or None, body, remarks or None, admin_id))
            res = cur.fetchone(); conn.commit(); cur.close(); conn.close()
            return {"id": res[0], "cert_no": res[1]}
        except Exception:
            conn.rollback()
            cert_no = _generate_cert_no(cert_type) + f"-{_random.randint(1,9)}"
    cur.close(); conn.close()
    raise RuntimeError("Certificate number generate nahi hua")

def get_certificates(cert_type=None, search=None, limit=200):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT c.id, c.student_id, c.cert_type, c.cert_no, c.issue_date, c.created_at, s.name, s.roll_no, s.class_name, s.section FROM certificates c JOIN students s ON s.id = c.student_id WHERE 1=1"
    params = []
    if cert_type: q += " AND c.cert_type=%s"; params.append(cert_type)
    if search:
        q += " AND (s.name ILIKE %s OR c.cert_no ILIKE %s)"
        like = f"%{search}%"; params += [like, like]
    q += " ORDER BY c.created_at DESC LIMIT %s;"; params.append(limit)
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "student_id": r[1], "cert_type": r[2], "cert_no": r[3],
             "issue_date": r[4], "created_at": r[5], "student_name": r[6],
             "roll": r[7], "class_name": r[8], "section": r[9]} for r in rows]

def get_certificate(cid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT c.id, c.student_id, c.cert_type, c.cert_no, c.issue_date, c.body, c.remarks, c.created_at, s.name, s.roll_no, s.class_name, s.section, s.parent_name, s.parent_phone, s.dob, s.admission_date FROM certificates c JOIN students s ON s.id = c.student_id WHERE c.id=%s;", (cid,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    keys = ["id","student_id","cert_type","cert_no","issue_date","body","remarks",
            "created_at","name","roll","class_name","section","parent_name",
            "parent_phone","dob","admission_date"]
    return dict(zip(keys, row))

def delete_certificate(cid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM certificates WHERE id=%s;", (cid,))
    conn.commit(); cur.close(); conn.close()

def count_certificates_this_month():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM certificates WHERE TO_CHAR(created_at, 'YYYY-MM') = TO_CHAR(NOW(), 'YYYY-MM');")
    n = cur.fetchone()[0]; cur.close(); conn.close(); return n

# ============================================================
# SECTION 21 — EVENTS
# ============================================================
def create_event(data, admin_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO events (title, description, event_type, start_date, end_date, start_time, end_time, venue, target_class, is_public, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                (data["title"], data.get("description") or None,
                 data.get("event_type") or "other", data["start_date"],
                 data.get("end_date") or data["start_date"],
                 data.get("start_time") or None, data.get("end_time") or None,
                 data.get("venue") or None, data.get("target_class") or None,
                 _to_bool(data.get("is_public")), admin_id))
    eid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return eid

def get_events(month=None, event_type=None, upcoming_only=False, limit=200):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, title, description, event_type, start_date, end_date, start_time, end_time, venue, target_class, is_public, created_at FROM events WHERE 1=1"
    params = []
    if month:
        q += " AND (TO_CHAR(start_date, 'YYYY-MM')=%s OR TO_CHAR(end_date, 'YYYY-MM')=%s)"
        params += [month, month]
    if event_type: q += " AND event_type=%s"; params.append(event_type)
    if upcoming_only: q += " AND (COALESCE(end_date, start_date) >= CURRENT_DATE)"
    q += " ORDER BY start_date ASC, start_time ASC NULLS FIRST LIMIT %s;"; params.append(limit)
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "title": r[1], "description": r[2], "event_type": r[3],
             "start_date": r[4], "end_date": r[5], "start_time": r[6],
             "end_time": r[7], "venue": r[8], "target_class": r[9],
             "is_public": r[10], "created_at": r[11]} for r in rows]

def get_event(eid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, title, description, event_type, start_date, end_date, start_time, end_time, venue, target_class, is_public, created_at FROM events WHERE id=%s;", (eid,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    keys = ["id","title","description","event_type","start_date","end_date",
            "start_time","end_time","venue","target_class","is_public","created_at"]
    return dict(zip(keys, row))

def update_event(eid, data):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE events SET title=%s, description=%s, event_type=%s, start_date=%s, end_date=%s, start_time=%s, end_time=%s, venue=%s, target_class=%s, is_public=%s WHERE id=%s RETURNING id;",
                (data["title"], data.get("description") or None,
                 data.get("event_type") or "other", data["start_date"],
                 data.get("end_date") or data["start_date"],
                 data.get("start_time") or None, data.get("end_time") or None,
                 data.get("venue") or None, data.get("target_class") or None,
                 _to_bool(data.get("is_public")), eid))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def delete_event(eid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM events WHERE id=%s;", (eid,))
    conn.commit(); cur.close(); conn.close()

def get_events_for_month_grid(year, month):
    first_day = date(year, month, 1)
    last_day = (date(year+1,1,1) - timedelta(days=1)) if month == 12 else (date(year,month+1,1) - timedelta(days=1))
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, title, event_type, start_date, end_date, start_time, venue, target_class FROM events WHERE start_date <= %s AND COALESCE(end_date, start_date) >= %s ORDER BY start_date, start_time NULLS FIRST;",
                (last_day, first_day))
    rows = cur.fetchall(); cur.close(); conn.close()
    grid = {}
    for r in rows:
        s, e = r[3], r[4] or r[3]
        current = max(s, first_day); end = min(e, last_day)
        while current <= end:
            grid.setdefault(current, []).append({
                "id": r[0], "title": r[1], "type": r[2], "start_time": r[5],
                "venue": r[6], "is_multiday": s != e, "target_class": r[7]})
            current += timedelta(days=1)
    return grid

def get_upcoming_events(days=30, class_name=None, limit=10):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, title, event_type, start_date, end_date, start_time, venue FROM events WHERE COALESCE(end_date, start_date) >= CURRENT_DATE AND start_date <= CURRENT_DATE + INTERVAL '%s days' AND is_public = TRUE"
    params = [days]
    if class_name:
        q += " AND (target_class=%s OR target_class IS NULL OR target_class='')"
        params.append(class_name)
    q += " ORDER BY start_date, start_time NULLS FIRST LIMIT %s;"; params.append(limit)
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "title": r[1], "event_type": r[2], "start_date": r[3],
             "end_date": r[4], "start_time": r[5], "venue": r[6]} for r in rows]

def count_upcoming_events(days=7):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM events WHERE COALESCE(end_date, start_date) >= CURRENT_DATE AND start_date <= CURRENT_DATE + INTERVAL '%s days' AND is_public = TRUE;", (days,))
    n = cur.fetchone()[0]; cur.close(); conn.close(); return n

# ============================================================
# SECTION 22 — LIBRARY
# ============================================================
def create_book(data):
    conn = get_conn(); cur = conn.cursor()
    total = int(data.get("total_copies") or 1)
    cur.execute("INSERT INTO books (title, author, isbn, category, publisher, total_copies, available_copies, shelf_no) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                (data["title"], data.get("author") or None, data.get("isbn") or None,
                 data.get("category") or None, data.get("publisher") or None,
                 total, total, data.get("shelf_no") or None))
    bid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return bid

def get_books(search=None, category=None, only_available=False):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, title, author, isbn, category, publisher, total_copies, available_copies, shelf_no FROM books WHERE 1=1"
    params = []
    if search:
        q += " AND (title ILIKE %s OR author ILIKE %s OR isbn ILIKE %s)"
        like = f"%{search}%"; params += [like, like, like]
    if category: q += " AND category=%s"; params.append(category)
    if only_available: q += " AND available_copies > 0"
    q += " ORDER BY title;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "title": r[1], "author": r[2], "isbn": r[3],
             "category": r[4], "publisher": r[5], "total_copies": r[6],
             "available_copies": r[7], "shelf_no": r[8]} for r in rows]

def get_book(bid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, title, author, isbn, category, publisher, total_copies, available_copies, shelf_no, created_at FROM books WHERE id=%s;", (bid,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    keys = ["id","title","author","isbn","category","publisher",
            "total_copies","available_copies","shelf_no","created_at"]
    return dict(zip(keys, row))

def update_book(bid, data):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT total_copies, available_copies FROM books WHERE id=%s;", (bid,))
    row = cur.fetchone()
    if not row: cur.close(); conn.close(); return None
    old_total, old_avail = row
    new_total = int(data.get("total_copies") or old_total)
    new_available = max(new_total - (old_total - old_avail), 0)
    cur.execute("UPDATE books SET title=%s, author=%s, isbn=%s, category=%s, publisher=%s, total_copies=%s, available_copies=%s, shelf_no=%s WHERE id=%s RETURNING id;",
                (data["title"], data.get("author") or None, data.get("isbn") or None,
                 data.get("category") or None, data.get("publisher") or None,
                 new_total, new_available, data.get("shelf_no") or None, bid))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

def delete_book(bid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM book_issues WHERE book_id=%s AND status='issued';", (bid,))
    if cur.fetchone()[0] > 0:
        cur.close(); conn.close(); return False
    cur.execute("DELETE FROM books WHERE id=%s;", (bid,))
    conn.commit(); cur.close(); conn.close(); return True

def create_book_issue(book_id, student_id, due_date, note, admin_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT available_copies FROM books WHERE id=%s FOR UPDATE;", (book_id,))
    row = cur.fetchone()
    if not row or row[0] <= 0:
        cur.close(); conn.close(); raise ValueError("Book available nahi hai")
    cur.execute("SELECT 1 FROM book_issues WHERE book_id=%s AND student_id=%s AND status='issued' LIMIT 1;", (book_id, student_id))
    if cur.fetchone():
        cur.close(); conn.close(); raise ValueError("Ye student ye book already le chuka hai")
    cur.execute("INSERT INTO book_issues (book_id, student_id, due_date, note, issued_by, status) VALUES (%s,%s,%s,%s,%s,'issued') RETURNING id;",
                (book_id, student_id, due_date, note, admin_id))
    iid = cur.fetchone()[0]
    cur.execute("UPDATE books SET available_copies = available_copies - 1 WHERE id=%s;", (book_id,))
    conn.commit(); cur.close(); conn.close(); return iid

def return_book_issue(issue_id, admin_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT book_id, due_date, status FROM book_issues WHERE id=%s;", (issue_id,))
    row = cur.fetchone()
    if not row or row[2] != 'issued':
        cur.close(); conn.close(); return None
    book_id, due_date, _ = row
    today = date.today()
    fine = (today - due_date).days * LIBRARY_FINE_PER_DAY if today > due_date else 0
    cur.execute("UPDATE book_issues SET return_date=%s, fine=%s, status='returned', returned_by=%s WHERE id=%s RETURNING fine;",
                (today, fine, admin_id, issue_id))
    returned_fine = cur.fetchone()[0]
    cur.execute("UPDATE books SET available_copies = available_copies + 1 WHERE id=%s;", (book_id,))
    conn.commit(); cur.close(); conn.close()
    return {"fine": float(returned_fine or 0)}

def get_active_issues(search=None, only_overdue=False):
    today = date.today()
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT bi.id, bi.book_id, bi.student_id, bi.issue_date, bi.due_date, bi.status, b.title, b.author, s.name, s.roll_no, s.class_name, s.section, s.parent_phone FROM book_issues bi JOIN books b ON b.id = bi.book_id JOIN students s ON s.id = bi.student_id WHERE bi.status = 'issued'"
    params = []
    if search:
        q += " AND (b.title ILIKE %s OR s.name ILIKE %s)"
        like = f"%{search}%"; params += [like, like]
    if only_overdue: q += " AND bi.due_date < CURRENT_DATE"
    q += " ORDER BY bi.due_date;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    out = []
    for r in rows:
        due = r[4]
        days_overdue = (today - due).days if today > due else 0
        out.append({"id": r[0], "book_id": r[1], "student_id": r[2],
                    "issue_date": r[3], "due_date": due, "book_title": r[6],
                    "book_author": r[7], "student_name": r[8], "roll": r[9],
                    "class_name": r[10], "section": r[11], "phone": r[12],
                    "days_overdue": days_overdue,
                    "fine_est": days_overdue * LIBRARY_FINE_PER_DAY})
    return out

def get_issue_history(limit=100):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT bi.id, bi.issue_date, bi.due_date, bi.return_date, bi.fine, bi.status, b.title, s.name, s.class_name FROM book_issues bi JOIN books b ON b.id = bi.book_id JOIN students s ON s.id = bi.student_id WHERE bi.status='returned' ORDER BY bi.return_date DESC LIMIT %s;", (limit,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "issue_date": r[1], "due_date": r[2], "return_date": r[3],
             "fine": float(r[4] or 0), "status": r[5], "book_title": r[6],
             "student_name": r[7], "class_name": r[8]} for r in rows]

def get_student_library_history(student_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT bi.id, b.title, bi.issue_date, bi.due_date, bi.return_date, bi.fine, bi.status FROM book_issues bi JOIN books b ON b.id = bi.book_id WHERE bi.student_id=%s ORDER BY bi.issue_date DESC LIMIT 20;", (student_id,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "book_title": r[1], "issue_date": r[2], "due_date": r[3],
             "return_date": r[4], "fine": float(r[5] or 0), "status": r[6]} for r in rows]

def get_library_stats():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT (SELECT COUNT(*) FROM books), (SELECT COALESCE(SUM(total_copies),0) FROM books), (SELECT COUNT(*) FROM book_issues WHERE status='issued'), (SELECT COUNT(*) FROM book_issues WHERE status='issued' AND due_date < CURRENT_DATE), (SELECT COALESCE(SUM(fine),0) FROM book_issues WHERE status='returned');")
    r = cur.fetchone(); cur.close(); conn.close()
    return {"total_books": r[0] or 0, "total_copies": r[1] or 0,
            "issued_count": r[2] or 0, "overdue_count": r[3] or 0,
            "total_fine_collected": float(r[4] or 0)}

# ============================================================
# SECTION 23 — PROMOTION
# ============================================================
def get_next_class(current_class):
    if not current_class: return None
    c = str(current_class).strip()
    if c in CLASS_SEQUENCE:
        idx = CLASS_SEQUENCE.index(c)
        return CLASS_SEQUENCE[idx+1] if idx+1 < len(CLASS_SEQUENCE) else "ALUMNI"
    return None

def get_class_roster(class_name, section=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, name, roll_no, class_name, section, gender, parent_phone, status FROM students WHERE status='active' AND class_name=%s"
    params = [class_name]
    if section: q += " AND section=%s"; params.append(section)
    q += " ORDER BY section, roll_no, name;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "name": r[1], "roll": r[2], "class_name": r[3],
             "section": r[4], "gender": r[5], "phone": r[6], "status": r[7]} for r in rows]

def promote_students(student_ids, to_class, action, new_academic_year=None):
    if not student_ids: return {"updated": 0}
    conn = get_conn(); cur = conn.cursor()
    updated = 0
    try:
        if action == "promote":
            cur.execute("UPDATE students SET class_name=%s, status='active' WHERE id = ANY(%s);", (to_class, student_ids))
            updated = cur.rowcount
        elif action == "repeat":
            cur.execute("UPDATE students SET status='active' WHERE id = ANY(%s);", (student_ids,))
            updated = cur.rowcount
        elif action == "archive":
            cur.execute("UPDATE students SET status='inactive' WHERE id = ANY(%s);", (student_ids,))
            updated = cur.rowcount
        conn.commit()
    except Exception as e:
        conn.rollback(); cur.close(); conn.close(); raise e
    cur.close(); conn.close(); return {"updated": updated}

def log_promotion(from_class, to_class, academic_year, total, promoted, repeated, archived, admin_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO promotion_logs (from_class, to_class, academic_year, total_students, promoted, repeated, archived, performed_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                (from_class, to_class, academic_year, total, promoted, repeated, archived, admin_id))
    lid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return lid

def get_promotion_logs(limit=50):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, from_class, to_class, academic_year, total_students, promoted, repeated, archived, created_at FROM promotion_logs ORDER BY created_at DESC LIMIT %s;", (limit,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "from_class": r[1], "to_class": r[2], "academic_year": r[3],
             "total": r[4], "promoted": r[5], "repeated": r[6], "archived": r[7],
             "created_at": r[8]} for r in rows]

def get_class_count_summary():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COALESCE(class_name, 'Unassigned'), COUNT(*) FILTER (WHERE status='active'), COUNT(*) FILTER (WHERE status='inactive') FROM students GROUP BY class_name ORDER BY class_name NULLS LAST;")
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"class_name": r[0], "active": r[1], "inactive": r[2]} for r in rows]

# ============================================================
# SECTION 24 — TEACHERS
# ============================================================
def get_teacher_by_username(username):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT t.id, t.staff_id, t.username, t.password_hash, s.name, s.role, s.phone, s.email FROM teachers t JOIN staff s ON s.id = t.staff_id WHERE t.username=%s;", (username,))
    row = cur.fetchone(); cur.close(); conn.close(); return row

def verify_teacher(username, password):
    row = get_teacher_by_username(username)
    if not row or not check_password_hash(row[3], password): return None
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE teachers SET last_login=NOW() WHERE id=%s;", (row[0],))
    conn.commit(); cur.close(); conn.close()
    return {"id": row[0], "staff_id": row[1], "username": row[2], "name": row[4], "role": row[5]}

def get_teacher_classes(staff_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT DISTINCT class_name, section FROM timetable WHERE staff_id=%s ORDER BY class_name, section;", (staff_id,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"class_name": r[0], "section": r[1] or ''} for r in rows]

def get_teacher_today_schedule(staff_id):
    weekday = date.today().isoweekday()
    if weekday > 6: return []
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT period_no, class_name, section, subject FROM timetable WHERE staff_id=%s AND day_of_week=%s ORDER BY period_no;", (staff_id, weekday))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"period_no": r[0], "class_name": r[1], "section": r[2] or '', "subject": r[3]} for r in rows]

def get_teacher_homework(staff_id, limit=30):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT DISTINCT h.id, h.title, h.class_name, h.section, h.subject, h.due_date, h.created_at FROM homework h WHERE h.class_name IN (SELECT DISTINCT class_name FROM timetable WHERE staff_id=%s) ORDER BY h.created_at DESC LIMIT %s;",
                (staff_id, limit))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "title": r[1], "class_name": r[2], "section": r[3] or '',
             "subject": r[4], "due_date": r[5], "created_at": r[6]} for r in rows]

def create_teacher(staff_id, username, password):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO teachers (staff_id, username, password_hash) VALUES (%s,%s,%s) RETURNING id;",
                    (staff_id, username, generate_password_hash(password)))
        tid = cur.fetchone()[0]; conn.commit(); return tid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_all_teachers():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT t.id, t.username, t.last_login, s.id AS staff_id, s.name, s.role, s.phone FROM teachers t JOIN staff s ON s.id = t.staff_id ORDER BY s.name;")
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "username": r[1], "last_login": r[2], "staff_id": r[3],
             "name": r[4], "role": r[5], "phone": r[6]} for r in rows]

def delete_teacher(teacher_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM teachers WHERE id=%s;", (teacher_id,))
    conn.commit(); cur.close(); conn.close()

def reset_teacher_password(teacher_id, new_password):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE teachers SET password_hash=%s WHERE id=%s RETURNING id;",
                (generate_password_hash(new_password), teacher_id))
    res = cur.fetchone(); conn.commit(); cur.close(); conn.close(); return res[0] if res else None

# ============================================================
# SECTION 25 — MEDICAL
# ============================================================
def get_medical_record(student_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, student_id, blood_group, allergies, chronic_conditions, medications, emergency_contact_name, emergency_contact_phone, doctor_name, doctor_phone, insurance_info, notes, last_updated FROM medical_records WHERE student_id=%s;", (student_id,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    keys = ["id","student_id","blood_group","allergies","chronic_conditions",
            "medications","emergency_contact_name","emergency_contact_phone",
            "doctor_name","doctor_phone","insurance_info","notes","last_updated"]
    return dict(zip(keys, row))

def save_medical_record(student_id, data, admin_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("""INSERT INTO medical_records (student_id, blood_group, allergies, chronic_conditions, medications, emergency_contact_name, emergency_contact_phone, doctor_name, doctor_phone, insurance_info, notes, updated_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   ON CONFLICT (student_id) DO UPDATE SET
                     blood_group=EXCLUDED.blood_group, allergies=EXCLUDED.allergies,
                     chronic_conditions=EXCLUDED.chronic_conditions, medications=EXCLUDED.medications,
                     emergency_contact_name=EXCLUDED.emergency_contact_name,
                     emergency_contact_phone=EXCLUDED.emergency_contact_phone,
                     doctor_name=EXCLUDED.doctor_name, doctor_phone=EXCLUDED.doctor_phone,
                     insurance_info=EXCLUDED.insurance_info, notes=EXCLUDED.notes,
                     updated_by=EXCLUDED.updated_by, last_updated=NOW()
                   RETURNING id;""",
                (student_id, data.get("blood_group") or None,
                 data.get("allergies") or None, data.get("chronic_conditions") or None,
                 data.get("medications") or None, data.get("emergency_contact_name") or None,
                 data.get("emergency_contact_phone") or None, data.get("doctor_name") or None,
                 data.get("doctor_phone") or None, data.get("insurance_info") or None,
                 data.get("notes") or None, admin_id))
    rid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return rid

def delete_medical_record(student_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM medical_records WHERE student_id=%s;", (student_id,))
    conn.commit(); cur.close(); conn.close()

def get_vaccinations(student_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, vaccine_name, date_given, dose_no, notes, created_at FROM vaccinations WHERE student_id=%s ORDER BY date_given DESC;", (student_id,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "vaccine_name": r[1], "date_given": r[2], "dose_no": r[3],
             "notes": r[4], "created_at": r[5]} for r in rows]

def add_vaccination(student_id, vaccine_name, date_given, dose_no, notes):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO vaccinations (student_id, vaccine_name, date_given, dose_no, notes) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
                (student_id, vaccine_name, date_given, dose_no or None, notes or None))
    vid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return vid

def delete_vaccination(vid):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM vaccinations WHERE id=%s;", (vid,))
    conn.commit(); cur.close(); conn.close()

def count_students_with_medical():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM medical_records;")
    n = cur.fetchone()[0]; cur.close(); conn.close(); return n

def get_students_missing_medical(limit=50):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT s.id, s.name, s.roll_no, s.class_name, s.section FROM students s LEFT JOIN medical_records m ON m.student_id = s.id WHERE s.status='active' AND m.id IS NULL ORDER BY s.class_name, s.section, s.roll_no LIMIT %s;", (limit,))
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "name": r[1], "roll": r[2], "class_name": r[3], "section": r[4]} for r in rows]

def get_students_with_allergies():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT s.id, s.name, s.class_name, s.section, m.blood_group, m.allergies FROM medical_records m JOIN students s ON s.id = m.student_id WHERE s.status='active' AND m.allergies IS NOT NULL AND m.allergies != '' ORDER BY s.class_name, s.roll_no;")
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "name": r[1], "class_name": r[2], "section": r[3],
             "blood_group": r[4], "allergies": r[5]} for r in rows]

# ============================================================
# SECTION 26 — ALERTS
# ============================================================
def create_custom_alert(data, admin_id):
    if not data or not data.get("title"): raise ValueError("Alert title is required")
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO custom_alerts (title, message, alert_type, target, is_active, expires_at, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                    (data["title"].strip(), (data.get("message") or "").strip() or None,
                     data.get("alert_type") or "info", data.get("target") or "admin",
                     _to_bool(data.get("is_active"), default=True),
                     data.get("expires_at") or None, admin_id))
        aid = cur.fetchone()[0]; conn.commit(); return aid
    finally:
        cur.close(); conn.close()

def get_custom_alerts(active_only=True, limit=20):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = "SELECT id, title, message, alert_type, target, is_active, expires_at, created_at FROM custom_alerts"
        if active_only:
            q += " WHERE is_active=TRUE AND (expires_at IS NULL OR expires_at >= CURRENT_DATE)"
        q += " ORDER BY created_at DESC LIMIT %s;"
        cur.execute(q, (limit,)); rows = cur.fetchall()
        return [{"id": r[0], "title": r[1], "message": r[2], "alert_type": r[3],
                 "target": r[4], "is_active": r[5], "expires_at": r[6],
                 "created_at": r[7]} for r in rows]
    finally:
        cur.close(); conn.close()

def toggle_custom_alert(aid, is_active):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE custom_alerts SET is_active=%s WHERE id=%s;", (_to_bool(is_active), aid))
        conn.commit()
    finally:
        cur.close(); conn.close()

def delete_custom_alert(aid):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM custom_alerts WHERE id=%s;", (aid,))
        conn.commit()
    finally:
        cur.close(); conn.close()

def get_computed_alerts():
    from flask import url_for
    conn = get_conn(); cur = conn.cursor()
    try:
        month = date.today().strftime("%Y-%m"); alerts = []
        def get_url(endpoint, **kwargs):
            try: return url_for(endpoint, **kwargs)
            except Exception: return "#"
        cur.execute("SELECT COUNT(*) FROM (SELECT s.id FROM students s LEFT JOIN (SELECT class_name, SUM(amount) AS total FROM fee_structure GROUP BY class_name) fs ON fs.class_name = s.class_name LEFT JOIN (SELECT student_id, SUM(amount) AS paid FROM fee_payments WHERE month=%s GROUP BY student_id) fp ON fp.student_id = s.id WHERE s.status='active' AND COALESCE(fs.total,0) > COALESCE(fp.paid,0)) t;", (month,))
        fd_count = cur.fetchone()[0] or 0
        if fd_count > 0:
            alerts.append({"type":"danger","icon":"💰","title":f"{fd_count} students ki fees pending",
                           "message":f"{month} ke liye fee defaulters hain",
                           "link":get_url("reports.defaulters", month=month),"count":fd_count})
        cur.execute("SELECT COUNT(*) FROM (SELECT student_id, ROUND((COUNT(*) FILTER (WHERE status='present') * 100.0 / NULLIF(COUNT(*),0))::numeric, 1) AS pct, COUNT(*) FROM attendance WHERE TO_CHAR(date, 'YYYY-MM')=%s GROUP BY student_id HAVING COUNT(*) >= 5 AND (COUNT(*) FILTER (WHERE status='present') * 100.0 / NULLIF(COUNT(*),0)) < 75) t;", (month,))
        att_count = cur.fetchone()[0] or 0
        if att_count > 0:
            alerts.append({"type":"warning","icon":"📊","title":f"{att_count} students ki attendance <75%",
                           "message":f"{month} mein low attendance wale students",
                           "link":get_url("reports.attendance", month=month),"count":att_count})
        cur.execute("SELECT COUNT(*) FROM book_issues WHERE status='issued' AND due_date < CURRENT_DATE;")
        lib_count = cur.fetchone()[0] or 0
        if lib_count > 0:
            alerts.append({"type":"danger","icon":"📚","title":f"{lib_count} overdue library books",
                           "message":"Books due date cross kar chuki hain",
                           "link":get_url("library.active_issues", overdue="1"),"count":lib_count})
        cur.execute("SELECT COUNT(*) FROM salary_records WHERE month=%s AND status='pending';", (month,))
        sal_count = cur.fetchone()[0] or 0
        if sal_count > 0:
            alerts.append({"type":"warning","icon":"💵","title":f"{sal_count} pending salaries",
                           "message":f"{month} ke salary records pending hain",
                           "link":get_url("salary.index", month=month),"count":sal_count})
        cur.execute("SELECT COUNT(*) FROM events WHERE COALESCE(end_date, start_date) >= CURRENT_DATE AND start_date <= CURRENT_DATE + INTERVAL '7 days' AND is_public = TRUE;")
        evt_count = cur.fetchone()[0] or 0
        if evt_count > 0:
            alerts.append({"type":"info","icon":"📅","title":f"{evt_count} events in next 7 days",
                           "message":"Upcoming school events",
                           "link":get_url("events.index"),"count":evt_count})
        cur.execute("SELECT COUNT(*) FROM homework WHERE created_at > NOW() - INTERVAL '3 days';")
        hw_count = cur.fetchone()[0] or 0
        if hw_count > 0:
            alerts.append({"type":"info","icon":"📝","title":f"{hw_count} homework assigned recently",
                           "message":"Last 3 days ka homework",
                           "link":get_url("homework.index"),"count":hw_count})
        return alerts
    finally:
        cur.close(); conn.close()

def count_active_alerts():
    total = 0
    try: total += len(get_computed_alerts())
    except Exception: pass
    try: total += len(get_custom_alerts(active_only=True, limit=100))
    except Exception: pass
    return total

# ============================================================
# SECTION 27 — HOSTEL
# ============================================================
def get_student_hostel(student_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT a.id, a.room_id, a.check_in, a.status, r.room_no, r.floor, r.room_type, r.monthly_fee, h.id AS hostel_id, h.name AS hostel_name, h.warden_name, h.warden_phone FROM hostel_allocations a LEFT JOIN hostel_rooms r ON r.id = a.room_id LEFT JOIN hostels h ON h.id = r.hostel_id WHERE a.student_id=%s AND a.status='active';", (student_id,))
    row = cur.fetchone(); cur.close(); conn.close()
    if not row: return None
    return {"id": row[0], "room_id": row[1], "check_in": row[2], "room_no": row[4],
            "floor": row[5], "room_type": row[6], "monthly_fee": float(row[7] or 0),
            "hostel_id": row[8], "hostel_name": row[9], "warden_name": row[10],
            "warden_phone": row[11]}

def get_hostels():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, name, warden_name, warden_phone, capacity FROM hostels ORDER BY name;")
    rows = cur.fetchall(); cur.close(); conn.close()
    return [{"id": r[0], "name": r[1], "warden_name": r[2],
             "warden_phone": r[3], "capacity": r[4]} for r in rows]

def get_hostel(hostel_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, name, warden_name, warden_phone, capacity FROM hostels WHERE id=%s;", (hostel_id,))
        row = cur.fetchone()
        return {"id": row[0], "name": row[1], "warden_name": row[2],
                "warden_phone": row[3], "capacity": row[4]} if row else None
    finally:
        cur.close(); conn.close()

def create_hostel(name, warden_name, warden_phone, capacity):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO hostels (name, warden_name, warden_phone, capacity) VALUES (%s,%s,%s,%s) RETURNING id;",
                (name, warden_name, warden_phone, capacity))
    hid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return hid

def update_hostel(hostel_id, name, warden_name, warden_phone, capacity):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE hostels SET name=%s, warden_name=%s, warden_phone=%s, capacity=%s WHERE id=%s RETURNING id;",
                    (name, warden_name, warden_phone, capacity, hostel_id))
        res = cur.fetchone(); conn.commit(); return res[0] if res else None
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def delete_hostel(hostel_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM hostels WHERE id=%s;", (hostel_id,)); conn.commit()
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_hostel_rooms(hostel_id=None):
    conn = get_conn(); cur = conn.cursor()
    q = "SELECT id, hostel_id, room_no, floor, room_type, monthly_fee, capacity, occupied FROM hostel_rooms"
    params = []
    if hostel_id: q += " WHERE hostel_id=%s"; params.append(hostel_id)
    q += " ORDER BY room_no;"
    cur.execute(q, tuple(params)); rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "hostel_id": r[1], "room_no": r[2], "floor": r[3],
             "room_type": r[4], "monthly_fee": float(r[5] or 0),
             "capacity": r[6], "occupied": r[7]} for r in rows]

def create_hostel_room(hostel_id, room_no, floor, room_type, monthly_fee, capacity):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO hostel_rooms (hostel_id, room_no, floor, room_type, monthly_fee, capacity, occupied) VALUES (%s,%s,%s,%s,%s,%s,0) RETURNING id;",
                    (hostel_id, room_no, floor, room_type, monthly_fee, capacity))
        rid = cur.fetchone()[0]; conn.commit(); return rid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_hostel_room(room_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, hostel_id, room_no, floor, room_type, monthly_fee, capacity, occupied FROM hostel_rooms WHERE id=%s;", (room_id,))
        row = cur.fetchone()
        if not row: return None
        return {"id": row[0], "hostel_id": row[1], "room_no": row[2], "floor": row[3],
                "room_type": row[4], "monthly_fee": float(row[5] or 0),
                "capacity": row[6], "occupied": row[7]}
    finally:
        cur.close(); conn.close()

def delete_hostel_room(room_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM hostel_rooms WHERE id=%s;", (room_id,)); conn.commit()
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def allocate_room(student_id, room_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO hostel_allocations (student_id, room_id, status) VALUES (%s,%s,'active');",
                    (student_id, room_id))
        cur.execute("UPDATE hostel_rooms SET occupied = occupied + 1 WHERE id=%s;", (room_id,))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def allocate_hostel(student_id, room_id): return allocate_room(student_id, room_id)

def vacate_room(student_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT room_id FROM hostel_allocations WHERE student_id=%s AND status='active';", (student_id,))
        row = cur.fetchone()
        if row:
            cur.execute("UPDATE hostel_allocations SET status='vacated' WHERE student_id=%s AND status='active';", (student_id,))
            cur.execute("UPDATE hostel_rooms SET occupied = GREATEST(occupied - 1, 0) WHERE id=%s;", (row[0],))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def vacate_hostel(student_id): return vacate_room(student_id)
def checkout_student(student_id): return vacate_room(student_id)

def get_room_inmates(room_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT s.id, s.name, s.roll_no, s.class_name, s.section, s.parent_phone, a.check_in FROM hostel_allocations a JOIN students s ON s.id = a.student_id WHERE a.room_id=%s AND a.status='active' ORDER BY s.name;", (room_id,))
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "roll_no": r[2], "class_name": r[3],
                 "section": r[4], "parent_phone": r[5], "check_in": r[6]} for r in rows]
    finally:
        cur.close(); conn.close()

def get_hostel_inmates(hostel_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT s.id, s.name, s.roll_no, s.class_name, s.section, s.parent_phone, r.room_no FROM hostel_allocations a JOIN students s ON s.id = a.student_id JOIN hostel_rooms r ON r.id = a.room_id WHERE r.hostel_id = %s AND a.status='active' ORDER BY r.room_no, s.name;", (hostel_id,))
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "roll_no": r[2], "class_name": r[3],
                 "section": r[4], "parent_phone": r[5], "room_no": r[6]} for r in rows]
    finally:
        cur.close(); conn.close()

def get_hostel_stats():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM hostels;")
        total_hostels = cur.fetchone()[0] or 0
        
        cur.execute("SELECT COUNT(*), COALESCE(SUM(capacity), 0), COALESCE(SUM(occupied), 0) FROM hostel_rooms;")
        row = cur.fetchone(); total_rooms, total_capacity, total_occupied = row[0] or 0, row[1] or 0, row[2] or 0
        
        # Monthly Revenue calculate karne ke liye naya query (fee * occupied rooms)
        cur.execute("SELECT COALESCE(SUM(monthly_fee * occupied), 0) FROM hostel_rooms;")
        monthly_revenue = float(cur.fetchone()[0] or 0)
        
        cur.execute("SELECT COUNT(*) FROM hostel_allocations WHERE status='active';")
        total_students = cur.fetchone()[0] or 0
        
        return {
            "total_hostels": total_hostels, 
            "total_rooms": total_rooms,
            "total_capacity": total_capacity, 
            "total_occupied": total_occupied,
            "available_beds": total_capacity - total_occupied,
            "total_students": total_students,
            "monthly_revenue": monthly_revenue # <--- Yeh naya field add kiya hai
        }
    finally:
        cur.close(); conn.close()
# ============================================================
# SECTION 28 — DISCOUNTS
# ============================================================
def get_discount_types(active_only=True):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = "SELECT id, name, category, discount_type, value, description, is_active FROM discount_types"
        if active_only: q += " WHERE is_active = TRUE"
        q += " ORDER BY name;"
        cur.execute(q); rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "category": r[2], "discount_type": r[3],
                 "value": float(r[4] or 0), "description": r[5],
                 "is_active": r[6]} for r in rows]
    except Exception:
        try:
            cur.execute("SELECT id, name, category, discount_type, value FROM discount_types ORDER BY name;")
            rows = cur.fetchall()
            return [{"id": r[0], "name": r[1], "category": r[2], "discount_type": r[3],
                     "value": float(r[4] or 0), "description": None,
                     "is_active": True} for r in rows]
        except Exception: return []
    finally:
        cur.close(); conn.close()

def create_discount_type(name, category, discount_type, value, description=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO discount_types (name, category, discount_type, value, description) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
                    (name, category, discount_type, value, description))
        did = cur.fetchone()[0]; conn.commit(); return did
    except Exception:
        conn.rollback()
        try:
            cur.execute("INSERT INTO discount_types (name, category, discount_type, value) VALUES (%s,%s,%s,%s) RETURNING id;",
                        (name, category, discount_type, value))
            did = cur.fetchone()[0]; conn.commit(); return did
        except Exception:
            conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def delete_discount_type(discount_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM discount_types WHERE id=%s;", (discount_id,))
        conn.commit(); return True
    except Exception as e:
        conn.rollback(); print(f"Error deleting discount type: {e}"); return False
    finally:
        cur.close(); conn.close()

def get_student_discounts(student_id, active_only=True):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = """SELECT sd.id, sd.student_id, sd.discount_type_id, sd.custom_value,
                      sd.from_date, sd.to_date, sd.reason, sd.is_active, sd.created_at,
                      dt.name, dt.category, dt.discount_type AS dtype, dt.value AS master_value
               FROM student_discounts sd
               JOIN discount_types dt ON dt.id = sd.discount_type_id
               WHERE sd.student_id=%s"""
        if active_only:
            q += " AND sd.is_active=TRUE AND (sd.to_date IS NULL OR sd.to_date >= CURRENT_DATE)"
        q += " ORDER BY sd.created_at DESC;"
        cur.execute(q, (student_id,)); rows = cur.fetchall()
        return [{"id": r[0], "student_id": r[1], "discount_type_id": r[2],
                 "custom_value": float(r[3]) if r[3] else None,
                 "from_date": r[4], "to_date": r[5], "reason": r[6],
                 "is_active": r[7], "created_at": r[8], "name": r[9],
                 "category": r[10], "dtype": r[11], "master_value": float(r[12] or 0),
                 "effective_value": float(r[3]) if r[3] else float(r[12] or 0)} for r in rows]
    except Exception:
        try:
            q2 = """SELECT sd.id, sd.student_id, sd.discount_type_id, sd.custom_value,
                           sd.reason, sd.is_active, sd.created_at,
                           dt.name, dt.discount_type, dt.value
                    FROM student_discounts sd JOIN discount_types dt ON dt.id = sd.discount_type_id
                    WHERE sd.student_id=%s"""
            if active_only: q2 += " AND sd.is_active=TRUE"
            q2 += " ORDER BY sd.created_at DESC;"
            cur.execute(q2, (student_id,)); rows = cur.fetchall()
            return [{"id": r[0], "student_id": r[1], "discount_type_id": r[2],
                     "custom_value": float(r[3]) if r[3] else None,
                     "from_date": None, "to_date": None, "reason": r[4],
                     "is_active": r[5], "created_at": r[6], "name": r[7],
                     "category": None, "dtype": r[8], "master_value": float(r[9] or 0),
                     "effective_value": float(r[3]) if r[3] else float(r[9] or 0)} for r in rows]
        except Exception: return []
    finally:
        cur.close(); conn.close()

def add_student_discount(student_id, discount_type_id, custom_value=None,
                         reason=None, from_date=None, to_date=None, admin_id=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO student_discounts (student_id, discount_type_id, custom_value, from_date, to_date, reason, is_active, created_by) VALUES (%s,%s,%s,%s,%s,%s,TRUE,%s) RETURNING id;",
                    (student_id, discount_type_id, custom_value, from_date, to_date, reason, admin_id))
        sid = cur.fetchone()[0]; conn.commit(); return sid
    except Exception:
        conn.rollback()
        cur.execute("INSERT INTO student_discounts (student_id, discount_type_id, custom_value, reason, is_active) VALUES (%s,%s,%s,%s,TRUE) RETURNING id;",
                    (student_id, discount_type_id, custom_value, reason))
        sid = cur.fetchone()[0]; conn.commit(); return sid
    finally:
        cur.close(); conn.close()

def apply_student_discount(student_id, discount_type_id, custom_value=None, reason=None):
    return add_student_discount(student_id, discount_type_id, custom_value, reason)

def delete_student_discount(student_discount_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM student_discounts WHERE id=%s;", (student_discount_id,))
        conn.commit(); return True
    except Exception as e:
        conn.rollback(); print(f"Error deleting student discount: {e}"); return False
    finally:
        cur.close(); conn.close()

def compute_student_discount(base_fee, student_id):
    applied = get_student_discounts(student_id, active_only=True)
    total_discount_amount = 0; discount_items = []
    for d in applied:
        val = d['custom_value'] if d['custom_value'] is not None else d['master_value']
        amt = (base_fee * float(val)) / 100 if d['dtype'] == 'percent' else float(val)
        total_discount_amount += amt
        discount_items.append({'name': d['name'], 'amount': amt, 'type': d['dtype'], 'value': val})
    return total_discount_amount, discount_items

def get_all_discount_summary():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT dt.name, COUNT(sd.id) as total_applied, SUM(dt.value) as total_value
                       FROM discount_types dt
                       LEFT JOIN student_discounts sd ON dt.id = sd.discount_type_id
                       GROUP BY dt.id, dt.name;""")
        rows = cur.fetchall()
        return [{"name": r[0], "total_applied": r[1], "total_value": float(r[2] or 0)} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def get_discounts_summary_for_class(class_name):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT s.name as student_name, s.roll_no, dt.name as discount_name,
                              sd.custom_value, sd.from_date, sd.to_date
                       FROM student_discounts sd
                       JOIN students s ON sd.student_id = s.id
                       JOIN discount_types dt ON sd.discount_type_id = dt.id
                       WHERE s.class_name = %s;""", (class_name,))
        rows = cur.fetchall()
        return [{"student_name": r[0], "roll_no": r[1], "discount_name": r[2],
                 "custom_value": float(r[3]) if r[3] else None,
                 "from_date": r[4], "to_date": r[5]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 29 — VISITORS
# ============================================================
def add_visitor(name, phone, purpose, person_to_meet, notes=""):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("INSERT INTO visitors (name, phone, purpose, person_to_meet, notes, check_in, status) VALUES (%s,%s,%s,%s,%s,NOW(),'in') RETURNING id;",
                (name, phone, purpose, person_to_meet, notes))
    vid = cur.fetchone()[0]; conn.commit(); cur.close(); conn.close(); return vid

def check_in_visitor(data, admin_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        badge_no = f"VIS-{datetime.now().strftime('%Y%m%d')}-{_random.randint(1000,9999)}"
        cur.execute("INSERT INTO visitors (name, phone, purpose, student_id, staff_id, notes, badge_no, admin_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                    (data.get('name'), data.get('phone'), data.get('purpose'),
                     data.get('student_id') or None, data.get('staff_id') or None,
                     data.get('notes'), badge_no, admin_id))
        vid = cur.fetchone()[0]; conn.commit()
        return {"id": vid, "badge_no": badge_no}
    except Exception as e:
        conn.rollback(); raise e
    finally:
        cur.close(); conn.close()

def checkout_visitor(visitor_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE visitors SET check_out=NOW(), status='out' WHERE id=%s;", (visitor_id,))
    conn.commit(); cur.close(); conn.close()

def check_out_visitor(visitor_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE visitors SET check_out=NOW() WHERE id=%s AND check_out IS NULL RETURNING id;", (visitor_id,))
        res = cur.fetchone(); conn.commit(); return bool(res)
    except Exception as e:
        conn.rollback(); raise e
    finally:
        cur.close(); conn.close()

def get_visitor(visitor_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT v.id, v.name, v.phone, v.purpose, v.check_in, v.check_out,
                              v.badge_no, v.notes, s.name as student_name,
                              s.class_name, st.name as staff_name
                       FROM visitors v
                       LEFT JOIN students s ON v.student_id = s.id
                       LEFT JOIN staff st ON v.staff_id = st.id
                       WHERE v.id=%s;""", (visitor_id,))
        row = cur.fetchone()
        if not row: return None
        keys = ["id","name","phone","purpose","check_in","check_out","badge_no",
                "notes","student_name","class_name","staff_name"]
        return dict(zip(keys, row))
    except Exception: return None
    finally:
        cur.close(); conn.close()

def get_visitors(date_str=None, status=None, search=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = """SELECT v.id, v.name, v.phone, v.purpose, v.check_in, v.check_out,
                      v.badge_no, s.name as student_name, s.class_name,
                      st.name as staff_name
               FROM visitors v
               LEFT JOIN students s ON v.student_id = s.id
               LEFT JOIN staff st ON v.staff_id = st.id
               WHERE 1=1"""
        params = []
        if date_str: q += " AND DATE(v.check_in) = %s"; params.append(date_str)
        if status == 'active': q += " AND v.check_out IS NULL"
        elif status == 'checked_out': q += " AND v.check_out IS NOT NULL"
        if search:
            q += " AND (v.name ILIKE %s OR v.phone ILIKE %s OR v.badge_no ILIKE %s)"
            like = f"%{search}%"; params += [like, like, like]
        q += " ORDER BY v.check_in DESC;"
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        keys = ["id","name","phone","purpose","check_in","check_out","badge_no",
                "student_name","class_name","staff_name"]
        return [dict(zip(keys, r)) for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def get_visitors_summary(date_str=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = "SELECT COUNT(*) FROM visitors WHERE 1=1"; params = []
        if date_str: q += " AND DATE(check_in) = %s"; params.append(date_str)
        cur.execute(q, tuple(params)); total = cur.fetchone()[0]
        q_active = q + " AND check_out IS NULL"
        cur.execute(q_active, tuple(params)); active = cur.fetchone()[0]
        return {"total": total, "active": active, "checked_out": total - active}
    except Exception:
        return {"total": 0, "active": 0, "checked_out": 0}
    finally:
        cur.close(); conn.close()

def get_active_visitors():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT v.id, v.name, v.phone, v.purpose, v.check_in, v.badge_no,
                              s.name as student_name
                       FROM visitors v
                       LEFT JOIN students s ON v.student_id = s.id
                       WHERE v.check_out IS NULL ORDER BY v.check_in DESC;""")
        rows = cur.fetchall()
        keys = ["id","name","phone","purpose","check_in","badge_no","student_name"]
        return [dict(zip(keys, r)) for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 30 — ONLINE PAYMENTS
# ============================================================
def get_online_payments_for_student(student_id, limit=10):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, amount, month, purpose, razorpay_payment_id, status, created_at, paid_at FROM online_payments WHERE student_id=%s AND status='paid' ORDER BY paid_at DESC LIMIT %s;",
                    (student_id, limit))
        rows = cur.fetchall()
        return [{"id": r[0], "amount": float(r[1] or 0), "month": r[2],
                 "purpose": r[3], "payment_id": r[4], "status": r[5],
                 "created_at": r[6], "paid_at": r[7]} for r in rows]
    finally:
        cur.close(); conn.close()

def create_online_payment(student_id, amount, month=None, purpose=None, razorpay_order_id=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO online_payments (student_id, amount, month, purpose, razorpay_order_id, status) VALUES (%s,%s,%s,%s,%s,'pending') RETURNING id;",
                    (student_id, amount, month, purpose, razorpay_order_id))
        pid = cur.fetchone()[0]; conn.commit(); return pid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def update_online_payment_status(payment_id, status, razorpay_payment_id=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        if status == 'paid':
            cur.execute("UPDATE online_payments SET status=%s, razorpay_payment_id=%s, paid_at=NOW() WHERE id=%s;",
                        (status, razorpay_payment_id, payment_id))
        else:
            cur.execute("UPDATE online_payments SET status=%s WHERE id=%s;", (status, payment_id))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_online_payment_by_order(order_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, student_id, amount, month, purpose, razorpay_order_id, razorpay_payment_id, status, created_at, paid_at FROM online_payments WHERE razorpay_order_id=%s LIMIT 1;", (order_id,))
        row = cur.fetchone()
        if not row: return None
        return {"id": row[0], "student_id": row[1], "amount": float(row[2] or 0),
                "month": row[3], "purpose": row[4], "order_id": row[5],
                "payment_id": row[6], "status": row[7], "created_at": row[8],
                "paid_at": row[9]}
    finally:
        cur.close(); conn.close()

def mark_online_payment_success(payment_id, razorpay_payment_id=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE online_payments SET status='paid', razorpay_payment_id=%s, paid_at=NOW() WHERE id=%s;",
                    (razorpay_payment_id, payment_id))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def mark_online_payment_failed(payment_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE online_payments SET status='failed' WHERE id=%s;", (payment_id,))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_online_payments_summary():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FILTER (WHERE status='paid'), COALESCE(SUM(amount) FILTER (WHERE status='paid'), 0), COUNT(*) FILTER (WHERE status='pending'), COALESCE(SUM(amount) FILTER (WHERE status='pending'), 0), COUNT(*) FROM online_payments;")
        row = cur.fetchone()
        return {"paid_count": row[0] or 0, "total_paid": float(row[1] or 0),
                "pending_count": row[2] or 0, "total_pending": float(row[3] or 0),
                "total_transactions": row[4] or 0}
    except Exception:
        return {"paid_count": 0, "total_paid": 0.0, "pending_count": 0,
                "total_pending": 0.0, "total_transactions": 0}
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 31 — PUBLIC CONTENT
# ============================================================
def create_enquiry(data):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO enquiries (student_name, parent_name, phone, email, class_interested, message, status) VALUES (%s,%s,%s,%s,%s,%s,'new') RETURNING id;",
                    (data.get("student_name"), data.get("parent_name"), data.get("phone"),
                     data.get("email"), data.get("class_interested"), data.get("message")))
        eid = cur.fetchone()[0]; conn.commit(); return eid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_enquiries(status=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = "SELECT id, student_name, parent_name, phone, email, class_interested, message, status, created_at FROM enquiries"
        params = []
        if status: q += " WHERE status=%s"; params.append(status)
        q += " ORDER BY created_at DESC;"
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        return [{"id": r[0], "student_name": r[1], "parent_name": r[2], "phone": r[3],
                 "email": r[4], "class_interested": r[5], "message": r[6],
                 "status": r[7], "created_at": r[8]} for r in rows]
    finally:
        cur.close(); conn.close()

def get_enquiry(enquiry_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, student_name, parent_name, phone, email, class_interested, message, status, created_at FROM enquiries WHERE id=%s;", (enquiry_id,))
        row = cur.fetchone()
        if not row: return None
        return {"id": row[0], "student_name": row[1], "parent_name": row[2],
                "phone": row[3], "email": row[4], "class_interested": row[5],
                "message": row[6], "status": row[7], "created_at": row[8]}
    finally:
        cur.close(); conn.close()

def update_enquiry_status(enquiry_id, status):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE enquiries SET status=%s WHERE id=%s;", (status, enquiry_id))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def delete_enquiry(enquiry_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM enquiries WHERE id=%s;", (enquiry_id,)); conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()
def count_new_enquiries():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM enquiries WHERE status='new';")
        count = cur.fetchone()[0]
        return count
    finally:
        cur.close(); conn.close()
def get_testimonials(limit=10):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, name, role, message, rating, is_active, created_at FROM testimonials WHERE is_active = TRUE ORDER BY created_at DESC LIMIT %s;", (limit,))
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "role": r[2], "message": r[3],
                 "rating": r[4], "is_active": r[5], "created_at": r[6]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def create_testimonial(name, role, message, rating):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO testimonials (name, role, message, rating, is_active) VALUES (%s,%s,%s,%s,TRUE) RETURNING id;",
                    (name, role, message, rating))
        tid = cur.fetchone()[0]; conn.commit(); return tid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def delete_testimonial(testimonial_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM testimonials WHERE id=%s;", (testimonial_id,)); conn.commit()
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def toggle_testimonial_public(testimonial_id, is_active):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE testimonials SET is_active=%s WHERE id=%s;", (is_active, testimonial_id))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_gallery(limit=200):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, title, image_url, description, created_at FROM gallery ORDER BY created_at DESC LIMIT %s;", (limit,))
        rows = cur.fetchall()
        return [{"id": r[0], "title": r[1], "image_url": r[2],
                 "description": r[3], "created_at": r[4]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def add_gallery_item(title, image_url, description=""):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO gallery (title, image_url, description) VALUES (%s,%s,%s) RETURNING id;",
                    (title, image_url, description))
        gid = cur.fetchone()[0]; conn.commit(); return gid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def create_gallery_item(title, image_url, description="", category="General"):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO gallery (title, image_url, description, category) VALUES (%s,%s,%s,%s) RETURNING id;",
                    (title, image_url, description, category))
        gid = cur.fetchone()[0]; conn.commit(); return gid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def delete_gallery_item(item_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM gallery WHERE id=%s;", (item_id,)); conn.commit()
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_gallery_categories():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT DISTINCT category FROM gallery WHERE category IS NOT NULL AND category != '';")
        rows = cur.fetchall()
        return [r[0] for r in rows]
    except Exception:
        return ["Events","Sports","Academics","Campus","Other"]
    finally:
        cur.close(); conn.close()

def get_public_notices(limit=5):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, title, content, created_at FROM notices WHERE is_public = TRUE AND published = TRUE ORDER BY created_at DESC LIMIT %s;", (limit,))
        rows = cur.fetchall()
        return [{"id": r[0], "title": r[1], "content": r[2], "created_at": r[3]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def get_public_events(limit=5):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, title, description, start_date, venue FROM events WHERE is_public = TRUE AND start_date >= CURRENT_DATE ORDER BY start_date ASC LIMIT %s;", (limit,))
        rows = cur.fetchall()
        return [{"id": r[0], "title": r[1], "description": r[2],
                 "event_date": r[3], "venue": r[4]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def create_contact_message(data):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO contact_messages (name, email, phone, subject, message, status) VALUES (%s,%s,%s,%s,%s,'new') RETURNING id;",
                    (data.get("name"), data.get("email"), data.get("phone"),
                     data.get("subject"), data.get("message")))
        mid = cur.fetchone()[0]; conn.commit(); return mid
    except Exception:
        conn.rollback(); return True
    finally:
        cur.close(); conn.close()

def get_contact_messages(limit=50):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, name, email, phone, subject, message, status, created_at FROM contact_messages ORDER BY created_at DESC LIMIT %s;", (limit,))
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "email": r[2], "phone": r[3],
                 "subject": r[4], "message": r[5], "status": r[6],
                 "created_at": r[7]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def get_public_stats():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM students WHERE status='active';")
        total_students = cur.fetchone()[0] or 0
        cur.execute("SELECT COUNT(*) FROM staff WHERE status='active';")
        total_staff = cur.fetchone()[0] or 0
        return {"total_students": total_students, "total_staff": total_staff}
    except Exception:
        return {"total_students": 0, "total_staff": 0}
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 32 — QR ATTENDANCE
# ============================================================
def get_student_by_qr_data(qr_data):
    conn = get_conn(); cur = conn.cursor()
    try:
        qr_data = str(qr_data).strip()
        cur.execute("SELECT id, name, roll_no, class_name, section, parent_phone FROM students WHERE (id::text = %s OR roll_no = %s) AND status='active' LIMIT 1;",
                    (qr_data, qr_data))
        row = cur.fetchone()
        if not row: return None
        return {"id": row[0], "name": row[1], "roll_no": row[2],
                "class_name": row[3], "section": row[4], "parent_phone": row[5]}
    finally:
        cur.close(); conn.close()

def get_today_attendance_status(student_id, date_str=None):
    if not date_str: date_str = date.today().isoformat()
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT status FROM attendance WHERE student_id=%s AND date=%s LIMIT 1;", (student_id, date_str))
        row = cur.fetchone(); return row[0] if row else None
    finally:
        cur.close(); conn.close()

def get_class_students_for_qr(class_name, section=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = "SELECT id, name, roll_no, class_name, section FROM students WHERE status='active' AND class_name=%s"
        params = [class_name]
        if section: q += " AND section=%s"; params.append(section)
        q += " ORDER BY section, roll_no, name;"
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "roll_no": r[2],
                 "class_name": r[3], "section": r[4]} for r in rows]
    finally:
        cur.close(); conn.close()

def get_todays_attendance_summary(date_str=None):
    if not date_str: date_str = date.today().isoformat()
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FILTER (WHERE status='present'), COUNT(*) FILTER (WHERE status='absent'), COUNT(*) FILTER (WHERE status='late'), COUNT(*) FILTER (WHERE status='leave'), COUNT(*) FROM attendance WHERE date=%s;", (date_str,))
        row = cur.fetchone()
        if not row:
            return {"present": 0, "absent": 0, "late": 0, "leave": 0, "total": 0}
        return {"present": row[0] or 0, "absent": row[1] or 0,
                "late": row[2] or 0, "leave": row[3] or 0, "total": row[4] or 0}
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 33 — AUTOMATION
# ============================================================
def get_automation_jobs():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, job_name, job_type, target, message, schedule_time, status, last_run FROM automation_jobs ORDER BY created_at DESC;")
        rows = cur.fetchall()
        return [{"id": r[0], "job_name": r[1], "job_type": r[2], "target": r[3],
                 "message": r[4], "schedule_time": r[5], "status": r[6],
                 "last_run": r[7]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def add_automation_job(job_name, job_type, target, message, schedule_time):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO automation_jobs (job_name, job_type, target, message, schedule_time, status) VALUES (%s,%s,%s,%s,%s,'active') RETURNING id;",
                    (job_name, job_type, target, message, schedule_time))
        jid = cur.fetchone()[0]; conn.commit(); return jid
    except Exception as e:
        conn.rollback(); raise e
    finally:
        cur.close(); conn.close()

def delete_automation_job(job_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM automation_jobs WHERE id=%s;", (job_id,)); conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def toggle_automation_job(job_id, status):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE automation_jobs SET status=%s WHERE id=%s;", (status, job_id))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def get_automation_settings():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT key, value FROM automation_settings;")
        rows = cur.fetchall()
        return {r[0]: r[1] for r in rows}
    except Exception: return {}
    finally:
        cur.close(); conn.close()

def update_automation_settings(key, value):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO automation_settings (key, value) VALUES (%s,%s) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value;",
                    (key, value))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def get_sms_quota_remaining():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT value FROM automation_settings WHERE key = 'sms_quota_remaining';")
        row = cur.fetchone()
        return int(row[0]) if row else 0
    except Exception: return 0
    finally:
        cur.close(); conn.close()

def start_automation_run(job_name, job_type="auto"):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO automation_runs (job_name, job_type, status, started_at) VALUES (%s,%s,'running',NOW()) RETURNING id;",
                    (job_name, job_type))
        run_id = cur.fetchone()[0]; conn.commit(); return run_id
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def complete_automation_run(run_id, status, details=""):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE automation_runs SET status=%s, details=%s, completed_at=NOW() WHERE id=%s;",
                    (status, details, run_id))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def update_last_run(job_name):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO automation_settings (key, value) VALUES (%s, NOW()::text) ON CONFLICT (key) DO UPDATE SET value = NOW()::text;",
                    (f"last_run_{job_name}",))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def get_automation_runs(limit=50):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, job_name, job_type, status, details, started_at, completed_at FROM automation_runs ORDER BY started_at DESC LIMIT %s;", (limit,))
        rows = cur.fetchall()
        return [{"id": r[0], "job_name": r[1], "job_type": r[2], "status": r[3],
                 "details": r[4], "started_at": r[5], "completed_at": r[6]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 34 — ANNUAL REPORTS
# ============================================================
def get_annual_report_data(year):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM students WHERE status='active';")
        total_students = cur.fetchone()[0] or 0
        cur.execute("SELECT COALESCE(SUM(amount), 0) FROM fee_payments WHERE month LIKE %s;", (f"{year}%",))
        total_fees = float(cur.fetchone()[0] or 0)
        cur.execute("SELECT COALESCE(SUM(net_amount), 0) FROM salary_records WHERE status='paid' AND month LIKE %s;", (f"{year}%",))
        total_salaries = float(cur.fetchone()[0] or 0)
        cur.execute("SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE TO_CHAR(expense_date, 'YYYY') = %s;", (str(year),))
        total_expenses = float(cur.fetchone()[0] or 0)
        return {"total_students": total_students, "total_fees": total_fees,
                "total_salaries": total_salaries, "total_expenses": total_expenses,
                "net_profit": total_fees - (total_salaries + total_expenses)}
    except Exception:
        return {"total_students": 0, "total_fees": 0, "total_salaries": 0,
                "total_expenses": 0, "net_profit": 0}
    finally:
        cur.close(); conn.close()

def get_annual_financial_summary(year):
    conn = get_conn(); cur = conn.cursor()
    try:
        year_str = str(year)
        cur.execute("SELECT COALESCE(SUM(amount), 0) FROM fee_payments WHERE month LIKE %s;", (f"{year_str}-%",))
        fees_collected = float(cur.fetchone()[0] or 0)
        cur.execute("SELECT COALESCE(SUM(net_amount), 0) FROM salary_records WHERE status='paid' AND month LIKE %s;", (f"{year_str}-%",))
        salaries_paid = float(cur.fetchone()[0] or 0)
        cur.execute("SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE TO_CHAR(expense_date, 'YYYY') = %s;", (year_str,))
        expenses_total = float(cur.fetchone()[0] or 0)
        total_outflow = salaries_paid + expenses_total; net_profit = fees_collected - total_outflow
        return {"year": year, "fees_collected": fees_collected,
                "salaries_paid": salaries_paid, "expenses_total": expenses_total,
                "total_outflow": total_outflow, "net_profit": net_profit,
                "profit": net_profit >= 0}
    finally:
        cur.close(); conn.close()

def get_annual_student_summary(year):
    conn = get_conn(); cur = conn.cursor()
    try:
        year_str = str(year)
        cur.execute("SELECT COUNT(*) FROM students WHERE status='active';")
        total_active = cur.fetchone()[0] or 0
        cur.execute("SELECT COUNT(*) FROM students WHERE TO_CHAR(admission_date, 'YYYY') = %s;", (year_str,))
        new_admissions = cur.fetchone()[0] or 0
        cur.execute("SELECT gender, COUNT(*) FROM students WHERE status='active' GROUP BY gender;")
        gender_counts = {row[0] or 'Unknown': row[1] for row in cur.fetchall()}
        return {"year": year, "total_active_students": total_active,
                "new_admissions": new_admissions, "gender_distribution": gender_counts}
    finally:
        cur.close(); conn.close()

def get_annual_academic_summary(year):
    conn = get_conn(); cur = conn.cursor()
    try:
        year_str = str(year)
        cur.execute("SELECT COUNT(*) FROM exams WHERE TO_CHAR(exam_date, 'YYYY') = %s;", (year_str,))
        total_exams = cur.fetchone()[0] or 0
        cur.execute("SELECT COUNT(*) FILTER (WHERE status='present'), COUNT(*) FILTER (WHERE status IN ('present','absent','late','leave')) FROM attendance WHERE TO_CHAR(date, 'YYYY') = %s;", (year_str,))
        row = cur.fetchone(); present, total_att = row[0] or 0, row[1] or 0
        att_percent = round((present / total_att * 100), 1) if total_att > 0 else 0
        cur.execute("SELECT COUNT(*) FROM marks m JOIN exams e ON e.id = m.exam_id WHERE TO_CHAR(e.exam_date, 'YYYY') = %s;", (year_str,))
        total_marks_entries = cur.fetchone()[0] or 0
        return {"year": year, "total_exams": total_exams,
                "overall_attendance_percent": att_percent,
                "total_marks_entries": total_marks_entries}
    finally:
        cur.close(); conn.close()

def get_annual_attendance_summary(year):
    conn = get_conn(); cur = conn.cursor()
    try:
        year_str = str(year)
        cur.execute("SELECT COUNT(*) FILTER (WHERE status='present'), COUNT(*) FILTER (WHERE status='absent'), COUNT(*) FILTER (WHERE status='late'), COUNT(*) FILTER (WHERE status='leave'), COUNT(*) FROM attendance WHERE TO_CHAR(date, 'YYYY') = %s;", (year_str,))
        row = cur.fetchone()
        if not row or row[4] == 0:
            return {"year": year, "present": 0, "absent": 0, "late": 0,
                    "leave": 0, "total": 0, "percent": 0}
        present, late, total = row[0] or 0, row[2] or 0, row[4] or 0
        percent = round(((present + late * 0.5) / total) * 100, 1) if total > 0 else 0
        return {"year": year, "present": present, "absent": row[1] or 0,
                "late": late, "leave": row[3] or 0, "total": total, "percent": percent}
    finally:
        cur.close(); conn.close()

def get_annual_fee_defaulters_summary(year):
    conn = get_conn(); cur = conn.cursor()
    try:
        year_str = str(year)
        cur.execute("SELECT COUNT(*), COALESCE(SUM(pending), 0) FROM (SELECT b.student_id, MAX(b.total_amount) - COALESCE((SELECT SUM(amount) FROM fee_payments WHERE student_id=b.student_id AND month LIKE %s), 0) AS pending FROM bills b WHERE b.month LIKE %s GROUP BY b.student_id) t WHERE pending > 0;",
                    (f"{year_str}-%", f"{year_str}-%"))
        row = cur.fetchone()
        return {"year": year, "total_defaulters": row[0] or 0,
                "total_pending_amount": float(row[1] or 0)}
    finally:
        cur.close(); conn.close()

def get_annual_fee_collection_summary(year):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COALESCE(SUM(amount), 0), COUNT(*) FROM fee_payments WHERE month LIKE %s;", (f"{str(year)}-%",))
        row = cur.fetchone()
        return {"year": year, "total_collected": float(row[0] or 0),
                "total_transactions": row[1] or 0}
    finally:
        cur.close(); conn.close()

def get_annual_expense_summary(year):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT category, SUM(amount) FROM expenses WHERE TO_CHAR(expense_date, 'YYYY') = %s GROUP BY category ORDER BY 2 DESC;", (str(year),))
        rows = cur.fetchall()
        cats = [{"category": r[0], "amount": float(r[1] or 0)} for r in rows]
        return {"year": year, "total_expense": sum(c["amount"] for c in cats),
                "categories": cats}
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 35 — LEAVE MANAGEMENT
# ============================================================
def get_leave_types():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, name, max_days_per_year, is_paid FROM leave_types ORDER BY name;")
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "max_days": r[2], "is_paid": r[3]} for r in rows]
    except Exception:
        return [{"id": 1, "name": "Casual Leave", "max_days": 12, "is_paid": True},
                {"id": 2, "name": "Sick Leave", "max_days": 10, "is_paid": True}]
    finally:
        cur.close(); conn.close()

def count_working_days(start_date, end_date):
    if isinstance(start_date, str): start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
    if isinstance(end_date, str): end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
    if start_date > end_date: return 0
    days = 0; current = start_date
    while current <= end_date:
        if current.weekday() != 6: days += 1
        current += timedelta(days=1)
    return days

def create_leave_application(staff_id, leave_type_id, start_date, end_date, reason):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT name FROM leave_types WHERE id=%s;", (leave_type_id,))
        lt_row = cur.fetchone()
        leave_type_name = lt_row[0] if lt_row else str(leave_type_id)
        days = count_working_days(start_date, end_date)
        cur.execute("INSERT INTO staff_leaves (staff_id, leave_type, start_date, end_date, reason, status) VALUES (%s,%s,%s,%s,%s,'pending') RETURNING id;",
                    (staff_id, leave_type_name, start_date, end_date, reason))
        lid = cur.fetchone()[0]; conn.commit()
        return {"id": lid, "days": days}
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def apply_leave(staff_id, leave_type, start_date, end_date, reason):
    return create_leave_application(staff_id, leave_type, start_date, end_date, reason)

def get_leave_applications(staff_id=None, status=None, limit=100):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = "SELECT l.id, l.staff_id, s.name, l.leave_type, l.start_date, l.end_date, l.reason, l.status, l.created_at FROM staff_leaves l JOIN staff s ON s.id = l.staff_id WHERE 1=1"
        params = []
        if staff_id: q += " AND l.staff_id=%s"; params.append(staff_id)
        if status: q += " AND l.status=%s"; params.append(status)
        q += " ORDER BY l.created_at DESC LIMIT %s;"; params.append(limit)
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        return [{"id": r[0], "staff_id": r[1], "name": r[2], "leave_type": r[3],
                 "start_date": r[4], "end_date": r[5], "reason": r[6],
                 "status": r[7], "created_at": r[8]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def get_leaves(staff_id=None, status=None):
    return get_leave_applications(staff_id, status)

def get_leave_application(leave_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT l.id, l.staff_id, s.name, l.leave_type, l.start_date, l.end_date, l.reason, l.status, l.created_at FROM staff_leaves l JOIN staff s ON s.id = l.staff_id WHERE l.id = %s;", (leave_id,))
        row = cur.fetchone()
        if not row: return None
        return {"id": row[0], "staff_id": row[1], "name": row[2], "leave_type": row[3],
                "start_date": row[4], "end_date": row[5], "reason": row[6],
                "status": row[7], "created_at": row[8]}
    except Exception: return None
    finally:
        cur.close(); conn.close()

def approve_leave(leave_id, admin_id, note=""):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE staff_leaves SET status='approved', admin_note=%s WHERE id=%s AND status='pending' RETURNING staff_id, start_date, end_date;",
                    (note, leave_id))
        row = cur.fetchone()
        if not row: return {"ok": False, "error": "already reviewed"}
        staff_id, start_date, end_date = row
        cur.execute("""INSERT INTO staff_attendance (staff_id, date, status)
                       SELECT %s, date_val, 'leave' FROM generate_series(%s::date, %s::date, interval '1 day') AS date_val
                       WHERE EXTRACT(DOW FROM date_val) != 0
                       ON CONFLICT (staff_id, date) DO UPDATE SET status='leave';""",
                    (staff_id, start_date, end_date))
        conn.commit(); return {"ok": True}
    except Exception as e:
        conn.rollback(); return {"ok": False, "error": str(e)}
    finally:
        cur.close(); conn.close()

def reject_leave(leave_id, admin_id, note=""):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE staff_leaves SET status='rejected', admin_note=%s WHERE id=%s AND status='pending';",
                    (note, leave_id))
        conn.commit(); return cur.rowcount > 0
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def cancel_leave(leave_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE staff_leaves SET status='cancelled' WHERE id=%s AND status='pending';", (leave_id,))
        conn.commit(); return cur.rowcount > 0
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def update_leave_status(leave_id, status):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE staff_leaves SET status=%s WHERE id=%s;", (status, leave_id))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def delete_leave(leave_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM staff_leaves WHERE id=%s;", (leave_id,))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_pending_leave_count():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM staff_leaves WHERE status='pending';")
        return cur.fetchone()[0] or 0
    except Exception: return 0
    finally:
        cur.close(); conn.close()

def get_staff_leave_summary(staff_id, year):
    conn = get_conn(); cur = conn.cursor()
    try:
        balance = get_or_init_leave_balance(staff_id, year)
        cur.execute("SELECT COUNT(*) FROM staff_leaves WHERE staff_id=%s AND status='approved' AND EXTRACT(YEAR FROM start_date) = %s;",
                    (staff_id, year))
        approved_count = cur.fetchone()[0] or 0
        return {"total_allowed": balance.get("total", 12),
                "used": balance.get("used", 0) + approved_count,
                "remaining": balance.get("remaining", 12) - approved_count}
    except Exception:
        return {"total_allowed": 12, "used": 0, "remaining": 12}
    finally:
        cur.close(); conn.close()

def get_leave_applications_for_staff(staff_id, limit=30):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, leave_type, start_date, end_date, reason, status, created_at FROM staff_leaves WHERE staff_id=%s ORDER BY created_at DESC LIMIT %s;",
                    (staff_id, limit))
        rows = cur.fetchall()
        return [{"id": r[0], "leave_type": r[1], "start_date": r[2],
                 "end_date": r[3], "reason": r[4], "status": r[5],
                 "created_at": r[6]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def get_or_init_leave_balance(staff_id, year=None):
    if not year: year = date.today().year
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, total_leaves, used_leaves FROM leave_balances WHERE staff_id=%s AND year=%s;", (staff_id, year))
        row = cur.fetchone()
        if row:
            return {"id": row[0], "staff_id": staff_id, "year": year,
                    "total": row[1], "used": row[2], "remaining": row[1] - row[2]}
        cur.execute("INSERT INTO leave_balances (staff_id, year, total_leaves, used_leaves) VALUES (%s,%s,12,0) RETURNING id;",
                    (staff_id, year))
        new_id = cur.fetchone()[0]; conn.commit()
        return {"id": new_id, "staff_id": staff_id, "year": year,
                "total": 12, "used": 0, "remaining": 12}
    except Exception:
        conn.rollback()
        return {"staff_id": staff_id, "year": year, "total": 12, "used": 0, "remaining": 12}
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 36 — STAFF ATTENDANCE (daily)
# ============================================================
def get_staff_attendance_for_date(date_str, role=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        # Base query
        query = "SELECT s.id, s.name, s.role, sa.status, sa.check_in, sa.check_out FROM staff s LEFT JOIN staff_attendance sa ON sa.staff_id = s.id AND sa.date = %s WHERE s.status = 'active'"
        params = [date_str]
        
        # Agar role diya gaya hai toh query mein add karein
        if role:
            query += " AND s.role = %s"
            params.append(role)
            
        query += " ORDER BY s.role, s.name;"
        
        cur.execute(query, tuple(params))
        rows = cur.fetchall()
        return [{"staff_id": r[0], "name": r[1], "role": r[2],
                 "status": r[3] or "unmarked", "check_in": r[4],
                 "check_out": r[5]} for r in rows]
    finally:
        cur.close(); conn.close()

def mark_staff_attendance(staff_id, date_str, status, check_in=None, check_out=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO staff_attendance (staff_id, date, status, check_in, check_out) VALUES (%s,%s,%s,%s,%s) ON CONFLICT (staff_id, date) DO UPDATE SET status=EXCLUDED.status, check_in=EXCLUDED.check_in, check_out=EXCLUDED.check_out;",
                    (staff_id, date_str, status, check_in, check_out))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def bulk_mark_staff_attendance(date_str, status, staff_ids=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        if staff_ids:
            for sid in staff_ids:
                cur.execute("INSERT INTO staff_attendance (staff_id, date, status) VALUES (%s,%s,%s) ON CONFLICT (staff_id, date) DO UPDATE SET status=EXCLUDED.status;",
                            (sid, date_str, status))
        else:
            cur.execute("INSERT INTO staff_attendance (staff_id, date, status) SELECT id, %s, %s FROM staff WHERE status='active' ON CONFLICT (staff_id, date) DO UPDATE SET status=EXCLUDED.status;",
                        (date_str, status))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def delete_staff_attendance(staff_id, date_str):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM staff_attendance WHERE staff_id=%s AND date=%s;", (staff_id, date_str))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_staff_attendance_month_matrix(month):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, name, role FROM staff WHERE status='active' ORDER BY role, name;")
        staff_list = [{"id": r[0], "name": r[1], "role": r[2]} for r in cur.fetchall()]
        cur.execute("SELECT staff_id, TO_CHAR(date, 'YYYY-MM-DD'), status FROM staff_attendance WHERE TO_CHAR(date, 'YYYY-MM') = %s;", (month,))
        attendance_data = {}
        for r in cur.fetchall():
            attendance_data.setdefault(r[0], {})[r[1]] = r[2]
        return {"staff_list": staff_list, "attendance_data": attendance_data}
    except Exception:
        return {"staff_list": [], "attendance_data": {}}
    finally:
        cur.close(); conn.close()

def get_staff_attendance_today_summary(date_str=None):
    if not date_str: date_str = date.today().isoformat()
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FILTER (WHERE status='present'), COUNT(*) FILTER (WHERE status='absent'), COUNT(*) FILTER (WHERE status='half_day'), COUNT(*) FILTER (WHERE status='leave'), COUNT(*) FILTER (WHERE status='holiday'), COUNT(*) FROM staff_attendance WHERE date=%s;", (date_str,))
        row = cur.fetchone()
        if not row:
            return {"present": 0, "absent": 0, "half_day": 0,
                    "leave": 0, "holiday": 0, "total": 0}
        return {"present": row[0] or 0, "absent": row[1] or 0,
                "half_day": row[2] or 0, "leave": row[3] or 0,
                "holiday": row[4] or 0, "total": row[5] or 0}
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 37 — ADVANCES (unified)
# ============================================================
def create_advance(staff_id, amount, reason="", advance_type="advance",
                   advance_date=None, status="active"):
    conn = get_conn(); cur = conn.cursor()
    try:
        try:
            cur.execute("INSERT INTO advances (staff_id, amount, remaining_amount, reason, advance_type, status, advance_date) VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id;",
                        (staff_id, amount, amount, reason, advance_type, status, advance_date))
        except Exception:
            conn.rollback()
            cur.execute("INSERT INTO advances (staff_id, amount, remaining_amount, reason, advance_type, status) VALUES (%s,%s,%s,%s,%s,'active') RETURNING id;",
                        (staff_id, amount, amount, reason, advance_type))
        aid = cur.fetchone()[0]; conn.commit(); return aid
    except Exception as e:
        conn.rollback(); raise e
    finally:
        cur.close(); conn.close()

def get_advance(advance_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT a.id, a.staff_id, s.name, a.amount, a.remaining_amount, a.reason, a.advance_type, a.status, a.created_at FROM advances a JOIN staff s ON a.staff_id = s.id WHERE a.id = %s;", (advance_id,))
        row = cur.fetchone()
        if not row: return None
        return {"id": row[0], "staff_id": row[1], "staff_name": row[2],
                "amount": float(row[3] or 0), "remaining_amount": float(row[4] or 0),
                "reason": row[5], "advance_type": row[6], "status": row[7],
                "created_at": row[8]}
    finally:
        cur.close(); conn.close()

def get_advances(status=None, staff_id=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = "SELECT a.id, a.staff_id, s.name, a.amount, a.remaining_amount, a.reason, a.advance_type, a.status, a.created_at FROM advances a JOIN staff s ON a.staff_id = s.id WHERE 1=1"
        params = []
        if status and status != 'all': q += " AND a.status = %s"; params.append(status)
        if staff_id: q += " AND a.staff_id = %s"; params.append(staff_id)
        q += " ORDER BY a.created_at DESC;"
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        return [{"id": r[0], "staff_id": r[1], "staff_name": r[2],
                 "amount": float(r[3] or 0), "remaining_amount": float(r[4] or 0),
                 "reason": r[5], "advance_type": r[6], "status": r[7],
                 "created_at": r[8]} for r in rows]
    finally:
        cur.close(); conn.close()

def get_active_advance(staff_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, staff_id, amount, remaining_amount, reason, advance_type, status FROM advances WHERE staff_id = %s AND status = 'active' AND remaining_amount > 0 ORDER BY created_at ASC;", (staff_id,))
        rows = cur.fetchall()
        return [{"id": r[0], "staff_id": r[1], "amount": float(r[2] or 0),
                 "remaining": float(r[3] or 0), "reason": r[4],
                 "advance_type": r[5], "status": r[6]} for r in rows]
    finally:
        cur.close(); conn.close()

def get_advance_repayments(advance_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, advance_id, amount, repayment_date, notes FROM advance_repayments WHERE advance_id = %s ORDER BY repayment_date DESC;", (advance_id,))
        rows = cur.fetchall()
        return [{"id": r[0], "advance_id": r[1], "amount": float(r[2] or 0),
                 "repayment_date": r[3], "notes": r[4]} for r in rows]
    finally:
        cur.close(); conn.close()

def record_advance_repayment(advance_id, amount, notes="",
                              month=None, salary_record_id=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        try:
            cur.execute("INSERT INTO advance_repayments (advance_id, amount, notes, repayment_date) VALUES (%s,%s,%s,CURRENT_DATE);",
                        (advance_id, amount, notes))
        except Exception:
            conn.rollback()
            cur.execute("INSERT INTO advance_repayments (advance_id, amount) VALUES (%s,%s);",
                        (advance_id, amount))
        cur.execute("UPDATE advances SET remaining_amount = remaining_amount - %s WHERE id = %s;",
                    (amount, advance_id))
        cur.execute("UPDATE advances SET status = 'completed' WHERE id = %s AND remaining_amount <= 0;",
                    (advance_id,))
        conn.commit(); return True
    except Exception as e:
        conn.rollback(); raise e
    finally:
        cur.close(); conn.close()

def cancel_advance(advance_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE advances SET status = 'cancelled' WHERE id = %s;", (advance_id,))
        conn.commit(); return True
    except Exception as e:
        conn.rollback(); raise e
    finally:
        cur.close(); conn.close()

def get_staff_advances_summary(staff_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COALESCE(SUM(amount), 0), COALESCE(SUM(amount - remaining_amount), 0), COALESCE(SUM(remaining_amount), 0) FROM advances WHERE staff_id = %s AND status != 'cancelled';",
                    (staff_id,))
        row = cur.fetchone()
        return {"total_taken": float(row[0] or 0), "total_repaid": float(row[1] or 0),
                "total_outstanding": float(row[2] or 0)}
    finally:
        cur.close(); conn.close()

def get_total_advance_outstanding():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COALESCE(SUM(remaining_amount), 0), COUNT(id) FROM advances WHERE status = 'active';")
        row = cur.fetchone()
        return {"outstanding": float(row[0] or 0), "active_count": int(row[1] or 0)}
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 38 — CHAT ADMIN HELPERS
# ============================================================
def create_message_thread(parent_id, student_id, subject, first_message, parent_name):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO message_threads (parent_id, student_id, subject, last_message_by, unread_by_admin) VALUES (%s,%s,%s,'parent',1) RETURNING id;",
                    (parent_id, student_id, subject or "General"))
        tid = cur.fetchone()[0]
        cur.execute("INSERT INTO messages (thread_id, sender_type, sender_id, sender_name, body) VALUES (%s,'parent',%s,%s,%s);",
                    (tid, parent_id, parent_name, first_message))
        conn.commit(); return tid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_thread(thread_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT t.id, t.parent_id, t.student_id, t.subject, t.status,
                              t.last_message_at, t.last_message_by,
                              t.unread_by_parent, t.unread_by_admin, t.created_at,
                              p.name AS parent_name, p.phone AS parent_phone,
                              s.name AS student_name, s.class_name, s.section
                       FROM message_threads t
                       LEFT JOIN parents p ON p.id = t.parent_id
                       LEFT JOIN students s ON s.id = t.student_id
                       WHERE t.id=%s;""", (thread_id,))
        row = cur.fetchone()
        if not row: return None
        return {"id": row[0], "parent_id": row[1], "student_id": row[2],
                "subject": row[3], "status": row[4], "last_message_at": row[5],
                "last_message_by": row[6], "unread_by_parent": row[7] or 0,
                "unread_by_admin": row[8] or 0, "created_at": row[9],
                "parent_name": row[10], "parent_phone": row[11],
                "student_name": row[12], "class_name": row[13], "section": row[14]}
    finally:
        cur.close(); conn.close()

def get_thread_messages(thread_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, sender_type, sender_id, sender_name, body, is_read, created_at FROM messages WHERE thread_id=%s ORDER BY created_at ASC;", (thread_id,))
        rows = cur.fetchall()
        return [{"id": r[0], "sender_type": r[1], "sender_id": r[2],
                 "sender_name": r[3], "body": r[4], "is_read": r[5],
                 "created_at": r[6]} for r in rows]
    finally:
        cur.close(); conn.close()

def post_message(thread_id, sender_type, sender_id, sender_name, body):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO messages (thread_id, sender_type, sender_id, sender_name, body) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
                    (thread_id, sender_type, sender_id, sender_name, body))
        mid = cur.fetchone()[0]
        if sender_type == "parent":
            cur.execute("UPDATE message_threads SET last_message_at=NOW(), last_message_by='parent', unread_by_admin = unread_by_admin + 1, status = CASE WHEN status='closed' THEN 'open' ELSE status END WHERE id=%s;", (thread_id,))
        else:
            cur.execute("UPDATE message_threads SET last_message_at=NOW(), last_message_by='admin', unread_by_parent = unread_by_parent + 1 WHERE id=%s;", (thread_id,))
        conn.commit(); return mid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def mark_thread_read(thread_id, viewer_type):
    conn = get_conn(); cur = conn.cursor()
    try:
        if viewer_type == "parent":
            cur.execute("UPDATE message_threads SET unread_by_parent=0 WHERE id=%s;", (thread_id,))
        else:
            cur.execute("UPDATE message_threads SET unread_by_admin=0 WHERE id=%s;", (thread_id,))
        cur.execute("UPDATE messages SET is_read=TRUE WHERE thread_id=%s AND sender_type != %s;",
                    (thread_id, viewer_type))
        conn.commit()
    finally:
        cur.close(); conn.close()

def get_parent_threads(parent_id, limit=50):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT t.id, t.subject, t.status, t.last_message_at, t.last_message_by,
                              t.unread_by_parent, s.name AS student_name,
                              s.class_name, s.section,
                              (SELECT body FROM messages WHERE thread_id=t.id ORDER BY created_at DESC LIMIT 1) AS last_msg
                       FROM message_threads t
                       LEFT JOIN students s ON s.id = t.student_id
                       WHERE t.parent_id=%s ORDER BY t.last_message_at DESC LIMIT %s;""",
                    (parent_id, limit))
        rows = cur.fetchall()
        return [{"id": r[0], "subject": r[1], "status": r[2],
                 "last_message_at": r[3], "last_message_by": r[4],
                 "unread_by_parent": r[5] or 0, "student_name": r[6],
                 "class_name": r[7], "section": r[8],
                 "last_msg": (r[9] or "")[:80]} for r in rows]
    finally:
        cur.close(); conn.close()

def count_unread_threads_for_parent(parent_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM message_threads WHERE parent_id=%s AND unread_by_parent > 0;", (parent_id,))
        return cur.fetchone()[0] or 0
    finally:
        cur.close(); conn.close()

def get_admin_threads():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT t.id, p.name as parent_name, t.subject, t.last_message_at,
                              t.status, t.unread_by_admin as unread_count,
                              s.name as student_name, s.class_name, s.section
                       FROM message_threads t
                       LEFT JOIN parents p ON p.id = t.parent_id
                       LEFT JOIN students s ON s.id = t.student_id
                       ORDER BY t.last_message_at DESC;""")
        rows = cur.fetchall()
        return [{"id": r[0], "parent_name": r[1] or "", "subject": r[2],
                 "last_message_at": r[3], "status": r[4],
                 "unread_count": r[5] or 0, "student_name": r[6],
                 "class_name": r[7], "section": r[8]} for r in rows]
    except Exception as e:
        print(f"Error get_admin_threads: {e}"); return []
    finally:
        cur.close(); conn.close()

def close_thread(thread_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE message_threads SET status = 'closed' WHERE id = %s;", (thread_id,))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def reopen_thread(thread_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE message_threads SET status = 'open' WHERE id = %s;", (thread_id,))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def count_unread_threads_for_admin():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM message_threads WHERE unread_by_admin > 0;")
        return cur.fetchone()[0] or 0
    except Exception: return 0
    finally:
        cur.close(); conn.close()

def create_chat_thread(parent_id, subject, first_message="", student_id=None, parent_name=""):
    if not parent_name:
        p = get_parent_info(parent_id)
        parent_name = p["name"] if p else "Parent"
    return create_message_thread(parent_id, student_id, subject or "General",
                                  first_message or "", parent_name)

# ============================================================
# SECTION 39 — ONLINE EXAMS (admin + unified helpers)
# ============================================================
def get_student_attempts(student_id, class_name=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = """SELECT e.id, e.title, e.subject, e.duration_minutes, e.total_marks,
                      e.start_date, e.end_date,
                      (SELECT id FROM online_exam_attempts a WHERE a.exam_id=e.id AND a.student_id=%s) AS attempt_id,
                      (SELECT status FROM online_exam_attempts a WHERE a.exam_id=e.id AND a.student_id=%s) AS attempt_status,
                      (SELECT score FROM online_exam_attempts a WHERE a.exam_id=e.id AND a.student_id=%s) AS score,
                      (SELECT COUNT(*) FROM online_exam_questions WHERE exam_id=e.id) AS q_count
               FROM online_exams e
               WHERE e.is_published=TRUE AND e.class_name=%s
               ORDER BY e.start_date DESC NULLS LAST, e.created_at DESC;"""
        cur.execute(q, (student_id, student_id, student_id, class_name))
        rows = cur.fetchall()
        return [{"exam_id": r[0], "title": r[1], "subject": r[2], "duration": r[3],
                 "total_marks": r[4], "start_date": r[5], "end_date": r[6],
                 "attempt_id": r[7], "attempt_status": r[8], "score": r[9],
                 "q_count": r[10] or 0} for r in rows]
    finally:
        cur.close(); conn.close()

def get_or_create_attempt(exam_id, student_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, started_at, submitted_at, score, total_marks, status FROM online_exam_attempts WHERE exam_id=%s AND student_id=%s;", (exam_id, student_id))
        row = cur.fetchone()
        if row:
            return {"id": row[0], "started_at": row[1], "submitted_at": row[2],
                    "score": row[3] or 0, "total_marks": row[4] or 0,
                    "status": row[5], "created_new": False}
        cur.execute("INSERT INTO online_exam_attempts (exam_id, student_id) VALUES (%s,%s) RETURNING id, started_at;",
                    (exam_id, student_id))
        r = cur.fetchone(); conn.commit()
        return {"id": r[0], "started_at": r[1], "submitted_at": None, "score": 0,
                "total_marks": 0, "status": "in_progress", "created_new": True}
    finally:
        cur.close(); conn.close()

def get_attempt(attempt_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT a.id, a.exam_id, a.student_id, a.started_at, a.submitted_at, a.score, a.total_marks, a.status, e.title, e.duration_minutes, e.class_name, e.subject, s.name AS student_name, s.roll_no, s.class_name AS s_class, s.section FROM online_exam_attempts a JOIN online_exams e ON e.id = a.exam_id JOIN students s ON s.id = a.student_id WHERE a.id=%s;", (attempt_id,))
        row = cur.fetchone()
        if not row: return None
        return {"id": row[0], "exam_id": row[1], "student_id": row[2],
                "started_at": row[3], "submitted_at": row[4], "score": row[5] or 0,
                "total_marks": row[6] or 0, "status": row[7], "exam_title": row[8],
                "duration": row[9], "exam_class": row[10], "subject": row[11],
                "student_name": row[12], "roll": row[13], "class_name": row[14],
                "section": row[15]}
    finally:
        cur.close(); conn.close()

def get_online_exam(eid):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, title, class_name, subject, duration_minutes, total_marks, instructions, start_date, end_date, is_published, shuffle_questions, created_at FROM online_exams WHERE id=%s;", (eid,))
        row = cur.fetchone()
        if not row: return None
        return {"id": row[0], "title": row[1], "class_name": row[2], "subject": row[3],
                "duration": row[4], "duration_minutes": row[4], "total_marks": row[5],
                "instructions": row[6], "start_date": row[7], "start_time": row[7],
                "end_date": row[8], "end_time": row[8], "is_published": row[9],
                "is_active": row[9], "shuffle_questions": row[10], "created_at": row[11]}
    finally:
        cur.close(); conn.close()

def get_exam_questions(eid, shuffle=False):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, question_no, question_text, option_a, option_b, option_c, option_d, correct_option, marks FROM online_exam_questions WHERE exam_id=%s ORDER BY question_no;", (eid,))
        rows = cur.fetchall()
        qs = []
        for r in rows:
            qs.append({"id": r[0], "exam_id": eid,
                       "q_no": r[1], "question_no": r[1],
                       "text": r[2], "question_text": r[2],
                       "a": r[3], "option_a": r[3],
                       "b": r[4], "option_b": r[4],
                       "c": r[5], "option_c": r[5],
                       "d": r[6], "option_d": r[6],
                       "correct": r[7], "correct_option": r[7],
                       "marks": r[8] or 1})
        if shuffle: _random.shuffle(qs)
        return qs
    finally:
        cur.close(); conn.close()

def submit_attempt(attempt_id, answers_dict):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT q.id, q.correct_option, q.marks FROM online_exam_questions q JOIN online_exam_attempts a ON a.exam_id = q.exam_id WHERE a.id=%s;", (attempt_id,))
        questions = {r[0]: {"correct": r[1], "marks": r[2] or 1} for r in cur.fetchall()}
        if not questions: return None
        total_score, total_marks = 0, 0
        for qid, qinfo in questions.items():
            selected = answers_dict.get(qid) or answers_dict.get(str(qid))
            is_correct = (selected == qinfo["correct"])
            if is_correct: total_score += qinfo["marks"]
            total_marks += qinfo["marks"]
            cur.execute("INSERT INTO online_exam_answers (attempt_id, question_id, selected_option, is_correct) VALUES (%s,%s,%s,%s) ON CONFLICT (attempt_id, question_id) DO UPDATE SET selected_option=EXCLUDED.selected_option, is_correct=EXCLUDED.is_correct;",
                        (attempt_id, qid, selected, is_correct))
        cur.execute("UPDATE online_exam_attempts SET submitted_at=NOW(), score=%s, total_marks=%s, status='submitted' WHERE id=%s AND status='in_progress' RETURNING id;",
                    (total_score, total_marks, attempt_id))
        res = cur.fetchone(); conn.commit()
        if not res: return None
        return {"score": total_score, "total_marks": total_marks}
    except Exception as e:
        conn.rollback(); raise e
    finally:
        cur.close(); conn.close()

def get_attempt_answers(attempt_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT a.question_id, a.selected_option, a.is_correct, q.question_no, q.question_text, q.option_a, q.option_b, q.option_c, q.option_d, q.correct_option, q.marks FROM online_exam_answers a JOIN online_exam_questions q ON q.id = a.question_id WHERE a.attempt_id=%s ORDER BY q.question_no;", (attempt_id,))
        rows = cur.fetchall()
        return [{"qid": r[0], "selected": r[1], "is_correct": r[2],
                 "q_no": r[3], "text": r[4], "a": r[5], "b": r[6],
                 "c": r[7], "d": r[8], "correct": r[9],
                 "marks": r[10] or 1} for r in rows]
    finally:
        cur.close(); conn.close()

def create_online_exam(title, class_name, subject, duration_minutes=30,
                        total_marks=100, created_by=None,
                        start_date=None, end_date=None, instructions=None,
                        is_published=False, shuffle_questions=False,
                        start_time=None, end_time=None, is_active=None):
    start_date = start_date or start_time
    end_date = end_date or end_time
    if is_active is not None: is_published = is_active
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""INSERT INTO online_exams (title, class_name, subject, duration_minutes, total_marks,
                       instructions, start_date, end_date, is_published, shuffle_questions, created_by)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;""",
                    (title, class_name, subject, duration_minutes, total_marks,
                     instructions, start_date, end_date, is_published,
                     shuffle_questions, created_by))
        eid = cur.fetchone()[0]; conn.commit(); return eid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_online_exams(class_name=None, status=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = "SELECT id, title, class_name, subject, start_date, end_date, duration_minutes, total_marks, is_published FROM online_exams WHERE 1=1"
        params = []
        if class_name: q += " AND class_name=%s"; params.append(class_name)
        if status in ('active','published'): q += " AND is_published = TRUE"
        elif status == 'draft': q += " AND is_published = FALSE"
        q += " ORDER BY start_date DESC NULLS LAST;"
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        return [{"id": r[0], "title": r[1], "class_name": r[2], "subject": r[3],
                 "start_date": r[4], "start_time": r[4], "end_date": r[5],
                 "end_time": r[5], "duration_minutes": r[6], "total_marks": r[7],
                 "is_published": r[8], "is_active": r[8]} for r in rows]
    finally:
        cur.close(); conn.close()

def update_online_exam(exam_id, title=None, start_date=None, end_date=None,
                        duration_minutes=None, total_marks=None,
                        start_time=None, end_time=None, instructions=None,
                        is_published=None, shuffle_questions=None, **kwargs):
    start_date = start_date or start_time
    end_date = end_date or end_time
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""UPDATE online_exams SET
                         title = COALESCE(%s, title),
                         start_date = COALESCE(%s, start_date),
                         end_date = COALESCE(%s, end_date),
                         duration_minutes = COALESCE(%s, duration_minutes),
                         total_marks = COALESCE(%s, total_marks),
                         instructions = COALESCE(%s, instructions),
                         is_published = COALESCE(%s, is_published),
                         shuffle_questions = COALESCE(%s, shuffle_questions)
                       WHERE id=%s;""",
                    (title, start_date, end_date, duration_minutes, total_marks,
                     instructions, is_published, shuffle_questions, exam_id))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def delete_online_exam(exam_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM online_exam_answers WHERE attempt_id IN (SELECT id FROM online_exam_attempts WHERE exam_id=%s);", (exam_id,))
        cur.execute("DELETE FROM online_exam_attempts WHERE exam_id=%s;", (exam_id,))
        cur.execute("DELETE FROM online_exam_questions WHERE exam_id=%s;", (exam_id,))
        cur.execute("DELETE FROM online_exams WHERE id=%s;", (exam_id,))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def toggle_exam_publish(exam_id, is_published):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE online_exams SET is_published = %s WHERE id = %s;",
                    (_to_bool(is_published), exam_id))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def add_exam_question(exam_id, question_text, option_a, option_b, option_c,
                       option_d, correct_option, marks=1, question_no=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        if question_no is None:
            cur.execute("SELECT COALESCE(MAX(question_no), 0) + 1 FROM online_exam_questions WHERE exam_id=%s;", (exam_id,))
            question_no = cur.fetchone()[0]
        cur.execute("""INSERT INTO online_exam_questions
                       (exam_id, question_no, question_text, option_a, option_b,
                        option_c, option_d, correct_option, marks)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;""",
                    (exam_id, question_no, question_text, option_a, option_b,
                     option_c, option_d, correct_option, marks))
        qid = cur.fetchone()[0]; conn.commit(); return qid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def delete_exam_question(question_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM online_exam_answers WHERE question_id=%s;", (question_id,))
        cur.execute("DELETE FROM online_exam_questions WHERE id=%s;", (question_id,))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def get_exam_results(exam_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT a.id, a.exam_id, a.student_id, s.name as student_name,
                              s.roll_no, a.score as marks_obtained, a.total_marks,
                              a.status, a.submitted_at
                       FROM online_exam_attempts a
                       JOIN students s ON s.id = a.student_id
                       WHERE a.exam_id=%s ORDER BY a.score DESC;""", (exam_id,))
        rows = cur.fetchall()
        return [{"id": r[0], "exam_id": r[1], "student_id": r[2],
                 "student_name": r[3], "roll_no": r[4],
                 "marks_obtained": r[5] or 0, "total_marks": r[6] or 0,
                 "status": r[7], "submitted_at": r[8]} for r in rows]
    finally:
        cur.close(); conn.close()

def get_student_year_report(student_id, academic_year):
    try:
        start, end = _academic_year_range(academic_year)
    except Exception:
        return None
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, name, roll_no, class_name, section, gender, dob, parent_name, parent_phone, address, admission_date, photo_url FROM students WHERE id=%s;", (student_id,))
        srow = cur.fetchone()
        if not srow: return None
        student = {"id": srow[0], "name": srow[1], "roll": srow[2], "class_name": srow[3],
                   "section": srow[4], "gender": srow[5], "dob": srow[6],
                   "parent_name": srow[7], "parent_phone": srow[8], "address": srow[9],
                   "admission_date": srow[10], "photo_url": srow[11]}
        class_name = student["class_name"]
        cur.execute("SELECT id, name, exam_date, subjects, max_marks FROM exams WHERE class_name=%s AND exam_date BETWEEN %s AND %s ORDER BY exam_date, id;",
                    (class_name, start, end))
        exams = [{"id": r[0], "name": r[1], "exam_date": r[2],
                  "subjects": r[3] or [], "max_marks": r[4] or 100} for r in cur.fetchall()]
        exam_results, all_subjects_set, total_obtained_all, total_max_all = [], set(), 0, 0
        for e in exams:
            cur.execute("SELECT subject, obtained FROM marks WHERE exam_id=%s AND student_id=%s;", (e["id"], student_id))
            marks = {r[0]: r[1] for r in cur.fetchall()}
            if not marks: continue
            obtained_total = sum(v for v in marks.values() if v is not None)
            max_total = e["max_marks"] * len(e["subjects"])
            pct = round((obtained_total / max_total * 100), 1) if max_total > 0 else 0
            grade = "A+" if pct>=90 else "A" if pct>=80 else "B" if pct>=70 else "C" if pct>=60 else "D" if pct>=33 else "F"
            exam_results.append({"name": e["name"], "date": e["exam_date"], "marks": marks,
                                 "obtained": obtained_total, "max": max_total,
                                 "percent": pct, "grade": grade})
            total_obtained_all += obtained_total; total_max_all += max_total
            for subj in e["subjects"]: all_subjects_set.add(subj)
        all_subjects = sorted(all_subjects_set)
        subject_averages = {}
        for subj in all_subjects:
            scores = []
            for er in exam_results:
                if subj in er["marks"] and er["marks"][subj] is not None:
                    ex = next((e for e in exams if e["name"] == er["name"]), None)
                    max_m = ex["max_marks"] if ex else 100
                    scores.append(er["marks"][subj] / max_m * 100)
            subject_averages[subj] = round(sum(scores) / len(scores), 1) if scores else None
        overall_pct = round((total_obtained_all / total_max_all * 100), 1) if total_max_all > 0 else 0
        overall_grade = "A+" if overall_pct>=90 else "A" if overall_pct>=80 else "B" if overall_pct>=70 else "C" if overall_pct>=60 else "D" if overall_pct>=33 else "F"
        cur.execute("SELECT COUNT(*) FILTER (WHERE status='present'), COUNT(*) FILTER (WHERE status='absent'), COUNT(*) FILTER (WHERE status='late'), COUNT(*) FILTER (WHERE status='leave'), COUNT(*) FROM attendance WHERE student_id=%s AND date BETWEEN %s AND %s;", (student_id, start, end))
        ar = cur.fetchone()
        att_total, att_present = ar[4] or 0, ar[0] or 0
        att_pct = round((att_present / att_total * 100), 1) if att_total > 0 else 0
        attendance = {"present": att_present, "absent": ar[1] or 0,
                      "late": ar[2] or 0, "leave": ar[3] or 0,
                      "total": att_total, "percent": att_pct}
        start_month, end_month = start.strftime("%Y-%m"), end.strftime("%Y-%m")
        cur.execute("SELECT COALESCE(SUM(total_amount), 0) FROM bills WHERE student_id=%s AND month BETWEEN %s AND %s;", (student_id, start_month, end_month))
        fee_billed = float(cur.fetchone()[0] or 0)
        cur.execute("SELECT COALESCE(SUM(amount), 0) FROM fee_payments WHERE student_id=%s AND month BETWEEN %s AND %s;", (student_id, start_month, end_month))
        fee_paid = float(cur.fetchone()[0] or 0)
        fee_cleared = (fee_paid >= fee_billed and fee_billed > 0) or fee_billed == 0
        fee_status = {"billed": fee_billed, "paid": fee_paid,
                      "pending": max(fee_billed - fee_paid, 0), "cleared": fee_cleared}
        cur.execute("SELECT s.id, COALESCE(SUM(m.obtained), 0) AS total FROM students s JOIN marks m ON m.student_id = s.id JOIN exams e ON e.id = m.exam_id WHERE s.status='active' AND s.class_name=%s AND e.exam_date BETWEEN %s AND %s GROUP BY s.id ORDER BY total DESC;",
                    (class_name, start, end))
        ranks = cur.fetchall()
        class_rank, class_total = None, len(ranks)
        for i, r in enumerate(ranks):
            if r[0] == student_id: class_rank = i + 1; break
        cur.execute("SELECT teacher_remark, principal_remark, conduct FROM report_card_remarks WHERE student_id=%s AND academic_year=%s;", (student_id, academic_year))
        rr = cur.fetchone()
        remarks = {"teacher_remark": rr[0] if rr else "",
                   "principal_remark": rr[1] if rr else "",
                   "conduct": rr[2] if rr else "Good"}
        return {"student": student, "academic_year": academic_year,
                "exams": exam_results, "all_subjects": all_subjects,
                "subject_averages": subject_averages,
                "total_obtained": total_obtained_all, "total_max": total_max_all,
                "overall_percent": overall_pct, "overall_grade": overall_grade,
                "attendance": attendance, "fee_status": fee_status,
                "class_rank": class_rank, "class_total": class_total, "remarks": remarks}
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 40 — HALL TICKET & SEATING
# ============================================================
def get_exam_students_for_tickets(exam_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT class_name, name, exam_date FROM exams WHERE id=%s;", (exam_id,))
        exam_row = cur.fetchone()
        if not exam_row: return []
        class_name, exam_title, exam_date = exam_row[0], exam_row[1], exam_row[2]
        cur.execute("""SELECT s.id, s.name, s.roll_no, s.class_name, s.section,
                              es.room_no, es.seat_no
                       FROM students s
                       LEFT JOIN exam_seating es ON es.student_id = s.id AND es.exam_id = %s
                       WHERE s.class_name = %s AND s.status = 'active'
                       ORDER BY s.roll_no ASC;""", (exam_id, class_name))
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "roll_no": r[2], "class_name": r[3],
                 "section": r[4], "exam_title": exam_title, "exam_date": exam_date,
                 "room_no": r[5], "seat_no": r[6]} for r in rows]
    except Exception as e:
        print(f"Error get_exam_students_for_tickets: {e}"); return []
    finally:
        cur.close(); conn.close()

def set_exam_seating(exam_id, student_id, room_no, seat_no):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO exam_seating (exam_id, student_id, room_no, seat_no) VALUES (%s,%s,%s,%s) ON CONFLICT (exam_id, student_id) DO UPDATE SET room_no = EXCLUDED.room_no, seat_no = EXCLUDED.seat_no;",
                    (exam_id, student_id, room_no, seat_no))
        conn.commit(); return True
    except Exception as e:
        conn.rollback(); print(f"Error set_exam_seating: {e}"); return False
    finally:
        cur.close(); conn.close()

def clear_exam_seating(exam_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM exam_seating WHERE exam_id = %s;", (exam_id,))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def auto_assign_seating(exam_id, room_capacity=30):
    try:
        room_capacity = int(room_capacity)
    except (ValueError, TypeError):
        room_capacity = 30
        
    clear_exam_seating(exam_id)
    
    # ✅ IMPORTANT: Yeh function aapko Dictionary ka list return karna chahiye
    students = get_exam_students_for_tickets(exam_id)
    
    if not students:
        return False
        
    conn = get_conn()
    cur = conn.cursor()
    
    try:
        room_num, seat_num = 1, 1
        
        for s in students:
            # Agar capacity cross ho jaye toh naya room
            if seat_num > room_capacity:
                room_num += 1
                seat_num = 1
                
            # Data insert karein (Ensure karein ki columns ke naam sahi hon)
            cur.execute(
                "INSERT INTO exam_seating (exam_id, student_id, room_no, seat_no) VALUES (%s, %s, %s, %s);",
                (exam_id, s["id"], str(room_num), str(seat_num))
            )
            seat_num += 1
            
        conn.commit()
        return True
    except Exception as e:
        conn.rollback()
        print(f"Error auto assigning seating: {e}")
        return False
    finally:
        cur.close()
        conn.close()
def get_exam_seating_summary(exam_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT room_no, COUNT(student_id) as student_count FROM exam_seating WHERE exam_id = %s GROUP BY room_no ORDER BY room_no;", (exam_id,))
        rows = cur.fetchall()
        return [{"room_no": r[0], "student_count": r[1]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 41 — REPORT CARDS
# ============================================================
def save_report_card_remarks(exam_id=None, student_id=None, remarks=None,
                              teacher_remark=None, principal_remark=None,
                              conduct=None, academic_year=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        try:
            cur.execute("INSERT INTO report_card_remarks (student_id, academic_year, teacher_remark, principal_remark, conduct) VALUES (%s,%s,%s,%s,%s) ON CONFLICT (student_id, academic_year) DO UPDATE SET teacher_remark = EXCLUDED.teacher_remark, principal_remark = EXCLUDED.principal_remark, conduct = EXCLUDED.conduct;",
                        (student_id, academic_year or get_current_academic_year(),
                         teacher_remark, principal_remark, conduct or "Good"))
            conn.commit(); return True
        except Exception:
            conn.rollback()
            cur.execute("INSERT INTO report_card_remarks (exam_id, student_id, remarks, updated_at) VALUES (%s,%s,%s,NOW()) ON CONFLICT (exam_id, student_id) DO UPDATE SET remarks = EXCLUDED.remarks, updated_at = NOW();",
                        (exam_id, student_id, remarks))
            conn.commit(); return True
    except Exception as e:
        conn.rollback(); print(f"Error save_report_card_remarks: {e}"); return False
    finally:
        cur.close(); conn.close()

def get_class_report_card_summary(class_name, academic_year):
    conn = get_conn(); cur = conn.cursor()
    try:
        start, end = _academic_year_range(academic_year)
        cur.execute("""SELECT s.id, s.name, s.roll_no,
                              COALESCE(SUM(m.obtained), 0) as total_obtained,
                              COALESCE(COUNT(m.id) * 100, 0) as total_max
                       FROM students s
                       LEFT JOIN marks m ON s.id = m.student_id
                       LEFT JOIN exams e ON m.exam_id = e.id AND e.exam_date BETWEEN %s AND %s
                       WHERE s.class_name = %s AND s.status = 'active'
                       GROUP BY s.id, s.name, s.roll_no ORDER BY s.roll_no ASC;""",
                    (start, end, class_name))
        rows = cur.fetchall(); out = []
        for r in rows:
            total_obtained = float(r[3] or 0); total_max = float(r[4] or 0)
            percentage = round((total_obtained / total_max * 100), 2) if total_max > 0 else 0.0
            out.append({"id": r[0], "name": r[1], "roll_no": r[2],
                        "total_obtained": total_obtained, "total_max": total_max,
                        "percentage": percentage})
        return out
    except Exception as e:
        print(f"Error get_class_report_card_summary: {e}"); return []
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 42 — PASSWORD RESET (OTP FLOW)
# ============================================================
def find_user_for_reset(identifier):
    conn = get_conn(); cur = conn.cursor()
    try:
        try:
            cur.execute("SELECT id, username, email, phone, full_name FROM admins WHERE username = %s OR email = %s OR phone = %s LIMIT 1;",
                        (identifier, identifier, identifier))
            row = cur.fetchone()
            if row:
                return {"id": row[0], "username": row[1], "email": row[2],
                        "phone": row[3], "full_name": row[4]}
        except Exception:
            conn.rollback()
        cur.execute("SELECT id, username, full_name FROM admins WHERE username = %s LIMIT 1;", (identifier,))
        row = cur.fetchone()
        if row:
            return {"id": row[0], "username": row[1], "email": None,
                    "phone": None, "full_name": row[2]}
        return None
    finally:
        cur.close(); conn.close()

def create_password_reset(admin_id, otp, expires_at):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE password_resets SET used = TRUE WHERE admin_id = %s AND used = FALSE;", (admin_id,))
        cur.execute("INSERT INTO password_resets (admin_id, otp, expires_at, used) VALUES (%s,%s,%s,FALSE) RETURNING id;",
                    (admin_id, otp, expires_at))
        reset_id = cur.fetchone()[0]; conn.commit(); return reset_id
    except Exception as e:
        conn.rollback(); print(f"Error create_password_reset: {e}"); return False
    finally:
        cur.close(); conn.close()

def verify_password_otp(identifier, otp):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT pr.id, pr.admin_id FROM password_resets pr JOIN admins a ON pr.admin_id = a.id
                       WHERE (a.username = %s OR a.email = %s OR a.phone = %s) AND pr.otp = %s
                         AND pr.expires_at > NOW() AND pr.used = FALSE LIMIT 1;""",
                    (identifier, identifier, identifier, otp))
        row = cur.fetchone()
        if row: return {"reset_id": row[0], "admin_id": row[1]}
        return None
    except Exception as e:
        print(f"Error verify_password_otp: {e}"); return None
    finally:
        cur.close(); conn.close()

def consume_password_reset(reset_id, admin_id, new_password_hash):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE admins SET password_hash = %s WHERE id = %s;", (new_password_hash, admin_id))
        cur.execute("UPDATE password_resets SET used = TRUE WHERE id = %s;", (reset_id,))
        conn.commit(); return True
    except Exception as e:
        conn.rollback(); print(f"Error consume_password_reset: {e}"); return False
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 43 — SMS
# ============================================================
def get_sms_templates():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, name, body FROM sms_templates ORDER BY name;")
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "body": r[2]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def get_sms_template(template_name):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT body FROM sms_templates WHERE name = %s LIMIT 1;", (template_name,))
        row = cur.fetchone(); return row[0] if row else ""
    except Exception: return ""
    finally:
        cur.close(); conn.close()

def log_sms(student_id, phone, message, admin_id=None, sms_type=None, status="sent"):
    conn = get_conn(); cur = conn.cursor()
    try:
        try:
            cur.execute("INSERT INTO sms_logs (student_id, phone, message, sent_by, sms_type, status, sent_at) VALUES (%s,%s,%s,%s,%s,%s,NOW()) RETURNING id;",
                        (student_id, phone, message, admin_id, sms_type or "general", status))
            lid = cur.fetchone()[0]; conn.commit(); return lid
        except Exception:
            conn.rollback()
            cur.execute("INSERT INTO sms_logs (student_id, phone, message, sms_type, status, sent_at) VALUES (%s,%s,%s,%s,%s,NOW()) RETURNING id;",
                        (student_id, phone, message, sms_type or "general", status))
            lid = cur.fetchone()[0]; conn.commit(); return lid
    except Exception:
        conn.rollback()
        try:
            cur.execute("INSERT INTO sms_logs (student_id, phone, message) VALUES (%s,%s,%s) RETURNING id;",
                        (student_id, phone, message))
            lid = cur.fetchone()[0]; conn.commit(); return lid
        except Exception as e:
            conn.rollback(); raise e
    finally:
        cur.close(); conn.close()

def get_recent_sms_logs(limit=50):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT l.id, l.sent_at, l.phone, s.name, s.class_name FROM sms_logs l LEFT JOIN students s ON s.id = l.student_id ORDER BY l.sent_at DESC LIMIT %s;", (limit,))
        rows = cur.fetchall()
        return [{"id": r[0], "sent_at": r[1], "phone": r[2],
                 "student_name": r[3], "class_name": r[4]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def was_sms_sent_to_student_today(student_id, sms_type):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT 1 FROM sms_logs WHERE student_id = %s AND sms_type = %s AND DATE(sent_at) = CURRENT_DATE LIMIT 1;",
                    (student_id, sms_type))
        return cur.fetchone() is not None
    except Exception: return False
    finally:
        cur.close(); conn.close()

def get_fee_defaulters_for_sms():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT id, name, parent_phone FROM students
                       WHERE status = 'active' AND id NOT IN (
                         SELECT student_id FROM fee_payments WHERE month = TO_CHAR(NOW(), 'YYYY-MM'))
                       LIMIT 100;""")
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "phone": r[2]} for r in rows if r[2]]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def get_absentees_today_for_sms():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT s.id, s.name, s.parent_phone FROM attendance a JOIN students s ON a.student_id = s.id WHERE a.date = CURRENT_DATE AND a.status = 'absent';")
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "phone": r[2]} for r in rows if r[2]]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def get_library_overdue_for_sms():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT s.id, s.name, s.parent_phone, b.title
                       FROM book_issues bi
                       JOIN students s ON bi.student_id = s.id
                       JOIN books b ON bi.book_id = b.id
                       WHERE bi.return_date IS NULL AND bi.due_date < CURRENT_DATE;""")
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "phone": r[2], "book_title": r[3]} for r in rows if r[2]]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def get_upcoming_events_for_sms(days=1):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, title, start_date FROM events WHERE start_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '%s days';", (days,))
        rows = cur.fetchall()
        return [{"id": r[0], "title": r[1], "event_date": r[2]} for r in rows]
    except Exception: return []
    finally:
        cur.close(); conn.close()

def get_students_with_low_attendance_for_sms(threshold=75):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT s.id, s.name, s.parent_phone,
                              (COUNT(CASE WHEN a.status = 'present' THEN 1 END) * 100.0 / COUNT(a.id)) as percentage
                       FROM students s JOIN attendance a ON s.id = a.student_id
                       WHERE s.status = 'active'
                       GROUP BY s.id, s.name, s.parent_phone
                       HAVING (COUNT(CASE WHEN a.status = 'present' THEN 1 END) * 100.0 / COUNT(a.id)) < %s;""",
                    (threshold,))
        rows = cur.fetchall()
        return [{"id": r[0], "name": r[1], "phone": r[2], "percentage": r[3]} for r in rows if r[2]]
    except Exception: return []
    finally:
        cur.close(); conn.close()

# ============================================================
# SECTION 44 — SYSTEM & DASHBOARD WIDGETS
# ============================================================
def get_system_stats():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM students;"); st = cur.fetchone()[0] or 0
        cur.execute("SELECT COUNT(*) FROM staff;"); sf = cur.fetchone()[0] or 0
        return {"total_students": st, "total_staff": sf, "status": "Online"}
    except Exception:
        return {"total_students": 0, "total_staff": 0, "status": "Error"}
    finally:
        cur.close(); conn.close()

def get_today_snapshot():
    conn = get_conn(); cur = conn.cursor()
    try:
        today = datetime.now().date()
        # Attendance
        cur.execute("SELECT COUNT(*) FILTER (WHERE status='present'), COUNT(*) FILTER (WHERE status='absent'), COUNT(*) FROM attendance WHERE date = %s;", (today,))
        att_row = cur.fetchone()
        att_present, att_absent, att_total = att_row[0] or 0, att_row[1] or 0, att_row[2] or 0
        
        # Fees
        cur.execute("SELECT COALESCE(SUM(amount), 0), COUNT(*) FROM fee_payments WHERE DATE(paid_at) = %s;", (today,))
        fee_row = cur.fetchone()
        fees_amount, fees_count = float(fee_row[0] or 0), fee_row[1] or 0
        
        # Homework due
        cur.execute("SELECT COUNT(*) FROM homework WHERE due_date = %s;", (today,))
        hw_due = cur.fetchone()[0] or 0
        
        return {
            "attendance": {"marked": att_total, "present": att_present, "absent": att_absent},
            "fees_today": {"amount": fees_amount, "count": fees_count},
            "homework_due": hw_due
        }
    except Exception as e:
        print(f"Snapshot error: {e}")
        return {"attendance": {"marked": 0, "present": 0, "absent": 0}, "fees_today": {"amount": 0, "count": 0}, "homework_due": 0}
    finally:
        cur.close(); conn.close()

def get_month_fee_progress():
    conn = get_conn(); cur = conn.cursor()
    try:
        month_str = datetime.now().strftime("%Y-%m")
        cur.execute("SELECT COALESCE(SUM(amount), 0) FROM fee_payments WHERE month = %s;", (month_str,))
        collected = float(cur.fetchone()[0] or 0)
        cur.execute("SELECT COALESCE(SUM(amount), 0) FROM fee_structure;")
        target = float(cur.fetchone()[0] or 0)
        percent = round((collected / target) * 100, 1) if target > 0 else 0
        return {"month": month_str, "collected": collected, "target": target, "percent": percent, "pending": max(target - collected, 0)}
    except Exception as e:
        return {"month": "", "collected": 0, "target": 0, "percent": 0, "pending": 0}
    finally:
        cur.close(); conn.close()

def get_birthdays_today():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""
            SELECT id, name, class_name, section, dob 
            FROM students 
            WHERE EXTRACT(MONTH FROM dob) = EXTRACT(MONTH FROM CURRENT_DATE)
              AND EXTRACT(DAY FROM dob) = EXTRACT(DAY FROM CURRENT_DATE)
              AND status = 'active';
        """)
        rows = cur.fetchall()
        out = []
        for r in rows:
            age = None
            if r[4]:
                today = date.today()
                age = today.year - r[4].year - ((today.month, today.day) < (r[4].month, r[4].day))
            out.append({"id": r[0], "name": r[1], "class_name": r[2], "section": r[3], "age": age})
        return out
    except Exception:
        return []
    finally:
        cur.close(); conn.close()

def get_recent_activity(limit=10):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT admin_username, action, details, created_at FROM audit_logs ORDER BY created_at DESC LIMIT %s;", (limit,))
        rows = cur.fetchall()
        return [{"admin": r[0], "action": r[1], "entity": r[2], "created_at": r[3]} for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()

def get_top_performers(limit=5):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, name FROM exams ORDER BY id DESC LIMIT 1;")
        exam_row = cur.fetchone()
        exam = {"id": exam_row[0], "name": exam_row[1]} if exam_row else {"id": None, "name": "N/A"}
        
        if not exam["id"]:
            return {"exam": exam, "students": []}

        cur.execute("""
            SELECT s.id, s.name, s.roll_no, SUM(m.marks_obtained) as total
            FROM students s
            JOIN marks m ON s.id = m.student_id
            WHERE s.status = 'active' AND m.exam_id = %s
            GROUP BY s.id, s.name, s.roll_no
            ORDER BY total DESC
            LIMIT %s;
        """, (exam["id"], limit))
        rows = cur.fetchall()
        students = [{"id": r[0], "name": r[1], "roll": r[2], "total": float(r[3] or 0)} for r in rows]
        return {"exam": exam, "students": students}
    except Exception as e:
        print(f"Error in get_top_performers: {e}")
        return {"exam": {"name": "N/A"}, "students": []}
    finally:
        cur.close(); conn.close()

def get_class_attendance_today():
    date_str = datetime.now().strftime("%Y-%m-%d")
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""
            SELECT s.class_name, 
                   COUNT(a.id) FILTER (WHERE a.status='present') as present,
                   COUNT(s.id) as total
            FROM students s
            LEFT JOIN attendance a ON a.student_id = s.id AND a.date = %s
            WHERE s.status = 'active'
            GROUP BY s.class_name
            ORDER BY s.class_name;
        """, (date_str,))
        rows = cur.fetchall()
        out = []
        for r in rows:
            c_name, present, total = r[0] or "Unassigned", r[1] or 0, r[2] or 0
            percent = round((present / total) * 100, 1) if total > 0 else 0
            out.append({"class_name": c_name, "present": present, "total": total, "percent": percent})
        return out
    except Exception:
        return []
    finally:
        cur.close(); conn.close()

def get_staff_attendance_today_summary_dashboard():
    """Specific summary for dashboard"""
    date_str = datetime.now().strftime("%Y-%m-%d")
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""
            SELECT COUNT(*) FILTER (WHERE sa.status='present'), 
                   COUNT(*) FILTER (WHERE sa.status='absent'), 
                   COUNT(*) FILTER (WHERE sa.status='leave'),
                   COUNT(s.id)
            FROM staff s
            LEFT JOIN staff_attendance sa ON sa.staff_id = s.id AND sa.date = %s
            WHERE s.status = 'active';
        """, (date_str,))
        row = cur.fetchone()
        present, absent, leave, total = row[0] or 0, row[1] or 0, row[2] or 0, row[3] or 0
        unmarked = total - (present + absent + leave)
        return {"present": present, "absent": absent, "leave": leave, "unmarked": unmarked}
    except Exception:
        return {"present": 0, "absent": 0, "leave": 0, "unmarked": 0}
    finally:
        cur.close(); conn.close()

def get_visitors_summary_dashboard():
    """Specific summary for dashboard"""
    date_str = datetime.now().strftime("%Y-%m-%d")
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""
            SELECT COUNT(*) FILTER (WHERE check_out IS NULL) as currently_in,
                   COUNT(*) as total_today,
                   COUNT(*) FILTER (WHERE purpose = 'meeting') as meetings
            FROM visitors
            WHERE DATE(check_in) = %s;
        """, (date_str,))
        row = cur.fetchone()
        return {"currently_in": row[0] or 0, "total_today": row[1] or 0, "meetings": row[2] or 0}
    except Exception:
        return {"currently_in": 0, "total_today": 0, "meetings": 0}
    finally:
        cur.close(); conn.close()
# ==========================================
# ==== ULTIMATE CLASSES & AUTOMATION ========
# ==========================================

def get_classes_stats():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("""
        SELECT COUNT(DISTINCT c.id), COALESCE(SUM(c.capacity), 0), 
        (SELECT COUNT(*) FROM students WHERE status='active') 
        FROM school_classes c WHERE c.is_active = TRUE;
    """)
    r = cur.fetchone()
    cur.close(); conn.close()
    tc, tcap, ts = r[0] or 0, r[1] or 0, r[2] or 0
    occ = round((ts / tcap * 100), 1) if tcap > 0 else 0
    return {"total_classes": tc, "total_capacity": tcap, "total_students": ts, "occupancy": occ}

def get_advanced_classes_list(search=None, is_active=True):
    conn = get_conn(); cur = conn.cursor()
    q = """
        SELECT c.id, c.class_name, c.section, c.capacity, c.class_teacher, c.subjects, c.academic_year, COUNT(s.id)
        FROM school_classes c
        LEFT JOIN students s ON s.class_name = c.class_name AND s.section = c.section AND s.status = 'active'
        WHERE c.is_active = %s
    """
    params = [is_active]
    if search:
        q += " AND (c.class_name ILIKE %s OR c.class_teacher ILIKE %s)"
        params.extend([f"%{search}%", f"%{search}%"])
    q += " GROUP BY c.id ORDER BY c.class_name, c.section;"
    cur.execute(q, tuple(params))
    rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "class_name": r[1], "section": r[2], "capacity": r[3], "class_teacher": r[4], "subjects": r[5], "academic_year": r[6], "student_count": r[7]} for r in rows]

def get_class_by_id(class_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, class_name, section, capacity, class_teacher, subjects, academic_year FROM school_classes WHERE id=%s", (class_id,))
    row = cur.fetchone()
    cur.close(); conn.close()
    if row:
        return {"id": row[0], "class_name": row[1], "section": row[2], "capacity": row[3], "class_teacher": row[4], "subjects": row[5], "academic_year": row[6]}
    return None

def create_new_class(class_name, section, capacity, class_teacher, subjects, academic_year):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO school_classes (class_name, section, capacity, class_teacher, subjects, academic_year) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id;", 
                    (class_name, section, capacity, class_teacher, subjects, academic_year))
        cid = cur.fetchone()[0]; conn.commit(); return cid
    except Exception as e:
        conn.rollback(); print(e); return None
    finally:
        cur.close(); conn.close()

def update_class_details(class_id, class_name, section, capacity, class_teacher, subjects, academic_year):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE school_classes SET class_name=%s, section=%s, capacity=%s, class_teacher=%s, subjects=%s, academic_year=%s WHERE id=%s;", 
                    (class_name, section, capacity, class_teacher, subjects, academic_year, class_id))
        conn.commit(); return True
    except Exception as e:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def archive_class(class_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE school_classes SET is_active = FALSE WHERE id=%s;", (class_id,))
    conn.commit(); cur.close(); conn.close()

def restore_class(class_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("UPDATE school_classes SET is_active = TRUE WHERE id=%s;", (class_id,))
    conn.commit(); cur.close(); conn.close()

def promote_students(old_class, old_sec, new_class, new_sec):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE students SET class_name=%s, section=%s WHERE class_name=%s AND section=%s AND status='active'", 
                    (new_class, new_sec, old_class, old_sec))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def add_section_to_class(class_id, new_section, capacity, class_teacher):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT class_name, subjects, academic_year FROM school_classes WHERE id=%s", (class_id,))
        row = cur.fetchone()
        if not row: return False
        c_name, sub, ay = row
        cur.execute("INSERT INTO school_classes (class_name, section, capacity, class_teacher, subjects, academic_year) VALUES (%s,%s,%s,%s,%s,%s)", 
                    (c_name, new_section, capacity, class_teacher, sub, ay))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

# ==== SUBJECTS ====
def get_class_subjects(class_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT id, subject_name, teacher_name FROM class_subjects WHERE class_id=%s ORDER BY id", (class_id,))
    rows = cur.fetchall()
    cur.close(); conn.close()
    return [{"id": r[0], "subject_name": r[1], "teacher_name": r[2]} for r in rows]

def add_class_subject(class_id, subject_name, teacher_name):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO class_subjects (class_id, subject_name, teacher_name) VALUES (%s,%s,%s)", (class_id, subject_name, teacher_name))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def delete_class_subject(subject_id):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("DELETE FROM class_subjects WHERE id=%s", (subject_id,))
    conn.commit(); cur.close(); conn.close()

# ==== TRANSFER & AUTOMATION ====
def transfer_student(student_id, new_class, new_sec):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE students SET class_name=%s, section=%s WHERE id=%s", (new_class, new_sec, student_id))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()

def get_class_students_for_export(class_name, section):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT roll_no, name, gender, parent_name, parent_phone FROM students WHERE class_name=%s AND section=%s AND status='active' ORDER BY CAST(roll_no AS INTEGER)", (class_name, section))
    rows = cur.fetchall()
    cur.close(); conn.close()
    return rows

# 1. Auto Roll Number
def get_next_roll_number(class_name, section):
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT MAX(CAST(roll_no AS INTEGER)) FROM students WHERE class_name=%s AND section=%s AND roll_no ~ '^[0-9]+$'", (class_name, section))
    max_roll = cur.fetchone()[0]
    cur.close(); conn.close()
    return (max_roll or 0) + 1

# 2. Auto Default Subjects
def auto_assign_subjects(class_id):
    default_subjects = ["Mathematics", "Science", "English", "Hindi", "Social Science"]
    conn = get_conn(); cur = conn.cursor()
    try:
        for sub in default_subjects:
            cur.execute("SELECT id FROM class_subjects WHERE class_id=%s AND subject_name=%s", (class_id, sub))
            if not cur.fetchone():
                cur.execute("INSERT INTO class_subjects (class_id, subject_name) VALUES (%s, %s)", (class_id, sub))
        conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()
# ============================================================
# SECTION 51 — HOMEWORK SUBMISSIONS & GRADING
# ============================================================
def submit_homework(homework_id, student_id, submission_text="", attachment_url=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO homework_submissions
               (homework_id, student_id, submission_text, attachment_url, status, submitted_at)
               VALUES (%s,%s,%s,%s,'submitted',NOW())
               ON CONFLICT (homework_id, student_id) DO UPDATE SET
                 submission_text=EXCLUDED.submission_text,
                 attachment_url=COALESCE(EXCLUDED.attachment_url, homework_submissions.attachment_url),
                 status='submitted',
                 submitted_at=NOW()
               RETURNING id;""",
            (homework_id, student_id, submission_text or None, attachment_url or None)
        )
        sid = cur.fetchone()[0]; conn.commit(); return sid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def grade_homework_submission(submission_id, marks, teacher_remark="", graded_by=None):
    conn = get_conn(); cur = conn.cursor()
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

def get_homework_submissions(homework_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT hs.id, hs.student_id, s.name, s.roll_no, s.class_name, s.section,
                              hs.submission_text, hs.attachment_url, hs.marks,
                              hs.teacher_remark, hs.status, hs.submitted_at
                       FROM homework_submissions hs
                       JOIN students s ON s.id = hs.student_id
                       WHERE hs.homework_id=%s
                       ORDER BY s.roll_no, s.name;""", (homework_id,))
        rows = cur.fetchall()
        keys = [
            "id", "student_id", "student_name", "roll_no", "class_name", "section",
            "submission_text", "attachment_url", "marks", "teacher_remark",
            "status", "submitted_at"
        ]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 52 — ADMIT CARDS / HALL TICKETS
# ============================================================
def issue_admit_cards_for_exam(exam_id, require_fee_clear=False, min_attendance_pct=0):
    exam = get_exam(exam_id)
    if not exam:
        return {"issued": 0, "blocked": 0, "error": "Exam nahi mila"}
    class_name = exam[2]
    month_str = date.today().strftime("%Y-%m")
    conn = get_conn(); cur = conn.cursor()
    issued, blocked = 0, 0
    try:
        cur.execute("SELECT id, roll_no FROM students WHERE status='active' AND class_name=%s;", (class_name,))
        students = cur.fetchall()
        for sid, roll in students:
            if require_fee_clear and pending_amount_for_student(sid, month_str) > 0:
                blocked += 1
                continue
            if min_attendance_pct > 0:
                att = get_attendance_summary(sid, month_str)
                if att["total"] > 0 and att["percent"] < min_attendance_pct:
                    blocked += 1
                    continue
            hall_no = f"HT-{exam_id}-{roll or sid}"
            cur.execute(
                """INSERT INTO admit_cards (exam_id, student_id, hall_ticket_no, status)
                   VALUES (%s,%s,%s,'issued')
                   ON CONFLICT (exam_id, student_id) DO NOTHING;""",
                (exam_id, sid, hall_no)
            )
            if cur.rowcount > 0:
                issued += 1
        conn.commit()
        return {"issued": issued, "blocked": blocked, "error": None}
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_admit_cards(exam_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT ac.id, ac.hall_ticket_no, ac.status, ac.verified_at,
                              s.id AS student_id, s.name, s.roll_no, s.class_name,
                              s.section, s.parent_name, s.photo_url
                       FROM admit_cards ac
                       JOIN students s ON s.id = ac.student_id
                       WHERE ac.exam_id=%s
                       ORDER BY s.section, s.roll_no, s.name;""", (exam_id,))
        rows = cur.fetchall()
        keys = [
            "id", "hall_ticket_no", "status", "verified_at", "student_id",
            "student_name", "roll_no", "class_name", "section",
            "parent_name", "photo_url"
        ]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()

def verify_admit_card_scan(hall_ticket_no):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            "UPDATE admit_cards SET status='verified', verified_at=NOW() WHERE hall_ticket_no=%s RETURNING id, exam_id, student_id;",
            (hall_ticket_no.strip(),)
        )
        row = cur.fetchone(); conn.commit()
        if not row:
            return None
        return {"id": row[0], "exam_id": row[1], "student_id": row[2], "status": "verified"}
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 53 — CLASS TEACHER & SUBJECT ALLOCATION
# ============================================================
def assign_class_teacher(class_name, section, staff_id, academic_year=None):
    ay = academic_year or get_current_academic_year()
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO class_teachers (class_name, section, staff_id, academic_year)
               VALUES (%s,%s,%s,%s)
               ON CONFLICT (class_name, section, academic_year) DO UPDATE SET staff_id=EXCLUDED.staff_id
               RETURNING id;""",
            (class_name, section or '', staff_id, ay)
        )
        cid = cur.fetchone()[0]; conn.commit(); return cid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_class_teachers(academic_year=None):
    ay = academic_year or get_current_academic_year()
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT ct.id, ct.class_name, ct.section, ct.staff_id, s.name, s.phone
                       FROM class_teachers ct
                       JOIN staff s ON s.id = ct.staff_id
                       WHERE ct.academic_year=%s
                       ORDER BY ct.class_name, ct.section;""", (ay,))
        rows = cur.fetchall()
        return [
            {"id": r[0], "class_name": r[1], "section": r[2],
             "staff_id": r[3], "teacher_name": r[4], "phone": r[5]} for r in rows
        ]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()

def assign_subject_teacher(class_name, section, subject, staff_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO subject_allocations (class_name, section, subject, staff_id)
               VALUES (%s,%s,%s,%s)
               ON CONFLICT (class_name, section, subject) DO UPDATE SET staff_id=EXCLUDED.staff_id
               RETURNING id;""",
            (class_name, section or '', subject.strip(), staff_id)
        )
        aid = cur.fetchone()[0]; conn.commit(); return aid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_subject_allocations(class_name=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = """SELECT sa.id, sa.class_name, sa.section, sa.subject, sa.staff_id, s.name
               FROM subject_allocations sa JOIN staff s ON s.id = sa.staff_id WHERE 1=1"""
        params = []
        if class_name:
            q += " AND sa.class_name=%s"; params.append(class_name)
        q += " ORDER BY sa.class_name, sa.section, sa.subject;"
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        return [
            {"id": r[0], "class_name": r[1], "section": r[2],
             "subject": r[3], "staff_id": r[4], "teacher_name": r[5]} for r in rows
        ]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 54 — STUDENT LEAVE APPLICATIONS
# ============================================================
def apply_student_leave(student_id, start_date, end_date, reason, applied_by="parent"):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO student_leaves (student_id, start_date, end_date, reason, applied_by, status)
               VALUES (%s,%s,%s,%s,%s,'pending') RETURNING id;""",
            (student_id, start_date, end_date, reason, applied_by)
        )
        lid = cur.fetchone()[0]; conn.commit(); return lid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def review_student_leave(leave_id, status, admin_id, remark=""):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """UPDATE student_leaves SET status=%s, admin_remark=%s, reviewed_by=%s, reviewed_at=NOW()
               WHERE id=%s RETURNING student_id, start_date, end_date;""",
            (status, remark or None, admin_id, leave_id)
        )
        row = cur.fetchone()
        if row and status == "approved":
            sid, s_date, e_date = row
            cur.execute("""INSERT INTO attendance (student_id, date, status, marked_by)
                           SELECT %s, d_val::date, 'leave', %s
                           FROM generate_series(%s::date, %s::date, interval '1 day') AS d_val
                           WHERE EXTRACT(DOW FROM d_val) != 0
                           ON CONFLICT (student_id, date) DO UPDATE SET status='leave';""",
                        (sid, admin_id, s_date, e_date))
        conn.commit(); return bool(row)
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_student_leaves(student_id=None, status=None, limit=100):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = """SELECT sl.id, sl.student_id, s.name, s.roll_no, s.class_name, s.section,
                      sl.start_date, sl.end_date, sl.reason, sl.status, sl.admin_remark, sl.created_at
               FROM student_leaves sl JOIN students s ON s.id = sl.student_id WHERE 1=1"""
        params = []
        if student_id:
            q += " AND sl.student_id=%s"; params.append(student_id)
        if status:
            q += " AND sl.status=%s"; params.append(status)
        q += " ORDER BY sl.created_at DESC LIMIT %s;"; params.append(limit)
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        keys = [
            "id", "student_id", "student_name", "roll_no", "class_name", "section",
            "start_date", "end_date", "reason", "status", "admin_remark", "created_at"
        ]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 55 — BUS BOARDING / TRIP ATTENDANCE LOGS
# ============================================================
def mark_bus_attendance(route_id, student_id, trip_type, status="boarded", date_str=None):
    d_str = date_str or date.today().isoformat()
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO bus_attendance (route_id, student_id, trip_date, trip_type, status, logged_at)
               VALUES (%s,%s,%s,%s,%s,NOW())
               ON CONFLICT (student_id, trip_date, trip_type) DO UPDATE SET
                 status=EXCLUDED.status, logged_at=NOW()
               RETURNING id;""",
            (route_id, student_id, d_str, trip_type, status)
        )
        bid = cur.fetchone()[0]; conn.commit(); return bid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_bus_attendance_log(route_id, date_str=None, trip_type="morning"):
    d_str = date_str or date.today().isoformat()
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT s.id, s.name, s.roll_no, s.class_name, s.parent_phone,
                              bs.name AS stop_name, ba.status, ba.logged_at
                       FROM student_transport st
                       JOIN students s ON s.id = st.student_id
                       LEFT JOIN bus_stops bs ON bs.id = st.stop_id
                       LEFT JOIN bus_attendance ba ON ba.student_id = s.id AND ba.trip_date=%s AND ba.trip_type=%s
                       WHERE st.route_id=%s AND st.status='active'
                       ORDER BY bs.sequence NULLS LAST, s.name;""", (d_str, trip_type, route_id))
        rows = cur.fetchall()
        return [
            {"student_id": r[0], "name": r[1], "roll_no": r[2],
             "class_name": r[3], "parent_phone": r[4], "stop_name": r[5],
             "status": r[6] or "pending", "logged_at": r[7]} for r in rows
        ]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 56 — HOSTEL MESS MENU & MEAL ATTENDANCE
# ============================================================
def save_mess_menu(day_of_week, breakfast, lunch, snacks, dinner):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO hostel_mess_menu (day_of_week, breakfast, lunch, snacks, dinner)
               VALUES (%s,%s,%s,%s,%s)
               ON CONFLICT (day_of_week) DO UPDATE SET
                 breakfast=EXCLUDED.breakfast, lunch=EXCLUDED.lunch,
                 snacks=EXCLUDED.snacks, dinner=EXCLUDED.dinner
               RETURNING id;""",
            (day_of_week, breakfast, lunch, snacks, dinner)
        )
        mid = cur.fetchone()[0]; conn.commit(); return mid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_mess_menu():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, day_of_week, breakfast, lunch, snacks, dinner FROM hostel_mess_menu ORDER BY day_of_week;")
        rows = cur.fetchall()
        keys = ["id", "day_of_week", "breakfast", "lunch", "snacks", "dinner"]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()

def log_hostel_meal(student_id, meal_type, date_str=None):
    d_str = date_str or date.today().isoformat()
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO hostel_meal_logs (student_id, meal_date, meal_type, served_at)
               VALUES (%s,%s,%s,NOW())
               ON CONFLICT (student_id, meal_date, meal_type) DO NOTHING RETURNING id;""",
            (student_id, d_str, meal_type)
        )
        res = cur.fetchone(); conn.commit(); return res[0] if res else None
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 57 — COMPLAINTS & GRIEVANCE HELPDESK
# ============================================================
def create_complaint(raised_by_type, raised_by_id, category, subject, description, student_id=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        ticket_no = f"CMP-{datetime.now().strftime('%Y%m%d')}-{_random.randint(1000,9999)}"
        cur.execute(
            """INSERT INTO complaints
               (ticket_no, raised_by_type, raised_by_id, student_id, category, subject, description, status)
               VALUES (%s,%s,%s,%s,%s,%s,%s,'open') RETURNING id, ticket_no;""",
            (ticket_no, raised_by_type, raised_by_id, student_id,
             category or "General", subject, description)
        )
        res = cur.fetchone(); conn.commit()
        return {"id": res[0], "ticket_no": res[1]}
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def resolve_complaint(complaint_id, status, resolution_note, admin_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """UPDATE complaints SET status=%s, resolution_note=%s, resolved_by=%s, resolved_at=NOW()
               WHERE id=%s RETURNING id;""",
            (status, resolution_note, admin_id, complaint_id)
        )
        res = cur.fetchone(); conn.commit(); return bool(res)
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_complaints(status=None, limit=100):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = """SELECT c.id, c.ticket_no, c.raised_by_type, c.category, c.subject,
                      c.description, c.status, c.resolution_note, c.created_at,
                      s.name AS student_name, s.class_name
               FROM complaints c LEFT JOIN students s ON s.id = c.student_id WHERE 1=1"""
        params = []
        if status:
            q += " AND c.status=%s"; params.append(status)
        q += " ORDER BY c.created_at DESC LIMIT %s;"; params.append(limit)
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        keys = [
            "id", "ticket_no", "raised_by_type", "category", "subject",
            "description", "status", "resolution_note", "created_at",
            "student_name", "class_name"
        ]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 58 — PTM (PARENT-TEACHER MEETING) SCHEDULER
# ============================================================
def create_ptm_session(title, ptm_date, start_time, end_time, class_name=None, venue=""):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO ptm_sessions (title, ptm_date, start_time, end_time, class_name, venue)
               VALUES (%s,%s,%s,%s,%s,%s) RETURNING id;""",
            (title, ptm_date, start_time, end_time, class_name or None, venue or None)
        )
        pid = cur.fetchone()[0]; conn.commit(); return pid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def book_ptm_slot(ptm_id, student_id, parent_id, time_slot, note=""):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO ptm_bookings (ptm_id, student_id, parent_id, time_slot, note, status)
               VALUES (%s,%s,%s,%s,%s,'booked')
               ON CONFLICT (ptm_id, student_id) DO UPDATE SET time_slot=EXCLUDED.time_slot, note=EXCLUDED.note
               RETURNING id;""",
            (ptm_id, student_id, parent_id, time_slot, note or None)
        )
        bid = cur.fetchone()[0]; conn.commit(); return bid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_ptm_bookings(ptm_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT pb.id, pb.time_slot, pb.note, pb.status,
                              s.name AS student_name, s.roll_no, s.class_name,
                              s.parent_name, s.parent_phone
                       FROM ptm_bookings pb
                       JOIN students s ON s.id = pb.student_id
                       WHERE pb.ptm_id=%s ORDER BY pb.time_slot, s.name;""", (ptm_id,))
        rows = cur.fetchall()
        keys = [
            "id", "time_slot", "note", "status", "student_name",
            "roll_no", "class_name", "parent_name", "parent_phone"
        ]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 59 — INFIRMARY / SICK BAY CLINIC VISITS
# ============================================================
def log_clinic_visit(student_id, symptoms, treatment_given, medicine="",
                     parent_notified=False, sent_home=False, admin_id=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO clinic_visits
               (student_id, symptoms, treatment_given, medicine, parent_notified, sent_home, logged_by)
               VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id;""",
            (student_id, symptoms, treatment_given, medicine or None,
             bool(parent_notified), bool(sent_home), admin_id)
        )
        cid = cur.fetchone()[0]; conn.commit(); return cid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_clinic_visits(student_id=None, limit=100):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = """SELECT cv.id, cv.student_id, s.name, s.class_name, s.section,
                      cv.symptoms, cv.treatment_given, cv.medicine,
                      cv.parent_notified, cv.sent_home, cv.visit_time
               FROM clinic_visits cv JOIN students s ON s.id = cv.student_id WHERE 1=1"""
        params = []
        if student_id:
            q += " AND cv.student_id=%s"; params.append(student_id)
        q += " ORDER BY cv.visit_time DESC LIMIT %s;"; params.append(limit)
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        keys = [
            "id", "student_id", "student_name", "class_name", "section",
            "symptoms", "treatment_given", "medicine", "parent_notified",
            "sent_home", "visit_time"
        ]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 60 — LOST & FOUND REGISTER
# ============================================================
def add_lost_found_item(item_type, item_name, description, location_found, reported_by):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO lost_found
               (item_type, item_name, description, location_found, reported_by, status)
               VALUES (%s,%s,%s,%s,%s,'open') RETURNING id;""",
            (item_type, item_name, description or None, location_found or None, reported_by or None)
        )
        lid = cur.fetchone()[0]; conn.commit(); return lid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def claim_lost_found_item(item_id, claimed_by):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            "UPDATE lost_found SET status='claimed', claimed_by=%s, claimed_at=NOW() WHERE id=%s RETURNING id;",
            (claimed_by, item_id)
        )
        res = cur.fetchone(); conn.commit(); return bool(res)
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_lost_found_items(status=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = "SELECT id, item_type, item_name, description, location_found, reported_by, status, claimed_by, created_at FROM lost_found WHERE 1=1"
        params = []
        if status:
            q += " AND status=%s"; params.append(status)
        q += " ORDER BY created_at DESC;"
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        keys = [
            "id", "item_type", "item_name", "description", "location_found",
            "reported_by", "status", "claimed_by", "created_at"
        ]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 61 — ALUMNI DIRECTORY
# ============================================================
def add_alumni_record(student_id, passout_year, last_class, higher_studies="",
                      profession="", phone="", email="", city=""):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO alumni
               (student_id, passout_year, last_class, higher_studies, profession, phone, email, city)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (student_id) DO UPDATE SET
                 passout_year=EXCLUDED.passout_year, last_class=EXCLUDED.last_class,
                 higher_studies=EXCLUDED.higher_studies, profession=EXCLUDED.profession,
                 phone=EXCLUDED.phone, email=EXCLUDED.email, city=EXCLUDED.city
               RETURNING id;""",
            (student_id, int(passout_year), last_class, higher_studies or None,
             profession or None, phone or None, email or None, city or None)
        )
        aid = cur.fetchone()[0]; conn.commit(); return aid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_alumni_list(passout_year=None, search=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = """SELECT a.id, a.student_id, s.name, a.passout_year, a.last_class,
                      a.higher_studies, a.profession, a.phone, a.email, a.city
               FROM alumni a JOIN students s ON s.id = a.student_id WHERE 1=1"""
        params = []
        if passout_year:
            q += " AND a.passout_year=%s"; params.append(int(passout_year))
        if search:
            q += " AND (s.name ILIKE %s OR a.city ILIKE %s OR a.profession ILIKE %s)"
            like = f"%{search}%"; params += [like, like, like]
        q += " ORDER BY a.passout_year DESC, s.name;"
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        keys = [
            "id", "student_id", "name", "passout_year", "last_class",
            "higher_studies", "profession", "phone", "email", "city"
        ]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 62 — SCHOOL BELL / SHIFT TIMINGS & HOLIDAY CHECKER
# ============================================================
def save_bell_schedule(shift_name, period_no, label, start_time, end_time, is_break=False):
    conn = get_conn(); cur = conn.cursor()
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

def get_bell_schedule(shift_name="Morning"):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, shift_name, period_no, label, start_time, end_time, is_break FROM bell_schedules WHERE shift_name=%s ORDER BY period_no;", (shift_name,))
        rows = cur.fetchall()
        keys = ["id", "shift_name", "period_no", "label", "start_time", "end_time", "is_break"]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()

def is_school_holiday(date_str=None):
    d_obj = datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else date.today()
    if d_obj.weekday() == 6:
        return {"is_holiday": True, "reason": "Sunday"}
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            "SELECT title FROM events WHERE event_type='holiday' AND %s BETWEEN start_date AND COALESCE(end_date, start_date) LIMIT 1;",
            (d_obj,)
        )
        row = cur.fetchone()
        if row:
            return {"is_holiday": True, "reason": row[0]}
        return {"is_holiday": False, "reason": None}
    except Exception:
        return {"is_holiday": False, "reason": None}
    finally:
        cur.close(); conn.close()
# ============================================================
# SECTION 63 — STUDY MATERIAL & VIDEO LECTURES
# ============================================================
def add_study_material(data, admin_id=None):
    conn = get_conn(); cur = conn.cursor()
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

def get_study_materials(class_name=None, subject=None, material_type=None):
    conn = get_conn(); cur = conn.cursor()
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
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        keys = [
            "id", "class_name", "subject", "chapter", "title",
            "material_type", "file_url", "video_url", "description", "created_at"
        ]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()

def delete_study_material(material_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("DELETE FROM study_materials WHERE id=%s;", (material_id,)); conn.commit(); return True
    except Exception:
        conn.rollback(); return False
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 64 — LESSON PLANS & DAILY CLASSWORK DIARY
# ============================================================
def save_lesson_plan(staff_id, class_name, section, subject, plan_date, topic_taught, classwork="", next_plan=""):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO lesson_plans
               (staff_id, class_name, section, subject, plan_date, topic_taught, classwork, next_plan)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;""",
            (staff_id, class_name, section or '', subject, plan_date,
             topic_taught, classwork or None, next_plan or None)
        )
        lid = cur.fetchone()[0]; conn.commit(); return lid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_lesson_plans(class_name=None, staff_id=None, date_str=None, limit=100):
    conn = get_conn(); cur = conn.cursor()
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
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        keys = [
            "id", "staff_id", "teacher_name", "class_name", "section",
            "subject", "plan_date", "topic_taught", "classwork", "next_plan"
        ]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 65 — QUESTION BANK & PAPER GENERATOR
# ============================================================
def add_question_to_bank(data, admin_id=None):
    conn = get_conn(); cur = conn.cursor()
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

def generate_random_question_paper(class_name, subject, limit=20, difficulty=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = "SELECT id, chapter, question_type, difficulty, question_text, options, answer_key, marks FROM question_bank WHERE class_name=%s AND subject=%s"
        params = [class_name, subject]
        if difficulty:
            q += " AND difficulty=%s"; params.append(difficulty)
        q += " ORDER BY RANDOM() LIMIT %s;"; params.append(int(limit))
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        out = []
        for r in rows:
            opts = _json.loads(r[5]) if isinstance(r[5], str) else (r[5] or [])
            out.append({
                "id": r[0], "chapter": r[1], "question_type": r[2],
                "difficulty": r[3], "question_text": r[4], "options": opts,
                "answer_key": r[6], "marks": float(r[7] or 1)
            })
        return out
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 66 — CANTEEN / TUCK-SHOP SMART WALLET
# ============================================================
def get_student_wallet_balance(student_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT balance FROM student_wallets WHERE student_id=%s;", (student_id,))
        row = cur.fetchone()
        return float(row[0]) if row else 0.0
    except Exception:
        return 0.0
    finally:
        cur.close(); conn.close()

def wallet_transaction(student_id, txn_type, amount, item_note="", admin_id=None):
    amt = float(amount)
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO student_wallets (student_id, balance) VALUES (%s, 0) ON CONFLICT (student_id) DO NOTHING;",
            (student_id,)
        )
        if txn_type == "debit":
            cur.execute("SELECT balance FROM student_wallets WHERE student_id=%s FOR UPDATE;", (student_id,))
            bal = float(cur.fetchone()[0] or 0)
            if bal < amt:
                raise ValueError("Wallet balance kam hai")
            cur.execute("UPDATE student_wallets SET balance = balance - %s, updated_at=NOW() WHERE student_id=%s;", (amt, student_id))
        else:
            cur.execute("UPDATE student_wallets SET balance = balance + %s, updated_at=NOW() WHERE student_id=%s;", (amt, student_id))

        cur.execute(
            "INSERT INTO wallet_transactions (student_id, txn_type, amount, note, recorded_by) VALUES (%s,%s,%s,%s,%s) RETURNING id;",
            (student_id, txn_type, amt, item_note or None, admin_id)
        )
        tid = cur.fetchone()[0]; conn.commit(); return tid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_wallet_transactions(student_id, limit=50):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, txn_type, amount, note, created_at FROM wallet_transactions WHERE student_id=%s ORDER BY created_at DESC LIMIT %s;", (student_id, limit))
        rows = cur.fetchall()
        return [
            {"id": r[0], "txn_type": r[1], "amount": float(r[2] or 0),
             "note": r[3], "created_at": r[4]} for r in rows
        ]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 67 — BIOMETRIC / RFID SMART GATE LOGS
# ============================================================
def log_rfid_gate_swipe(person_type, person_id, direction="in", gate_name="Main Gate"):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO rfid_gate_logs (person_type, person_id, direction, gate_name, swiped_at) VALUES (%s,%s,%s,%s,NOW()) RETURNING id;",
            (person_type, person_id, direction, gate_name)
        )
        gid = cur.fetchone()[0]
        if person_type == "student" and direction == "in":
            cur.execute(
                "INSERT INTO attendance (student_id, date, status) VALUES (%s, CURRENT_DATE, 'present') ON CONFLICT (student_id, date) DO NOTHING;",
                (person_id,)
            )
        conn.commit(); return gid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_rfid_gate_logs(date_str=None, person_type=None, limit=150):
    d_str = date_str or date.today().isoformat()
    conn = get_conn(); cur = conn.cursor()
    try:
        q = "SELECT id, person_type, person_id, direction, gate_name, swiped_at FROM rfid_gate_logs WHERE DATE(swiped_at)=%s"
        params = [d_str]
        if person_type:
            q += " AND person_type=%s"; params.append(person_type)
        q += " ORDER BY swiped_at DESC LIMIT %s;"; params.append(limit)
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        return [
            {"id": r[0], "person_type": r[1], "person_id": r[2],
             "direction": r[3], "gate_name": r[4], "swiped_at": r[5]} for r in rows
        ]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 68 — LIVE BUS GPS TRACKING & TRIP STATUS
# ============================================================
def update_bus_live_location(route_id, latitude, longitude, speed_kmph=0, trip_status="running", current_stop=""):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO bus_live_tracking
               (route_id, latitude, longitude, speed_kmph, trip_status, current_stop, updated_at)
               VALUES (%s,%s,%s,%s,%s,%s,NOW())
               ON CONFLICT (route_id) DO UPDATE SET
                 latitude=EXCLUDED.latitude, longitude=EXCLUDED.longitude,
                 speed_kmph=EXCLUDED.speed_kmph, trip_status=EXCLUDED.trip_status,
                 current_stop=EXCLUDED.current_stop, updated_at=NOW()
               RETURNING route_id;""",
            (route_id, float(latitude), float(longitude),
             float(speed_kmph or 0), trip_status, current_stop or None)
        )
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_bus_live_location(route_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT route_id, latitude, longitude, speed_kmph, trip_status, current_stop, updated_at FROM bus_live_tracking WHERE route_id=%s;", (route_id,))
        r = cur.fetchone()
        if not r:
            return None
        return {
            "route_id": r[0], "latitude": float(r[1]), "longitude": float(r[2]),
            "speed_kmph": float(r[3] or 0), "trip_status": r[4],
            "current_stop": r[5], "updated_at": r[6]
        }
    except Exception:
        return None
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 69 — TEACHER APPRAISAL & PERFORMANCE REVIEW
# ============================================================
def create_staff_appraisal(staff_id, review_period, punctuality_score, teaching_score, discipline_score, remarks="", admin_id=None):
    avg_score = round((float(punctuality_score) + float(teaching_score) + float(discipline_score)) / 3.0, 2)
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO staff_appraisals
               (staff_id, review_period, punctuality_score, teaching_score, discipline_score, overall_rating, remarks, reviewed_by)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id;""",
            (staff_id, review_period, float(punctuality_score),
             float(teaching_score), float(discipline_score), avg_score,
             remarks or None, admin_id)
        )
        aid = cur.fetchone()[0]; conn.commit(); return aid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_staff_appraisals(staff_id=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = """SELECT sa.id, sa.staff_id, s.name, s.role, sa.review_period,
                      sa.punctuality_score, sa.teaching_score, sa.discipline_score,
                      sa.overall_rating, sa.remarks, sa.created_at
               FROM staff_appraisals sa JOIN staff s ON s.id = sa.staff_id WHERE 1=1"""
        params = []
        if staff_id:
            q += " AND sa.staff_id=%s"; params.append(staff_id)
        q += " ORDER BY sa.created_at DESC;"
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        keys = [
            "id", "staff_id", "name", "role", "review_period",
            "punctuality_score", "teaching_score", "discipline_score",
            "overall_rating", "remarks", "created_at"
        ]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 70 — DEPARTMENT EXPENSE BUDGET VS ACTUAL
# ============================================================
def set_category_budget(month, category, allocated_amount):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO expense_budgets (month, category, allocated_amount)
               VALUES (%s,%s,%s)
               ON CONFLICT (month, category) DO UPDATE SET allocated_amount=EXCLUDED.allocated_amount
               RETURNING id;""",
            (month, category, float(allocated_amount))
        )
        bid = cur.fetchone()[0]; conn.commit(); return bid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_budget_vs_actual(month):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT eb.category, eb.allocated_amount,
                              COALESCE((SELECT SUM(e.amount) FROM expenses e
                                        WHERE e.category = eb.category
                                          AND TO_CHAR(e.expense_date, 'YYYY-MM') = eb.month), 0) AS spent
                       FROM expense_budgets eb WHERE eb.month=%s ORDER BY eb.category;""", (month,))
        rows = cur.fetchall()
        out = []
        for r in rows:
            alloc, spent = float(r[1] or 0), float(r[2] or 0)
            out.append({
                "category": r[0], "allocated": alloc, "spent": spent,
                "remaining": round(alloc - spent, 2),
                "exceeded": spent > alloc
            })
        return out
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 71 — PARENT POLLS & FEEDBACK SURVEYS
# ============================================================
def create_poll(question, options_list, target_class=None, expires_at=None, admin_id=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO school_polls (question, options, target_class, expires_at, is_active, created_by)
               VALUES (%s,%s::jsonb,%s,%s,TRUE,%s) RETURNING id;""",
            (question, _json.dumps(options_list), target_class or None,
             expires_at or None, admin_id)
        )
        pid = cur.fetchone()[0]; conn.commit(); return pid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def vote_poll(poll_id, parent_id, selected_option):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO poll_votes (poll_id, parent_id, selected_option)
               VALUES (%s,%s,%s)
               ON CONFLICT (poll_id, parent_id) DO UPDATE SET selected_option=EXCLUDED.selected_option
               RETURNING id;""",
            (poll_id, parent_id, selected_option)
        )
        vid = cur.fetchone()[0]; conn.commit(); return vid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_poll_results(poll_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, question, options, target_class, is_active FROM school_polls WHERE id=%s;", (poll_id,))
        p = cur.fetchone()
        if not p:
            return None
        opts = _json.loads(p[2]) if isinstance(p[2], str) else (p[2] or [])
        cur.execute("SELECT selected_option, COUNT(*) FROM poll_votes WHERE poll_id=%s GROUP BY selected_option;", (poll_id,))
        counts = dict(cur.fetchall())
        total_votes = sum(counts.values())
        breakdown = [
            {"option": o, "votes": counts.get(o, 0),
             "percent": round((counts.get(o, 0) / total_votes * 100), 1) if total_votes else 0}
            for o in opts
        ]
        return {
            "id": p[0], "question": p[1], "target_class": p[3],
            "is_active": p[4], "total_votes": total_votes, "results": breakdown
        }
    except Exception:
        return None
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 72 — PUBLIC CERTIFICATE VERIFICATION
# ============================================================
def verify_certificate_by_no(cert_no):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT c.cert_no, c.cert_type, c.issue_date, c.created_at,
                              s.name, s.roll_no, s.class_name, s.section, s.parent_name
                       FROM certificates c JOIN students s ON s.id = c.student_id
                       WHERE UPPER(c.cert_no) = UPPER(%s) LIMIT 1;""", (cert_no.strip(),))
        r = cur.fetchone()
        if not r:
            return None
        return {
            "valid": True, "cert_no": r[0], "cert_type": r[1],
            "issue_date": r[2] or r[3], "student_name": r[4],
            "roll_no": r[5], "class_name": r[6], "section": r[7],
            "parent_name": r[8]
        }
    except Exception:
        return None
    finally:
        cur.close(); conn.close()
# ============================================================
# SECTION 73 — STUDENT HOUSE & CLUB ALLOCATION
# ============================================================
def assign_student_house_club(student_id, house_name=None, club_name=None, role_in_club="Member"):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO student_house_clubs (student_id, house_name, club_name, role_in_club)
               VALUES (%s,%s,%s,%s)
               ON CONFLICT (student_id) DO UPDATE SET
                 house_name=COALESCE(%s, student_house_clubs.house_name),
                 club_name=COALESCE(%s, student_house_clubs.club_name),
                 role_in_club=COALESCE(%s, student_house_clubs.role_in_club),
                 updated_at=NOW()
               RETURNING id;""",
            (student_id, house_name, club_name, role_in_club,
             house_name, club_name, role_in_club)
        )
        hid = cur.fetchone()[0]; conn.commit(); return hid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_house_club_roster(house_name=None, club_name=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = """SELECT shc.id, shc.student_id, s.name, s.roll_no, s.class_name, s.section,
                      shc.house_name, shc.club_name, shc.role_in_club
               FROM student_house_clubs shc
               JOIN students s ON s.id = shc.student_id
               WHERE s.status='active'"""
        params = []
        if house_name:
            q += " AND shc.house_name=%s"; params.append(house_name)
        if club_name:
            q += " AND shc.club_name=%s"; params.append(club_name)
        q += " ORDER BY shc.house_name, s.class_name, s.name;"
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        keys = [
            "id", "student_id", "student_name", "roll_no", "class_name",
            "section", "house_name", "club_name", "role_in_club"
        ]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 74 — STAFF DOCUMENTS & VERIFICATION
# ============================================================
def add_staff_document(staff_id, doc_type, doc_title, file_url, verified=False):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO staff_documents (staff_id, doc_type, doc_title, file_url, verified)
               VALUES (%s,%s,%s,%s,%s) RETURNING id;""",
            (staff_id, doc_type, doc_title, file_url, bool(verified))
        )
        did = cur.fetchone()[0]; conn.commit(); return did
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_staff_documents(staff_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, staff_id, doc_type, doc_title, file_url, verified, uploaded_at FROM staff_documents WHERE staff_id=%s ORDER BY uploaded_at DESC;", (staff_id,))
        rows = cur.fetchall()
        keys = ["id", "staff_id", "doc_type", "doc_title", "file_url", "verified", "uploaded_at"]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()

def verify_staff_document(doc_id, verified=True):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("UPDATE staff_documents SET verified=%s WHERE id=%s RETURNING id;", (bool(verified), doc_id))
        res = cur.fetchone(); conn.commit(); return bool(res)
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 75 — SCHOLARSHIPS & FEE WAIVERS
# ============================================================
def add_student_scholarship(student_id, scheme_name, amount, academic_year=None, status="approved", remarks=""):
    ay = academic_year or get_current_academic_year()
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO student_scholarships
               (student_id, scheme_name, amount, academic_year, status, remarks)
               VALUES (%s,%s,%s,%s,%s,%s) RETURNING id;""",
            (student_id, scheme_name, float(amount), ay, status, remarks or None)
        )
        sid = cur.fetchone()[0]; conn.commit(); return sid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_student_scholarships(student_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, student_id, scheme_name, amount, academic_year, status, remarks, created_at FROM student_scholarships WHERE student_id=%s ORDER BY created_at DESC;", (student_id,))
        rows = cur.fetchall()
        keys = ["id", "student_id", "scheme_name", "amount", "academic_year", "status", "remarks", "created_at"]
        out = []
        for r in rows:
            d = dict(zip(keys, r))
            d["amount"] = float(d["amount"] or 0)
            out.append(d)
        return out
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 76 — LAB / EQUIPMENT ISSUE & RETURN
# ============================================================
def issue_inventory_item(item_id, borrower_type, borrower_id, qty, due_date=None, note=""):
    qty = int(qty)
    if qty <= 0:
        raise ValueError("Quantity 0 se zyada honi chahiye")
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT available_qty FROM inventory_items WHERE id=%s FOR UPDATE;", (item_id,))
        row = cur.fetchone()
        if not row or (row[0] or 0) < qty:
            raise ValueError("Inventory me itna available stock nahi hai")
        cur.execute("UPDATE inventory_items SET available_qty = available_qty - %s, updated_at=NOW() WHERE id=%s;", (qty, item_id))
        cur.execute(
            """INSERT INTO inventory_issues
               (item_id, borrower_type, borrower_id, qty_issued, due_date, note, status)
               VALUES (%s,%s,%s,%s,%s,%s,'issued') RETURNING id;""",
            (item_id, borrower_type, borrower_id, qty, due_date or None, note or None)
        )
        iid = cur.fetchone()[0]; conn.commit(); return iid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def return_inventory_item(issue_id, returned_qty=None, condition="good"):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT item_id, qty_issued, status FROM inventory_issues WHERE id=%s;", (issue_id,))
        row = cur.fetchone()
        if not row or row[2] != "issued":
            return False
        item_id, qty_issued, _ = row
        ret_q = int(returned_qty) if returned_qty is not None else int(qty_issued)
        cur.execute("UPDATE inventory_issues SET qty_returned=%s, return_condition=%s, returned_at=NOW(), status='returned' WHERE id=%s;", (ret_q, condition, issue_id))
        if condition != "damaged":
            cur.execute("UPDATE inventory_items SET available_qty = LEAST(quantity, available_qty + %s), updated_at=NOW() WHERE id=%s;", (ret_q, item_id))
        conn.commit(); return True
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_active_inventory_issues():
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("""SELECT ii.id, ii.item_id, inv.name, ii.borrower_type, ii.borrower_id,
                              ii.qty_issued, ii.due_date, ii.issued_at, ii.note
                       FROM inventory_issues ii
                       JOIN inventory_items inv ON inv.id = ii.item_id
                       WHERE ii.status='issued'
                       ORDER BY ii.issued_at DESC;""")
        rows = cur.fetchall()
        keys = ["id", "item_id", "item_name", "borrower_type", "borrower_id", "qty_issued", "due_date", "issued_at", "note"]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 77 — EXAM GRADING SCALE & GPA HELPER
# ============================================================
def calculate_grade_and_gpa(percentage):
    pct = float(percentage or 0)
    if pct >= 90:
        return {"grade": "A+", "gpa": 10.0, "remark": "Outstanding"}
    if pct >= 80:
        return {"grade": "A", "gpa": 9.0, "remark": "Excellent"}
    if pct >= 70:
        return {"grade": "B+", "gpa": 8.0, "remark": "Very Good"}
    if pct >= 60:
        return {"grade": "B", "gpa": 7.0, "remark": "Good"}
    if pct >= 50:
        return {"grade": "C", "gpa": 6.0, "remark": "Average"}
    if pct >= 33:
        return {"grade": "D", "gpa": 5.0, "remark": "Pass"}
    return {"grade": "F", "gpa": 0.0, "remark": "Needs Improvement"}


# ============================================================
# SECTION 78 — STUDENT COMPLETE LEDGER STATEMENT
# ============================================================
def get_student_ledger_statement(student_id):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT COALESCE(SUM(total_amount), 0) FROM bills WHERE student_id=%s;", (student_id,))
        total_billed = float(cur.fetchone()[0] or 0)
        cur.execute("SELECT COALESCE(SUM(amount), 0) FROM fee_payments WHERE student_id=%s;", (student_id,))
        total_paid = float(cur.fetchone()[0] or 0)
        cur.execute("SELECT COALESCE(SUM(amount), 0) FROM student_scholarships WHERE student_id=%s AND status='approved';", (student_id,))
        total_scholarship = float(cur.fetchone()[0] or 0)
        cur.execute("SELECT id, receipt_no, month, fee_type, amount, mode, paid_at FROM fee_payments WHERE student_id=%s ORDER BY paid_at DESC LIMIT 30;", (student_id,))
        payments = [
            {"id": r[0], "receipt_no": r[1], "month": r[2], "fee_type": r[3],
             "amount": float(r[4] or 0), "mode": r[5], "paid_at": r[6]} for r in cur.fetchall()
        ]
        net_due = max(total_billed - total_paid - total_scholarship, 0.0)
        return {
            "student_id": student_id,
            "total_billed": round(total_billed, 2),
            "total_paid": round(total_paid, 2),
            "total_scholarship": round(total_scholarship, 2),
            "net_due": round(net_due, 2),
            "payments": payments
        }
    except Exception:
        return {"student_id": student_id, "total_billed": 0, "total_paid": 0, "total_scholarship": 0, "net_due": 0, "payments": []}
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 79 — ACADEMIC TERMS / SEMESTERS
# ============================================================
def create_academic_term(academic_year, term_name, start_date, end_date, is_active=False):
    conn = get_conn(); cur = conn.cursor()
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

def get_academic_terms(academic_year=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        q = "SELECT id, academic_year, term_name, start_date, end_date, is_active FROM academic_terms WHERE 1=1"
        params = []
        if academic_year:
            q += " AND academic_year=%s"; params.append(academic_year)
        q += " ORDER BY start_date ASC;"
        cur.execute(q, tuple(params)); rows = cur.fetchall()
        keys = ["id", "academic_year", "term_name", "start_date", "end_date", "is_active"]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()


# ============================================================
# SECTION 80 — NOTIFICATION / REMINDER QUEUE
# ============================================================
def enqueue_notification(channel, recipient, message, scheduled_for=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """INSERT INTO notification_queue (channel, recipient, message, scheduled_for, status)
               VALUES (%s,%s,%s,%s,'queued') RETURNING id;""",
            (channel, recipient, message, scheduled_for or datetime.now())
        )
        qid = cur.fetchone()[0]; conn.commit(); return qid
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()

def get_queued_notifications(status="queued", limit=100):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT id, channel, recipient, message, scheduled_for, status, created_at FROM notification_queue WHERE status=%s ORDER BY scheduled_for ASC LIMIT %s;", (status, limit))
        rows = cur.fetchall()
        keys = ["id", "channel", "recipient", "message", "scheduled_for", "status", "created_at"]
        return [dict(zip(keys, r)) for r in rows]
    except Exception:
        return []
    finally:
        cur.close(); conn.close()

def mark_notification_status(queue_id, status, error_msg=None):
    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute(
            """UPDATE notification_queue
               SET status=%s, error_msg=%s, processed_at=NOW()
               WHERE id=%s RETURNING id;""",
            (status, error_msg or None, queue_id)
        )
        res = cur.fetchone(); conn.commit(); return bool(res)
    except Exception:
        conn.rollback(); raise
    finally:
        cur.close(); conn.close()


# ============================================================
# END OF FILE
# ============================================================
