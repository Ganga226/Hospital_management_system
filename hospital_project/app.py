from flask import Flask, render_template, request, redirect, session
import sqlite3
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "hospital_system_key"

DB_NAME = "my_hospital.db"

# ================= DATABASE =================
def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT UNIQUE,
            password TEXT,
            role TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            specialization TEXT,
            doctor TEXT,
            date TEXT,
            time TEXT,
            age INTEGER,
            gender TEXT,
            phone TEXT,
            notes TEXT,
            status TEXT DEFAULT 'Pending'
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS prescriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id INTEGER UNIQUE,
            doctor_name TEXT,
            patient_name TEXT,
            specialization TEXT,
            age INTEGER,
            date TEXT,
            prescription_text TEXT
        )
    """)

    conn.commit()
    conn.close()


init_db()

# ================= DOCTORS =================
specializations = {
    "Cardiologist": ["Ravi", "Nandu", "Mokshitha"],
    "Dentist": ["Ganga", "Harsha", "Madhu"],
    "Gynecologist": ["Murali", "Lakshmi", "Purnima"],
    "Orthopedic": ["Kundana", "Bavana", "Devansh"],
    "Pediatrician": ["Sunitha", "Bhagya", "naresh"]
}

# ================= SLOTS =================
def get_all_slots():
    slots = []
    hour = 9
    while hour <= 21:
        slots.append(f"{hour:02d}:00")
        if hour != 21:
            slots.append(f"{hour:02d}:30")
        hour += 1
    return slots

# ================= TIME CHECK =================
def is_within_appointment_time(date_str, time_str):
    try:
        appt_dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
        now = datetime.now()

        start = appt_dt - timedelta(minutes=30)
        end = appt_dt + timedelta(minutes=30)

        return start <= now <= end
    except:
        return False

# ================= AUTO COMPLETE =================
def auto_mark_completed():
    conn = get_db()
    conn.execute("""
        UPDATE appointments
        SET status='Completed'
        WHERE id IN (
            SELECT a.id FROM appointments a
            JOIN prescriptions p ON a.id = p.appointment_id
        )
    """)
    conn.commit()
    conn.close()

# ================= HOME =================
@app.route("/")
def home():
    return render_template("home.html")

# ================= DOCTOR LOGIN =================
@app.route("/doctor", methods=["GET", "POST"])
def doctor():
    conn = get_db()
    msg = None

    if request.method == "POST":
        user = conn.execute("""
            SELECT * FROM users
            WHERE email=? AND role='doctor'
        """, (request.form["email"],)).fetchone()

        if user and check_password_hash(user["password"], request.form["password"]):
            session["doctor_id"] = user["id"]
            session["doctor_name"] = user["name"]
            session["role"] = "doctor"

            conn.close()
            return redirect("/doctor_dashboard")

        msg = "Invalid doctor login ❌"

    conn.close()
    return render_template("doctor_login.html", msg=msg)

# ================= PATIENT =================
@app.route("/patient", methods=["GET", "POST"])
def patient():
    conn = get_db()
    msg = None

    if request.method == "POST" and "login" in request.form:
        user = conn.execute("""
            SELECT * FROM users
            WHERE email=? AND role='patient'
        """, (request.form["email"],)).fetchone()

        if user and check_password_hash(user["password"], request.form["password"]):
            session["name"] = user["name"]
            session["user_id"] = user["id"]
            session["role"] = "patient"
            conn.close()
            return redirect("/book")

        msg = "Invalid login ❌"

    # ================= UPDATED REGISTER BLOCK =================
    if request.method == "POST" and "register" in request.form:
        try:
            hashed = generate_password_hash(request.form["password"])

            conn.execute("""
                INSERT INTO users (name, email, password, role)
                VALUES (?, ?, ?, 'patient')
            """, (
                request.form["name"],
                request.form["email"],
                hashed
            ))

            conn.commit()
            msg = "Registered successfully ✅"

        except:
            msg = "Email already exists ❌"

    conn.close()
    return render_template("patient_auth.html", msg=msg)

# ================= BOOK =================
@app.route("/book", methods=["GET", "POST"])
def book():
    if session.get("role") != "patient":
        return redirect("/patient")

    conn = get_db()
    msg = None
    slots = get_all_slots()

    if request.method == "POST":
        conn.execute("""
            INSERT INTO appointments 
            (user_id, specialization, doctor, date, time, age, gender, phone, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            session["user_id"],
            request.form["specialization"],
            request.form["doctor"],
            request.form["date"],
            request.form["time"],
            request.form["age"],
            request.form["gender"],
            request.form["phone"],
            request.form.get("notes", "")
        ))

        conn.commit()
        msg = "✅ Appointment booked"

    conn.close()
    return render_template("book.html",
                           name=session["name"],
                           msg=msg,
                           specializations=specializations,
                           slots=slots)

# ================= CANCEL =================
@app.route("/cancel/<int:id>")
def cancel_appointment(id):
    if session.get("role") != "patient":
        return redirect("/patient")

    conn = get_db()
    conn.execute("""
        UPDATE appointments
        SET status='Cancelled'
        WHERE id=? AND user_id=?
    """, (id, session["user_id"]))
    conn.commit()
    conn.close()

    return redirect("/my_appointments")

# ================= PRESCRIPTION =================
@app.route("/write_prescription/<int:id>", methods=["GET", "POST"])
def write_prescription(id):
    if session.get("role") != "doctor":
        return redirect("/doctor")

    conn = get_db()

    appt = conn.execute("""
        SELECT users.name, appointments.*
        FROM appointments
        JOIN users ON users.id = appointments.user_id
        WHERE appointments.id=?
    """, (id,)).fetchone()

    if not appt:
        return "Appointment not found ❌"

    if appt["status"] != "Pending":
        return "❌ Already processed"

    if not is_within_appointment_time(appt["date"], appt["time"]):
        return "❌ Allowed only during appointment time"

    if request.method == "POST":
        conn.execute("""
            INSERT OR REPLACE INTO prescriptions
            (appointment_id, doctor_name, patient_name, specialization, age, date, prescription_text)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            id,
            session["doctor_name"],
            appt["name"],
            appt["specialization"],
            appt["age"],
            appt["date"],
            request.form["prescription"]
        ))

        conn.execute("""
            UPDATE appointments SET status='Completed' WHERE id=?
        """, (id,))

        conn.commit()
        conn.close()
        return redirect("/doctor_dashboard")

    conn.close()
    return render_template("prescription_form.html", appt=appt)

# ================= VIEW PRESCRIPTION =================
@app.route("/view_prescription/<int:id>")
def view_prescription(id):
    conn = get_db()

    data = conn.execute("""
        SELECT p.*, a.doctor, u.name AS patient_name
        FROM prescriptions p
        JOIN appointments a ON a.id = p.appointment_id
        JOIN users u ON u.id = a.user_id
        WHERE p.appointment_id=?
    """, (id,)).fetchone()

    conn.close()

    if not data:
        return "Not found ❌"

    return render_template("view_prescription.html", data=data)

# ================= MY APPOINTMENTS =================
@app.route("/my_appointments")
def my_appointments():
    if session.get("role") != "patient":
        return redirect("/patient")

    auto_mark_completed()

    filter_type = request.args.get("filter", "all")

    conn = get_db()

    query = """
        SELECT appointments.*, prescriptions.prescription_text
        FROM appointments
        LEFT JOIN prescriptions 
        ON appointments.id = prescriptions.appointment_id
        WHERE appointments.user_id=?
    """

    params = [session["user_id"]]
    today = datetime.now().strftime("%Y-%m-%d")

    if filter_type == "today":
        query += " AND appointments.date=?"
        params.append(today)
    elif filter_type == "upcoming":
        query += " AND appointments.date>?"
        params.append(today)
    elif filter_type == "completed":
        query += " AND appointments.status='Completed'"

    data = conn.execute(query, params).fetchall()
    conn.close()

    return render_template("my_appointments.html",
                           data=data,
                           filter_type=filter_type)

# ================= DOCTOR DASHBOARD =================
@app.route("/doctor_dashboard", methods=["GET", "POST"])
def doctor_dashboard():
    if "doctor_name" not in session:
        return redirect("/doctor")

    search = request.form.get("search", "")
    selected_date = request.form.get("date", "")
    selected_status = request.form.get("status", "")

    conn = get_db()

    query = """
        SELECT appointments.*, users.name
        FROM appointments
        JOIN users ON users.id = appointments.user_id
        WHERE appointments.doctor=?
    """

    params = [session["doctor_name"]]

    if search:
        query += " AND users.name LIKE ?"
        params.append(f"%{search}%")

    if selected_date:
        query += " AND appointments.date=?"
        params.append(selected_date)

    if selected_status:
        query += " AND appointments.status=?"
        params.append(selected_status)

    data = conn.execute(query, params).fetchall()
    conn.close()

    data = [dict(row) for row in data]

    for a in data:
        a["can_write"] = (
            a["status"] == "Pending"
            and is_within_appointment_time(a["date"], a["time"])
        )

    return render_template("doctor_dashboard.html",
                           appointments=data,
                           search=search,
                           selected_date=selected_date,
                           selected_status=selected_status)

# ================= RECEPTIONIST =================
@app.route("/receptionist")
def receptionist():
    conn = get_db()

    # filters from URL (GET method)
    doctor = request.args.get("doctor", "")
    date = request.args.get("date", "")
    status = request.args.get("status", "")
    search = request.args.get("search", "")

    # base query
    query = """
        SELECT appointments.*, users.name
        FROM appointments
        JOIN users ON users.id = appointments.user_id
        WHERE 1=1
    """

    params = []

    # patient search
    if search:
        query += " AND users.name LIKE ?"
        params.append(f"%{search}%")

    # doctor filter
    if doctor:
        query += " AND appointments.doctor = ?"
        params.append(doctor)

    # date filter
    if date:
        query += " AND appointments.date = ?"
        params.append(date)

    # status filter
    if status:
        query += " AND appointments.status = ?"
        params.append(status)

    data = conn.execute(query, params).fetchall()
    conn.close()

    # ✅ build doctors list for dropdown
    doctors_list = []
    for spec in specializations:
        doctors_list.extend(specializations[spec])

    return render_template(
        "receptionist.html",
        appointments=data,
        search=search,
        doctor=doctor,
        date=date,
        status=status,
        doctors_list=doctors_list
    )

# ================= LOGOUT =================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ================= RUN =================
if __name__ == "__main__":
    app.run(debug=True)
