import sqlite3
from flask import Flask, render_template, request, redirect, session
from logic import predict_disease, suggest_doctor, suggest_test

from models.review_data import reviews
from models.facility_data import facilities
from models.doctor_data import doctors   # 🔥 doctors from file

app = Flask(__name__)
app.secret_key = "secret123"

# ---------- DATABASE ----------

def init_db():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    # USERS
    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT, 
        password TEXT,
        name TEXT,
        age INTEGER,
        gender TEXT
    )
    """)

    # DOCTOR LOGIN
    c.execute("""
    CREATE TABLE IF NOT EXISTS doctor_users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        password TEXT,
        doctor_id INTEGER
    )
    """)

    # SLOTS
    c.execute("""
    CREATE TABLE IF NOT EXISTS slots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doctor_id INTEGER,
        date TEXT,
        time TEXT,
        is_booked INTEGER DEFAULT 0
    )
    """)

    # APPOINTMENTS
    c.execute("""
    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        doctor_id INTEGER,
        date TEXT,
        time TEXT,
        status TEXT DEFAULT 'Scheduled'
    )
    """)

    # HISTORY
    c.execute("""
    CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        symptoms TEXT,
        disease TEXT,
        doctor TEXT,
        test TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS facility_bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        facility TEXT,
        date TEXT,
        time TEXT,
        status TEXT DEFAULT 'Booked'
    )
    """)

    conn.commit()
    conn.close()


# ---------- HELPER FUNCTION ----------

def generate_credentials(name):
    name = name.replace("Dr.", "").strip().lower()
    parts = name.split()

    first = parts[0]
    last = parts[-1] if len(parts) > 1 else ""

    username = "dr" + first + last
    password = first + "123"

    return username, password


# ---------- SAMPLE DATA ----------

def insert_sample_data():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    # 🔥 AUTO DOCTOR LOGIN GENERATION
    if not c.execute("SELECT * FROM doctor_users").fetchone():
        for d in doctors:
            username, password = generate_credentials(d["name"])

            c.execute("""
                INSERT INTO doctor_users (username, password, doctor_id)
                VALUES (?, ?, ?)
            """, (username, password, d["id"]))

    from datetime import date, timedelta

    if not c.execute("SELECT * FROM slots").fetchone():
        today = date.today()

        for d in doctors:
            for i in range(3):  # next 3 days
                slot_date = str(today + timedelta(days=i))

                c.execute("INSERT INTO slots (doctor_id,date,time) VALUES (?,?,?)",
                        (d["id"], slot_date, "10:00 AM"))

                c.execute("INSERT INTO slots (doctor_id,date,time) VALUES (?,?,?)",
                        (d["id"], slot_date, "12:00 PM"))


init_db()
insert_sample_data()

# ---------- TOP DOCTOR LOGIC ----------

def get_top_doctors():
    top = {}

    for d in doctors:
        spec = d["specialization"]

        if spec not in top or d["experience"] > top[spec]["experience"]:
            top[spec] = d

    return list(top.values())

from datetime import datetime

def update_appointment_status():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    now = datetime.now()

    appointments = c.execute("""
        SELECT id, date, time FROM appointments
        WHERE status='Scheduled'
    """).fetchall()

    for a in appointments:
        try:
            appt_time = datetime.strptime(a[1] + " " + a[2], "%Y-%m-%d %I:%M %p")

            if now > appt_time:
                c.execute("""
                    UPDATE appointments
                    SET status='Completed'
                    WHERE id=?
                """, (a[0],))
        except:
            pass

    conn.commit()
    conn.close()


# ---------- USER AUTH ----------

@app.route("/")
def login():
    return render_template("login.html")


@app.route("/register")
def register():
    return render_template("register.html")


@app.route("/register_user", methods=["POST"])
def register_user():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("""
        INSERT INTO users (username, password, name, age, gender)
        VALUES (?, ?, ?, ?, ?)
    """, (
        request.form["username"],
        request.form["password"],
        request.form["name"],
        request.form["age"],
        request.form["gender"]
    ))

    conn.commit()
    conn.close()
    return redirect("/")


@app.route("/login_user", methods=["POST"])
def login_user():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    user = c.execute("""
        SELECT * FROM users WHERE username=? AND password=?
    """, (
        request.form["username"],
        request.form["password"]
    )).fetchone()

    if user:
        session["user_id"] = user[0]
        return redirect("/dashboard")

    return render_template("login.html", error="Invalid Login")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# ---------- DOCTOR CREDENTIAL GENERATOR ----------

def generate_credentials(name):
    name = name.replace("Dr.", "").strip().lower()
    parts = name.split()

    first = parts[0]
    last = parts[-1] if len(parts) > 1 else ""

    username = "dr" + first + last
    password = first + "123"

    return username, password


# ---------- SAMPLE DATA ----------

def insert_sample_data():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    # ✅ Ensure doctor login always exists
    for d in doctors:
        username, password = generate_credentials(d["name"])

        exists = c.execute("""
            SELECT 1 FROM doctor_users WHERE username=?
        """, (username,)).fetchone()

        if not exists:
            c.execute("""
                INSERT INTO doctor_users (username, password, doctor_id)
                VALUES (?, ?, ?)
            """, (username, password, d["id"]))

    from datetime import date, timedelta

    if not c.execute("SELECT * FROM slots").fetchone():
        today = date.today()

        for d in doctors:
            for i in range(10):
                slot_date = str(today + timedelta(days=i))

                c.execute("INSERT INTO slots (doctor_id,date,time) VALUES (?,?,?)",
                          (d["id"], slot_date, "10:00 AM"))

                c.execute("INSERT INTO slots (doctor_id,date,time) VALUES (?,?,?)",
                          (d["id"], slot_date, "12:00 PM"))

    conn.commit()
    conn.close()


init_db()
insert_sample_data()

# ---------- DASHBOARD ----------

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect("/")

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    user = c.execute(
        "SELECT name FROM users WHERE id=?",
        (session["user_id"],)
    ).fetchone()

    conn.close()

    # 🔥 FULL LIST
    from models.doctor_data import doctors

    # 🔥 TOP DOCTORS (sorted by experience)
    top_doctors = sorted(
        doctors,
        key=lambda x: x["experience"],
        reverse=True
    )[:6]

    return render_template(
        "dashboard.html",
        username=user[0],
        doctors=doctors,          # ✅ full list
        top_doctors=top_doctors,  # ✅ top doctors
        reviews=reviews,
        facilities=facilities
    )


# ---------- OUR DOCTORS ----------

@app.route("/our_doctors")
def our_doctors():
    if "user_id" not in session:
        return redirect("/")

    return render_template("our_doctors.html", doctors=doctors)


# ---------- DOCTOR DASHBOARD ----------
from datetime import date

@app.route("/doctor_dashboard")
def doctor_dashboard():

    if "doctor_id" not in session:
        return redirect("/")

    # ✅ Doctor name
    doctor = next((d for d in doctors if d["id"] == session["doctor_id"]), None)
    doctor_name = doctor["name"] if doctor else "Doctor"

    today = str(date.today())

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    # 📊 Today's appointments count
    today_count = c.execute("""
        SELECT COUNT(*) FROM appointments
        WHERE doctor_id=? AND date=? AND status='Scheduled'
    """, (session["doctor_id"], today)).fetchone()[0]

    # 🟢 Available slots count
    slots_count = c.execute("""
        SELECT COUNT(*) FROM slots
        WHERE doctor_id=? AND date=? AND is_booked=0
    """, (session["doctor_id"], today)).fetchone()[0]

    # 📅 Today's schedule
    today_schedule = c.execute("""
        SELECT time FROM appointments
        WHERE doctor_id=? AND date=? AND status='Scheduled'
        ORDER BY time
    """, (session["doctor_id"], today)).fetchall()

    conn.close()

    return render_template(
        "doctor_dashboard.html",
        doctor_name=doctor_name,
        today_count=today_count,
        slots_count=slots_count,
        today_schedule=today_schedule
    )

# ---------- COMPLETE / CANCEL ----------

@app.route("/complete/<int:id>")
def complete(id):
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("UPDATE appointments SET status='Completed' WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/doctor_dashboard")


@app.route("/cancel/<int:id>")
def cancel(id):
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("UPDATE appointments SET status='Cancelled' WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/doctor_dashboard")


# ---------- PATIENT HISTORY ----------

@app.route("/patient_history/<name>")
def patient_history(name):
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    data = c.execute("""
        SELECT symptoms, disease, test
        FROM history
        JOIN users ON history.user_id = users.id
        WHERE users.name = ?
    """, (name,)).fetchall()

    conn.close()

    return render_template("patient_history.html", data=data, name=name)


@app.route("/add_slot", methods=["POST"])
def add_slot():
    if "doctor_id" not in session:
        return redirect("/doctor_login")

    date = request.form.get("date")
    shift = request.form.get("shift")

    if shift == "morning":
        times = ["09:00 AM", "10:00 AM", "11:00 AM"]
    elif shift == "afternoon":
        times = ["12:00 PM", "01:00 PM", "02:00 PM"]
    else:
        times = ["04:00 PM", "05:00 PM", "06:00 PM"]

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    for t in times:
        c.execute("""
            INSERT INTO slots (doctor_id, date, time)
            VALUES (?, ?, ?)
        """, (session["doctor_id"], date, t))

    conn.commit()
    conn.close()

    return redirect("/doctor_slots")


@app.route("/chat", methods=["GET", "POST"])
def chat():

    # ---------------- GET ----------------
    if request.method == "GET":
        session["chat_state"] = "ask_symptoms"
        session["options"] = ["Fever", "Skin Rash", "Chest Pain", "Joint Pain"]
        return render_template("chat.html")

    # ---------------- POST ----------------
    msg = request.form["message"]
    msg_lower = msg.lower().strip()

    if "chat_state" not in session:
        session["chat_state"] = "ask_symptoms"

    # ---------------- GLOBAL ACTIONS ----------------
    if msg_lower == "book again":
        session["chat_state"] = "ask_symptoms"
        session["options"] = ["Fever", "Skin Rash", "Chest Pain", "Joint Pain"]
        return {"reply": "🩺 What symptoms are you facing?", "options": session["options"]}

    elif msg_lower == "view appointments":
        return {"reply": "👉 Opening your appointments...", "redirect": "/appointments", "options": []}

    elif msg_lower == "dashboard":
        return {"reply": "👉 Redirecting to dashboard...", "redirect": "/dashboard", "options": []}

    # ---------------- NO SLOT HANDLER ----------------
    if session.get("chat_state") == "no_slots":

        if msg_lower == "try another date":
            session["chat_state"] = "choose_date"
            return {
                "reply": "📅 Select another date",
                "options": [],
                "show_date_picker": True
            }

        elif msg_lower == "change doctor":
            session["chat_state"] = "choose_doctor"

            doctor_list_text = "<br>".join(
                [f"{i+1}. {d['name']} ({d['experience']} yrs)"
                 for i, d in enumerate(session["doctor_list"])]
            )

            return {
                "reply": f"👨‍⚕️ Choose another doctor:<br>{doctor_list_text}",
                "options": [str(i+1) for i in range(len(session["doctor_list"]))]
            }

        elif msg_lower == "start over":
            session["chat_state"] = "ask_symptoms"
            session["options"] = ["Fever", "Skin Rash", "Chest Pain", "Joint Pain"]
            return {"reply": "🩺 What symptoms are you facing?", "options": session["options"]}

    # ---------------- STEP 1 ----------------
    if session["chat_state"] == "ask_symptoms":

        disease = predict_disease(msg.split(","))
        doctor_type = suggest_doctor(disease)
        test = suggest_test(disease)

        session["doctor_type"] = doctor_type

        session["chat_state"] = "confirm_booking"
        session["options"] = ["Yes", "No"]

        return {
            "reply": f"""
            🩺 Possible Disease: {disease}<br>
            👨‍⚕️ Recommended Doctor: {doctor_type}<br>
            🧪 Suggested Test: {test}<br><br>
            Do you want to book an appointment?
            """,
            "options": session["options"]
        }

    # ---------------- STEP 2 ----------------
    elif session["chat_state"] == "confirm_booking":

        if msg_lower == "yes":

            filtered = [d for d in doctors if d["specialization"] == session["doctor_type"]]

            session["doctor_list"] = filtered
            session["chat_state"] = "choose_doctor"

            doctor_list_text = "<br>".join(
                [f"{i+1}. {d['name']} ({d['experience']} yrs)"
                 for i, d in enumerate(filtered)]
            )

            return {
                "reply": f"👨‍⚕️ Available Doctors:<br>{doctor_list_text}",
                "options": [str(i+1) for i in range(len(filtered))]
            }

        else:
            session["chat_state"] = "ask_symptoms"
            session["options"] = ["Fever", "Skin Rash", "Chest Pain", "Joint Pain"]
            return {
                "reply": "👍 Okay! Stay safe.",
                "options": session["options"]
            }

    # ---------------- STEP 3 ----------------
    elif session["chat_state"] == "choose_doctor":

        try:
            index = int(msg) - 1
            doctor = session["doctor_list"][index]

            session["doctor_id"] = doctor["id"]
            session["chat_state"] = "choose_date"

            return {
                "reply": "📅 Please select a date",
                "options": [],
                "show_date_picker": True
            }

        except:
            return {
                "reply": "❌ Invalid selection.",
                "options": [str(i+1) for i in range(len(session["doctor_list"]))]
            }

    # ---------------- STEP 4 (FIXED) ----------------
    elif session["chat_state"] == "choose_date":

        from datetime import datetime, timedelta

        # Convert keywords
        if msg_lower == "today":
            msg = datetime.now().strftime("%Y-%m-%d")
        elif msg_lower == "tomorrow":
            msg = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        elif msg_lower == "day after":
            msg = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%d")

        session["selected_date"] = msg

        conn = sqlite3.connect("database.db")
        c = conn.cursor()

        slots = c.execute("""
            SELECT id, time FROM slots
            WHERE doctor_id=? AND date=? AND is_booked=0
        """, (session["doctor_id"], msg)).fetchall()

        conn.close()

        # ❌ NO SLOTS
        if not slots:
            session["chat_state"] = "no_slots"
            session["options"] = ["Try Another Date", "Change Doctor", "Start Over"]

            return {
                "reply": f"❌ No slots available on {msg}<br><br>👉 Try another option:",
                "options": session["options"]
            }

        # ✅ SHOW SLOTS (FIXED)
        session["slots"] = slots
        session["chat_state"] = "show_slots"

        slot_text = "<br>".join(
            [f"{i+1}. {s[1]}" for i, s in enumerate(slots)]
        )

        return {
            "reply": f"🕒 Available Slots on {msg}:<br>{slot_text}",
            "options": [str(i+1) for i in range(len(slots))]
        }

    # ---------------- STEP 5 ----------------
    elif session["chat_state"] == "show_slots":

        try:
            index = int(msg) - 1
            slot = session["slots"][index]

            conn = sqlite3.connect("database.db")
            c = conn.cursor()

            # Book slot
            c.execute("UPDATE slots SET is_booked=1 WHERE id=?", (slot[0],))

            c.execute("""
                INSERT INTO appointments (user_id, doctor_id, date, time)
                VALUES (?, ?, ?, ?)
            """, (
                session["user_id"],
                session["doctor_id"],
                session["selected_date"],
                slot[1]
            ))

            conn.commit()
            conn.close()

            session["chat_state"] = "done"

            return {
                "reply": f"✅ Appointment booked on {session['selected_date']} at {slot[1]}",
                "options": ["Book Again", "View Appointments", "Dashboard"]
            }

        except:
            return {
                "reply": "❌ Invalid slot selection.",
                "options": [str(i+1) for i in range(len(session["slots"]))]
            }

    # ---------------- FINAL ----------------
    return {
        "reply": "✅ Done!",
        "options": ["Book Again", "View Appointments", "Dashboard"]
    }

# ---------- OTHER ROUTES ----------

@app.route("/history")
def history():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    data = c.execute("""
        SELECT symptoms, disease, doctor, test
        FROM history
        WHERE user_id=?
    """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template("history.html", data=data)


@app.route("/appointments")
def appointments():
    update_appointment_status() # 🔥 ADD THIS
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    upcoming = c.execute("""
        SELECT id, date, time, status
        FROM appointments
        WHERE user_id=? AND status='Scheduled'
        ORDER BY date
    """, (session["user_id"],)).fetchall()

    history = c.execute("""
        SELECT id, date, time, status
        FROM appointments
        WHERE user_id=? AND status!='Scheduled'
        ORDER BY date DESC
    """, (session["user_id"],)).fetchall()

    # 🔥 GET FACILITY BOOKINGS
    facility = c.execute("""
        SELECT id, facility, date, time, status
        FROM facility_bookings
        WHERE user_id=?
        ORDER BY date
    """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template(
    "appointments.html",
    upcoming=upcoming,
    history=history,
    facility=facility   # ✅ NEW
)


@app.route("/profile")
def profile():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    user = c.execute("""
        SELECT username, name, age, gender
        FROM users
        WHERE id=?
    """, (session["user_id"],)).fetchone()

    conn.close()

    return render_template("profile.html", user=user)

# ---------- DOCTOR AUTH ----------

@app.route("/doctor_login")
def doctor_login():
    return render_template("doctor_login.html")


@app.route("/doctor_login_user", methods=["POST"])
def doctor_login_user():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    doc = c.execute("""
        SELECT * FROM doctor_users WHERE username=? AND password=?
    """, (
        request.form["username"],
        request.form["password"]
    )).fetchone()

    if doc:
        session["doctor_id"] = doc[3]
        return redirect("/doctor_dashboard")

    return render_template("doctor_login.html", error="Invalid Login")


@app.route("/doctor_logout")
def doctor_logout():
    session.pop("doctor_id", None)
    return redirect("/doctor_login")

@app.route("/doctor_slots")
def doctor_slots():
    if "doctor_id" not in session:
        return redirect("/doctor_login")

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    slots = c.execute("""
        SELECT id, date, time, is_booked
        FROM slots
        WHERE doctor_id=?
        ORDER BY date
    """, (session["doctor_id"],)).fetchall()

    conn.close()

    return render_template("doctor_slots.html", slots=slots)

@app.route("/doctor_appointments")
def doctor_appointments():
    update_appointment_status()   # 🔥 ADD THIS
    if "doctor_id" not in session:
        return redirect("/doctor_login")

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    data = c.execute("""
        SELECT users.name, appointments.date, appointments.time, appointments.status
        FROM appointments
        JOIN users ON appointments.user_id = users.id
        WHERE appointments.doctor_id = ?
    """, (session["doctor_id"],)).fetchall()

    conn.close()

    return render_template("doctor_patients.html", data=data)

@app.route("/doctor_patients")
def doctor_patients():
    if "doctor_id" not in session:
        return redirect("/doctor_login")

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    patients = c.execute("""
        SELECT DISTINCT users.name
        FROM appointments
        JOIN users ON appointments.user_id = users.id
        WHERE appointments.doctor_id=?
    """, (session["doctor_id"],)).fetchall()

    conn.close()

    return render_template("doctor_patients.html", patients=patients)

@app.route("/doctor_profile")
def doctor_profile():
    if "doctor_id" not in session:
        return redirect("/doctor_login")

    doctor = next((d for d in doctors if d["id"] == session["doctor_id"]), None)

    return render_template("doctor_profile.html", doctor=doctor)


@app.route("/delete_slot/<int:id>")
def delete_slot(id):
    if "doctor_id" not in session:
        return redirect("/doctor_login")

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    slot = c.execute("""
        SELECT is_booked FROM slots
        WHERE id=? AND doctor_id=?
    """, (id, session["doctor_id"])).fetchone()

    if slot and slot[0] == 0:
        c.execute("""
            DELETE FROM slots
            WHERE id=? AND doctor_id=?
        """, (id, session["doctor_id"]))
        conn.commit()

    conn.close()

    return redirect("/doctor_slots")

@app.route("/cancel_appointment/<int:id>")
def cancel_appointment(id):
    if "user_id" not in session:
        return redirect("/")

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    # Get slot info
    appt = c.execute("""
        SELECT doctor_id, date, time FROM appointments
        WHERE id=? AND user_id=?
    """, (id, session["user_id"])).fetchone()

    if appt:
        # Free slot again
        c.execute("""
            UPDATE slots
            SET is_booked=0
            WHERE doctor_id=? AND date=? AND time=?
        """, (appt[0], appt[1], appt[2]))

        # Mark cancelled
        c.execute("""
            UPDATE appointments
            SET status='Cancelled'
            WHERE id=?
        """, (id,))

    conn.commit()
    conn.close()

    return redirect("/appointments")

@app.route("/reschedule/<int:id>")
def reschedule(id):
    session["reschedule_id"] = id
    return redirect("/chat")


@app.route("/doctor/<int:doc_id>")
def doctor_profileds(doc_id):

    from models.doctor_data import doctors

    doctor = next((d for d in doctors if d["id"] == doc_id), None)

    if not doctor:
        return "Doctor not found"

    return render_template("doctor_profileds.html", doctor=doctor)

@app.route("/doctors")
def all_doctors():

    if "user_id" not in session:
        return redirect("/")

    from models.doctor_data import doctors

    spec = request.args.get("spec")
    search = request.args.get("search")

    filtered = doctors

    # 🔍 SEARCH
    if search:
        search = search.lower()
        filtered = [
            d for d in filtered
            if search in d["name"].lower()
            or search in d["specialization"].lower()
        ]

    # 🎯 FILTER
    if spec:
        filtered = [
            d for d in filtered
            if d["specialization"] == spec
        ]

    return render_template("our_doctors.html", doctors=filtered)

@app.route("/book_facility/<name>")
def book_facility(name):
    return render_template("book_facility.html", facility=name)


@app.route("/confirm_facility_booking", methods=["POST"])
def confirm_facility_booking():

    if "user_id" not in session:
        return redirect("/")

    facility = request.form["facility"]
    date = request.form["date"]
    time = request.form["time"]

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("""
        INSERT INTO facility_bookings (user_id, facility, date, time)
        VALUES (?, ?, ?, ?)
    """, (session["user_id"], facility, date, time))

    conn.commit()
    conn.close()

    return redirect("/appointments")

@app.route("/cancel_facility/<int:id>")
def cancel_facility(id):

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("""
        UPDATE facility_bookings
        SET status='Cancelled'
        WHERE id=?
    """, (id,))

    conn.commit()
    conn.close()

    return redirect("/appointments")

# ---------- RUN ----------

if __name__ == "__main__":
    app.run(debug=True)