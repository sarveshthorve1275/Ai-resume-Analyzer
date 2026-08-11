from flask import Flask, render_template, request, redirect, url_for, session
from ai import analyze_resume
from db import engine, Base, SessionLocal
import models
import PyPDF2
import docx
import json
app = Flask(__name__)
app.secret_key = 'secret_key123'  # Replacce with a strong secret key in production
Base.metadata.create_all(bind=engine)  # Create tables if they don't exist

#Home
@app.route('/')
def home():
    if "user" in session:
        return redirect('/dashboard')
    return redirect('/login')

#signup
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        print("Email:", email)
        print("Password:", password)

        db = SessionLocal()

        try:
            existing_user = db.query(models.User).filter_by(email=email).first()

            if existing_user:
                db.close()
                return "User already exists."

            user = models.User(
                email=email,
                password=password
            )

            db.add(user)
            db.commit()

            print("✅ User inserted successfully!")

        except Exception as e:
            db.rollback()
            print("❌ Database Error:", e)
            return str(e)

        finally:
            db.close()

        return redirect('/login')

    return render_template("signup.html")

# login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        print("Entered Email:", email)
        print("Entered Password:", password)

        db = SessionLocal()

        user = db.query(models.User).filter_by(email=email).first()

        print("User from DB:", user)

        if user:
            print("DB Password:", user.password)

        if user and user.password == password:
            session['user'] = user.email
            db.close()
            return redirect('/dashboard')

        db.close()
        return "Invalid credentials. Please try again."

    return render_template('login.html')

# Dashboard
@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    if "user" not in session:
        return redirect('/login')

    result = None

    if request.method == 'POST':
        user_role = request.form.get('Role')
        resume_text = request.form.get('resume')

        # File handling
        file = request.files.get('file')

        if file and file.filename != "":
            if file.filename.endswith('.pdf'):
                try:
                    pdf_reader = PyPDF2.PdfReader(file)
                    text = ""
                    for page in pdf_reader.pages:
                        text += page.extract_text() or ""
                    resume_text = text
                except Exception as e:
                    result = {"error": f"PDF error: {str(e)}"}

            elif file.filename.endswith('.docx'):
                try:
                    doc = docx.Document(file)
                    text = ""
                    for para in doc.paragraphs:
                        text += para.text + "\n"
                    resume_text = text
                except Exception as e:
                    result = {"error": f"DOCX error: {str(e)}"}

        if resume_text and user_role:
            try:
                result = analyze_resume(resume_text, user_role)

                db = SessionLocal()
                user = db.query(models.User).filter_by(email=session['user']).first()

                report = models.Reports(
                    user_id=user.id,
                    resume_text=resume_text,
                    result=json.dumps(result)
                )

                db.add(report)
                db.commit()
                db.close()

            except Exception as e:
                result = {"error": f"AI error: {str(e)}"}

    return render_template(
        "dashboard.html",
        user=session["user"],
        result=result
    )
#history
@app.route('/history')
def history():
    if "user" not in session:
        return redirect('/login')

    db = SessionLocal()
    user = db.query(models.User).filter_by(email=session['user']).first()
    reports = db.query(models.Reports).filter_by(user_id=user.id).all()

    parsed_reports = []
    for report in reports:  
        try:
            parsed_result = json.loads(report.result)
        except json.JSONDecodeError:
            parsed_result = {"error": "Invalid JSON in report result"}
        parsed_reports.append({
            "resume_text": report.resume_text,
            "result": parsed_result
        })
    db.close()
    return render_template("history.html", reports=parsed_reports,user=session["user"])

#logout route
@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect('/login')

# ---------------------------------------

if __name__ == '__main__':
    app.run(debug=True)