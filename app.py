
import os
import json
from io import BytesIO
from datetime import datetime
from functools import wraps
from pypdf import PdfReader # type: ignore

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, make_response
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from werkzeug.utils import secure_filename

from reportlab.lib.pagesizes import A4 # pyright: ignore[reportMissingModuleSource]
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle # pyright: ignore[reportMissingModuleSource]
from reportlab.lib.units import inch # pyright: ignore[reportMissingModuleSource]
from reportlab.platypus import ( # pyright: ignore[reportMissingModuleSource]
    SimpleDocTemplate, Paragraph, Spacer,
    ListFlowable, ListItem
)
from xml.sax.saxutils import escape

from ai import analyze_resume
from db import engine, Base, SessionLocal
import models

import docx


# ==========================================
# FLASK CONFIGURATION
# ==========================================

app = Flask(__name__)

app.secret_key = os.getenv("FLASK_SECRET_KEY")

if not app.secret_key:
    raise RuntimeError(
        "FLASK_SECRET_KEY is missing from your .env file."
    )

Base.metadata.create_all(bind=engine)

ALLOWED_EXTENSIONS = {"pdf", "docx"}


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def login_required(route_function):
    @wraps(route_function)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return route_function(*args, **kwargs)

    return wrapper


def get_current_user(db):
    return db.query(models.User).filter_by(
        email=session.get("user")
    ).first()



def extract_resume_text(file):
    """Extract text from PDF or DOCX resumes."""

    filename = secure_filename(file.filename)
    extension = filename.rsplit(".", 1)[-1].lower()

    if extension not in {"pdf", "docx"}:
        raise ValueError("Only PDF and DOCX files are supported.")

    if extension == "pdf":
        try:
            file.seek(0)

            reader = PdfReader(
                file,
                strict=False
            )

            if reader.is_encrypted:
                raise ValueError(
                    "Password-protected PDFs are not supported."
                )

            text_parts = []

            for page in reader.pages:
                extracted = page.extract_text() or ""
                text_parts.append(extracted)

            text = "\n".join(text_parts)

        except Exception as e:
            raise ValueError(
                "Unable to read this PDF. "
                "Please open it and save it again as a new PDF, "
                "then upload it. Details: " + str(e)
            )

    else:
        try:
            file.seek(0)
            document = docx.Document(file)

            text = "\n".join(
                paragraph.text
                for paragraph in document.paragraphs
            )

        except Exception as e:
            raise ValueError(
                f"Unable to read DOCX file: {str(e)}"
            )

    if not text.strip():
        raise ValueError(
            "No readable text found. "
            "This may be a scanned PDF. Please use a text-based PDF."
        )

    return text



def parse_report_result(report):
    """Safely parse saved AI JSON."""

    try:
        result = json.loads(report.result)

        if not isinstance(result, dict):
            return {"error": "Invalid report format."}

        return result

    except (json.JSONDecodeError, TypeError):
        return {"error": "Invalid JSON in saved report."}


def create_report_pdf(report, result):
    """Generate a downloadable PDF using ReportLab."""

    buffer = BytesIO()

    pdf = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=45,
        leftMargin=45,
        topMargin=45,
        bottomMargin=45
    )

    styles = getSampleStyleSheet()

    title_style = styles["Title"]
    heading_style = styles["Heading2"]
    normal_style = styles["BodyText"]

    story = []

    story.append(
        Paragraph("AI Resume Analysis Report", title_style)
    )
    story.append(Spacer(1, 15))

    story.append(
        Paragraph(
            f"<b>Target Role:</b> "
            f"{escape(str(report.target_role or 'Not specified'))}",
            normal_style
        )
    )

    story.append(
        Paragraph(
            f"<b>ATS Score:</b> "
            f"{result.get('ats_score', 0)}/100",
            normal_style
        )
    )

    story.append(
        Paragraph(
            f"<b>Role Match:</b> "
            f"{result.get('match_percentage', 0)}%",
            normal_style
        )
    )

    story.append(Spacer(1, 15))

    def add_section(title, items):
        story.append(Paragraph(escape(title), heading_style))
        story.append(Spacer(1, 6))

        if not items:
            story.append(Paragraph("No information available.", normal_style))
        else:
            bullet_items = []

            for item in items:
                if isinstance(item, dict):
                    item_text = " | ".join(
                        f"{k}: {v}" for k, v in item.items()
                    )
                else:
                    item_text = str(item)

                bullet_items.append(
                    ListItem(
                        Paragraph(escape(item_text), normal_style)
                    )
                )

            story.append(
                ListFlowable(
                    bullet_items,
                    bulletType="bullet",
                    leftIndent=18
                )
            )

        story.append(Spacer(1, 12))

    add_section("Existing Skills", result.get("skills", []))
    add_section("Missing Skills", result.get("missing_skills", []))
    add_section("Learning Roadmap", result.get("roadmap", []))
    add_section("Recommended Projects", result.get("projects", []))
    add_section(
        "Interview Questions",
        result.get("interview_questions", [])
    )
    add_section(
        "Resume Improvements",
        result.get("resume_improvements", [])
    )
    add_section(
        "Suggested Job Roles",
        result.get("suggested_roles", [])
    )

    pdf.build(story)

    buffer.seek(0)
    return buffer


# ==========================================
# HOME
# ==========================================

@app.route("/")
def home():
    if "user" in session:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


# ==========================================
# SIGNUP
# ==========================================

@app.route("/signup", methods=["GET", "POST"])
def signup():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            return "Email and password are required."

        if len(password) < 8:
            return "Password must contain at least 8 characters."

        db = SessionLocal()

        try:
            existing_user = db.query(models.User).filter_by(
                email=email
            ).first()

            if existing_user:
                return "User already exists."

            user = models.User(
                email=email,
                password=generate_password_hash(password)
            )

            db.add(user)
            db.commit()

            return redirect(url_for("login"))

        except Exception as e:
            db.rollback()
            app.logger.exception("Signup error")
            return "Unable to create account. Please try again."

        finally:
            db.close()

    return render_template("signup.html")


# ==========================================
# LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = SessionLocal()

        try:
            user = db.query(models.User).filter_by(
                email=email
            ).first()

            if not user:
                return "Invalid email or password."

            stored_password = user.password

            # Support both existing plaintext passwords
            # and newly hashed passwords.
            try:
                password_valid = check_password_hash(
                    stored_password, password
                )
            except (ValueError, TypeError):
                password_valid = False

            if not password_valid and stored_password == password:
                password_valid = True

                # Upgrade legacy plaintext password.
                user.password = generate_password_hash(password)
                db.commit()

            if password_valid:
                session.clear()
                session["user"] = user.email

                return redirect(url_for("dashboard"))

            return "Invalid email or password."

        except Exception:
            db.rollback()
            app.logger.exception("Login error")
            return "Unable to login. Please try again."

        finally:
            db.close()

    return render_template("login.html")


# ==========================================
# DASHBOARD / RESUME ANALYSIS
# ==========================================


@app.route("/dashboard", methods=["GET", "POST"])
@login_required
def dashboard():

    result = None
    user_role = None

    if request.method == "POST":

        user_role = request.form.get("Role", "").strip()
        resume_text = request.form.get("resume", "").strip()

        uploaded_file = request.files.get("file")

        try:

            # Extract uploaded resume if provided.
            if uploaded_file and uploaded_file.filename:

                resume_text = extract_resume_text(uploaded_file)

            if not resume_text:
                raise ValueError(
                    "Please paste your resume or upload a PDF/DOCX file."
                )

            if not user_role:
                raise ValueError("Please enter your target job role.")

            # Run AI analysis.
            result = analyze_resume(resume_text, user_role)

            # Do not save failed analysis.
            if result.get("error"):
                raise RuntimeError(result["error"])

            db = SessionLocal()

            try:
                user = get_current_user(db)

                if not user:
                    raise RuntimeError("User account not found.")

                report = models.Reports(
                    user_id=user.id,
                    resume_text=resume_text,
                    target_role=user_role,
                    result=json.dumps(result)
                )

                db.add(report)
                db.commit()

                result["report_id"] = report.id

            except Exception:
                db.rollback()
                raise

            finally:
                db.close()

        except Exception as e:
            app.logger.exception("Dashboard analysis error")
            result = {"error": str(e)}

    return render_template(
        "dashboard.html",
        user=session["user"],
        result=result,
        target_role=user_role
    )


# ==========================================
# HISTORY
# ==========================================

@app.route("/history")
@login_required
def history():

    db = SessionLocal()

    try:
        user = get_current_user(db)

        if not user:
            return redirect(url_for("logout"))

        reports = (
            db.query(models.Reports)
            .filter_by(user_id=user.id)
            .order_by(models.Reports.created_at.desc())
            .all()
        )

        parsed_reports = []

        for report in reports:

            parsed_reports.append({
                "id": report.id,
                "resume_text": report.resume_text,
                "target_role": report.target_role,
                "created_at": report.created_at,
                "result": parse_report_result(report)
            })

        return render_template(
            "history.html",
            reports=parsed_reports,
            user=session["user"]
        )

    except Exception:
        app.logger.exception("History error")
        return "Unable to load report history."

    finally:
        db.close()


# ==========================================
# VIEW PREVIOUS REPORT
# ==========================================

@app.route("/history/view/<int:report_id>")
@login_required
def view_report(report_id):

    db = SessionLocal()

    try:
        user = get_current_user(db)

        report = db.query(models.Reports).filter_by(
            id=report_id,
            user_id=user.id
        ).first()

        if not report:
            return "Report not found.", 404

        result = parse_report_result(report)

        return render_template(
            "dashboard.html",
            user=session["user"],
            result=result,
            previous_report=True,
            target_role=report.target_role,
            report_id=report.id
        )

    finally:
        db.close()


# ==========================================
# DELETE REPORT
# ==========================================

@app.route("/history/delete/<int:report_id>", methods=["POST"])
@login_required
def delete_report(report_id):

    db = SessionLocal()

    try:
        user = get_current_user(db)

        report = db.query(models.Reports).filter_by(
            id=report_id,
            user_id=user.id
        ).first()

        if not report:
            return "Report not found.", 404

        db.delete(report)
        db.commit()

        return redirect(url_for("history"))

    except Exception:
        db.rollback()
        app.logger.exception("Delete report error")
        return "Unable to delete report."

    finally:
        db.close()


# ==========================================
# DOWNLOAD PDF REPORT
# ==========================================

@app.route("/history/download/<int:report_id>")
@login_required
def download_report(report_id):

    db = SessionLocal()

    try:
        user = get_current_user(db)

        report = db.query(models.Reports).filter_by(
            id=report_id,
            user_id=user.id
        ).first()

        if not report:
            return "Report not found.", 404

        result = parse_report_result(report)

        if result.get("error"):
            return "This report cannot be downloaded.", 400

        pdf_buffer = create_report_pdf(report, result)

        response = make_response(pdf_buffer.getvalue())

        response.headers["Content-Type"] = "application/pdf"
        response.headers["Content-Disposition"] = (
            f"attachment; filename=resume_report_{report.id}.pdf"
        )

        return response

    except Exception:
        app.logger.exception("PDF generation error")
        return "Unable to generate PDF report."

    finally:
        db.close()


# ==========================================
# LOGOUT
# ==========================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":
    app.run(debug=True)
