from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from config import Config
from models import db, User, Student, Company, PlacementDrive, Application

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Create DB & default admin
@app.before_first_request
def create_tables():
    db.create_all()
    if not User.query.filter_by(role="admin").first():
        admin = User(
            username="admin",
            email="admin@portal.com",
            password=generate_password_hash("admin123"),
            role="admin"
        )
        db.session.add(admin)
        db.session.commit()

@app.route("/")
def index():
    return render_template("index.html")

# ---------------- LOGIN ----------------
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(email=request.form["email"]).first()
        if user and check_password_hash(user.password, request.form["password"]):
            if not user.active:
                flash("Account Deactivated")
                return redirect(url_for("login"))
            login_user(user)
            return redirect(url_for(f"{user.role}_dashboard"))
        flash("Invalid Credentials")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("index"))

# ---------------- STUDENT REGISTER ----------------
@app.route("/register_student", methods=["GET","POST"])
def register_student():
    if request.method == "POST":
        user = User(
            username=request.form["username"],
            email=request.form["email"],
            password=generate_password_hash(request.form["password"]),
            role="student"
        )
        db.session.add(user)
        db.session.commit()

        student = Student(
            user_id=user.id,
            name=request.form["name"],
            course=request.form["course"],
            cgpa=request.form["cgpa"]
        )
        db.session.add(student)
        db.session.commit()
        flash("Student Registered")
        return redirect(url_for("login"))
    return render_template("register_student.html")

# ---------------- COMPANY REGISTER ----------------
@app.route("/register_company", methods=["GET","POST"])
def register_company():
    if request.method == "POST":
        user = User(
            username=request.form["username"],
            email=request.form["email"],
            password=generate_password_hash(request.form["password"]),
            role="company"
        )
        db.session.add(user)
        db.session.commit()

        company = Company(
            user_id=user.id,
            company_name=request.form["company_name"],
            hr_contact=request.form["hr_contact"],
            website=request.form["website"]
        )
        db.session.add(company)
        db.session.commit()
        flash("Company Registered. Await Admin Approval")
        return redirect(url_for("login"))
    return render_template("register_company.html")

# ---------------- ADMIN DASHBOARD ----------------
@app.route("/admin_dashboard")
@login_required
def admin_dashboard():
    if current_user.role != "admin":
        return "Unauthorized"

    return render_template("admin/dashboard.html",
        students=Student.query.count(),
        companies=Company.query.count(),
        drives=PlacementDrive.query.count(),
        applications=Application.query.count(),
        pending_companies=Company.query.filter_by(approval_status="Pending").all(),
        pending_drives=PlacementDrive.query.filter_by(status="Pending").all()
    )

@app.route("/approve_company/<int:id>")
@login_required
def approve_company(id):
    company = Company.query.get(id)
    company.approval_status = "Approved"
    db.session.commit()
    return redirect(url_for("admin_dashboard"))

@app.route("/approve_drive/<int:id>")
@login_required
def approve_drive(id):
    drive = PlacementDrive.query.get(id)
    drive.status = "Approved"
    db.session.commit()
    return redirect(url_for("admin_dashboard"))

# ---------------- COMPANY DASHBOARD ----------------
@app.route("/company_dashboard")
@login_required
def company_dashboard():
    if current_user.role != "company":
        return "Unauthorized"

    company = Company.query.filter_by(user_id=current_user.id).first()
    drives = PlacementDrive.query.filter_by(company_id=company.id).all()
    return render_template("company/dashboard.html", company=company, drives=drives)

@app.route("/create_drive", methods=["POST"])
@login_required
def create_drive():
    company = Company.query.filter_by(user_id=current_user.id).first()
    drive = PlacementDrive(
        company_id=company.id,
        job_title=request.form["title"],
        description=request.form["description"],
        eligibility=request.form["eligibility"],
        deadline=datetime.strptime(request.form["deadline"], "%Y-%m-%d")
    )
    db.session.add(drive)
    db.session.commit()
    return redirect(url_for("company_dashboard"))

# ---------------- STUDENT DASHBOARD ----------------
@app.route("/student_dashboard")
@login_required
def student_dashboard():
    if current_user.role != "student":
        return "Unauthorized"

    student = Student.query.filter_by(user_id=current_user.id).first()
    drives = PlacementDrive.query.filter_by(status="Approved").all()
    applications = Application.query.filter_by(student_id=student.id).all()
    return render_template("student/dashboard.html",
                           drives=drives,
                           applications=applications)

@app.route("/apply/<int:drive_id>")
@login_required
def apply(drive_id):
    student = Student.query.filter_by(user_id=current_user.id).first()
    existing = Application.query.filter_by(
        student_id=student.id,
        drive_id=drive_id
    ).first()

    if existing:
        flash("Already Applied")
        return redirect(url_for("student_dashboard"))

    app_entry = Application(student_id=student.id, drive_id=drive_id)
    db.session.add(app_entry)
    db.session.commit()
    flash("Application Submitted")
    return redirect(url_for("student_dashboard"))

if __name__ == "__main__":
    app.run(debug=True)
