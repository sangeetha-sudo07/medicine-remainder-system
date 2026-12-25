from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from pathlib import Path
from datetime import date
import json
import uuid

app = Flask(__name__)
app.secret_key = "medicine-reminder-secret-key"

DATA_DIR = Path(__file__).resolve().parent / "instance"
DATA_FILE = DATA_DIR / "data.json"
DATA_DIR.mkdir(exist_ok=True)


def load_data():
    if not DATA_FILE.exists():
        return {"users": [], "medicines": [], "schedules": []}

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return {"users": [], "medicines": [], "schedules": []}


def save_data(data):
    DATA_DIR.mkdir(exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        confirm = request.form["confirm_password"]

        data = load_data()

        if not name or not email or not password:
            flash("Please fill in all fields.", "danger")

        elif password != confirm:
            flash("Passwords do not match.", "danger")

        elif len(password) < 6:
            flash("Password must contain at least 6 characters.", "danger")

        elif any(u["email"] == email for u in data["users"]):
            flash("Email already registered.", "danger")

        else:
            data["users"].append({
                "id": str(uuid.uuid4()),
                "name": name,
                "email": email,
                "password": generate_password_hash(password)
            })

            save_data(data)
            flash("Registration successful. Please login.", "success")
            return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        data = load_data()

        user = next(
            (u for u in data["users"] if u["email"] == email),
            None
        )

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    data = load_data()

    medicines = [
        m for m in data["medicines"]
        if m["user_id"] == session["user_id"]
    ]

    today = date.today().isoformat()

    schedules = [
        s for s in data["schedules"]
        if s["user_id"] == session["user_id"]
        and s["schedule_date"] == today
    ]

    medicine_names = {
        m["id"]: m["name"] for m in medicines
    }

    for s in schedules:
        s["medicine_name"] = medicine_names.get(
            s["medicine_id"], "Medicine"
        )

    schedules.sort(key=lambda x: x["schedule_time"])

    return render_template(
        "index.html",
        total_medicines=len(medicines),
        today_count=len(schedules),
        pending_count=sum(s["status"] == "Pending" for s in schedules),
        taken_count=sum(s["status"] == "Taken" for s in schedules),
        today_schedules=schedules,
        today=today
    )


@app.route("/add_medicine", methods=["GET", "POST"])
@login_required
def add_medicine():
    if request.method == "POST":
        name = request.form["name"].strip()
        dosage = request.form["dosage"].strip()
        frequency = request.form["frequency"]
        start_date = request.form["start_date"]
        end_date = request.form["end_date"]
        notes = request.form["notes"].strip()

        if not name or not dosage or not frequency or not start_date:
            flash("Please fill in all required fields.", "danger")

        elif end_date and end_date < start_date:
            flash("End date cannot be before start date.", "danger")

        else:
            data = load_data()

            data["medicines"].append({
                "id": str(uuid.uuid4()),
                "user_id": session["user_id"],
                "name": name,
                "dosage": dosage,
                "frequency": frequency,
                "start_date": start_date,
                "end_date": end_date,
                "notes": notes
            })

            save_data(data)
            flash("Medicine added successfully.", "success")
            return redirect(url_for("view_medicines"))

    return render_template("add_medicine.html")


@app.route("/schedule", methods=["GET", "POST"])
@login_required
def schedule():
    data = load_data()

    medicines = [
        m for m in data["medicines"]
        if m["user_id"] == session["user_id"]
    ]

    if request.method == "POST":
        medicine_id = request.form["medicine_id"]
        schedule_date = request.form["schedule_date"]
        schedule_time = request.form["schedule_time"]

        if not any(m["id"] == medicine_id for m in medicines):
            flash("Please select a valid medicine.", "danger")

        elif not schedule_date or not schedule_time:
            flash("Please select date and time.", "danger")

        else:
            data["schedules"].append({
                "id": str(uuid.uuid4()),
                "user_id": session["user_id"],
                "medicine_id": medicine_id,
                "schedule_date": schedule_date,
                "schedule_time": schedule_time,
                "status": "Pending"
            })

            save_data(data)
            flash("Schedule saved successfully.", "success")
            return redirect(url_for("history"))

    return render_template("schedule.html", medicines=medicines)


@app.route("/history")
@login_required
def history():
    data = load_data()

    medicines = [
        m for m in data["medicines"]
        if m["user_id"] == session["user_id"]
    ]

    medicine_names = {
        m["id"]: m["name"] for m in medicines
    }

    records = [
        s for s in data["schedules"]
        if s["user_id"] == session["user_id"]
    ]

    for r in records:
        r["medicine_name"] = medicine_names.get(
            r["medicine_id"], "Medicine"
        )

    records.sort(
        key=lambda r: (r["schedule_date"], r["schedule_time"]),
        reverse=True
    )

    return render_template("history.html", records=records)


@app.route("/update_status/<schedule_id>", methods=["POST"])
@login_required
def update_status(schedule_id):
    status = request.form["status"]

    if status not in ["Pending", "Taken", "Missed"]:
        flash("Invalid status.", "danger")
        return redirect(url_for("history"))

    data = load_data()

    record = next(
        (
            s for s in data["schedules"]
            if s["id"] == schedule_id
            and s["user_id"] == session["user_id"]
        ),
        None
    )

    if record:
        record["status"] = status
        save_data(data)
        flash("Status updated successfully.", "success")

    return redirect(request.referrer or url_for("history"))


@app.route("/edit_medicine/<medicine_id>", methods=["GET", "POST"])
@login_required
def edit_medicine(medicine_id):
    data = load_data()

    medicine = next(
        (
            m for m in data["medicines"]
            if m["id"] == medicine_id
            and m["user_id"] == session["user_id"]
        ),
        None
    )

    if not medicine:
        flash("Medicine not found.", "danger")
        return redirect(url_for("view_medicines"))

    if request.method == "POST":
        name = request.form["name"].strip()
        dosage = request.form["dosage"].strip()
        frequency = request.form["frequency"]
        start_date = request.form["start_date"]
        end_date = request.form["end_date"]
        notes = request.form["notes"].strip()

        if not name or not dosage or not frequency or not start_date:
            flash("Please fill in all required fields.", "danger")

        elif end_date and end_date < start_date:
            flash("End date cannot be before start date.", "danger")

        else:
            medicine.update({
                "name": name,
                "dosage": dosage,
                "frequency": frequency,
                "start_date": start_date,
                "end_date": end_date,
                "notes": notes
            })

            save_data(data)
            flash("Medicine updated successfully.", "success")
            return redirect(url_for("view_medicines"))

    return render_template(
        "add_medicine.html",
        medicine=medicine,
        editing=True
    )


@app.route("/delete_medicine/<medicine_id>", methods=["POST"])
@login_required
def delete_medicine(medicine_id):
    data = load_data()

    owned = any(
        m["id"] == medicine_id
        and m["user_id"] == session["user_id"]
        for m in data["medicines"]
    )

    if owned:
        data["medicines"] = [
            m for m in data["medicines"]
            if not (
                m["id"] == medicine_id
                and m["user_id"] == session["user_id"]
            )
        ]

        data["schedules"] = [
            s for s in data["schedules"]
            if not (
                s["medicine_id"] == medicine_id
                and s["user_id"] == session["user_id"]
            )
        ]

        save_data(data)
        flash("Medicine deleted successfully.", "success")

    return redirect(url_for("view_medicines"))


if __name__ == "__main__":
    app.run(debug=True)