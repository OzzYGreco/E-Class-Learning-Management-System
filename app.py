import os
import uuid
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
import sqlite3
import datetime

app = Flask(__name__)
app.secret_key = 'super_secret_key_ergasia'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024 

DB_NAME = "lms.db"

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT, role TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS announcements (id INTEGER PRIMARY KEY, title TEXT, content TEXT, date TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS forum (id INTEGER PRIMARY KEY, username TEXT, message TEXT, date TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS materials 
                 (id INTEGER PRIMARY KEY, title TEXT, description TEXT, filename TEXT, original_name TEXT, date TEXT)''')
    
    # ΠΡΟΣΘΗΚΗ: deadline TEXT
    c.execute('''CREATE TABLE IF NOT EXISTS assignments 
                 (id INTEGER PRIMARY KEY, title TEXT, description TEXT, filename TEXT, original_name TEXT, date TEXT, deadline TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS submissions 
                 (id INTEGER PRIMARY KEY, assign_id INTEGER, student_user TEXT, filename TEXT, original_name TEXT, date TEXT)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS quizzes (id INTEGER PRIMARY KEY, title TEXT, date TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS quiz_questions 
                 (id INTEGER PRIMARY KEY, quiz_id INTEGER, question TEXT, op_a TEXT, op_b TEXT, op_c TEXT, correct_op TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS grades (id INTEGER PRIMARY KEY, student_username TEXT, quiz_title TEXT, score INTEGER, total INTEGER)''')

    try:
        c.execute("INSERT INTO users (username, password, role) VALUES ('pantelis', '1234', 'instructor')")
        c.execute("INSERT INTO users (username, password, role) VALUES ('kwstas', '1234', 'student')")
        c.execute("INSERT INTO users (username, password, role) VALUES ('vasilis', '1234', 'student')")
        c.execute("INSERT INTO users (username, password, role) VALUES ('aristos', '1234', 'student')")
    except sqlite3.IntegrityError:
        pass

    conn.commit()
    conn.close()

def save_file(file):
    if file and file.filename != '':
        ext = os.path.splitext(file.filename)[1]
        if not ext: ext = ""
        safe_name = str(uuid.uuid4()) + ext
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], safe_name))
        return safe_name, file.filename
    return None, None

# --- Routes ---

@app.route('/')
def index():
    if 'username' in session:
        if session['role'] == 'instructor': return redirect(url_for('instructor_dashboard'))
        else: return redirect(url_for('student_dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
        user = c.fetchone()
        conn.close()
        if user:
            session['username'] = user[1]
            session['role'] = user[3]
            return redirect(url_for('index'))
        else:
            flash("Λάθος στοιχεία!")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/uploads/<filename>')
def download_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# --- INSTRUCTOR ---
@app.route('/instructor', methods=['GET', 'POST'])
def instructor_dashboard():
    if session.get('role') != 'instructor': return redirect(url_for('index'))
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    today = str(datetime.date.today())

    if request.method == 'POST':
        if 'ann_title' in request.form:
            c.execute("INSERT INTO announcements (title, content, date) VALUES (?, ?, ?)", 
                      (request.form['ann_title'], request.form['ann_content'], today))
        
        elif 'mat_title' in request.form:
            safe_name, original_name = save_file(request.files['mat_file'])
            c.execute("INSERT INTO materials (title, description, filename, original_name, date) VALUES (?, ?, ?, ?, ?)", 
                      (request.form['mat_title'], request.form['mat_desc'], safe_name, original_name, today))
        
        elif 'assign_title' in request.form:
            safe_name, original_name = save_file(request.files['assign_file'])
            # Λήψη Deadline από τη φόρμα
            deadline = request.form['assign_deadline']
            c.execute("INSERT INTO assignments (title, description, filename, original_name, date, deadline) VALUES (?, ?, ?, ?, ?, ?)", 
                      (request.form['assign_title'], request.form['assign_desc'], safe_name, original_name, today, deadline))
        
        elif 'quiz_title' in request.form:
            c.execute("INSERT INTO quizzes (title, date) VALUES (?, ?)", (request.form['quiz_title'], today))
            quiz_id = c.lastrowid
            
            # Εισαγωγή 1ης ερώτησης
            c.execute(
                "INSERT INTO quiz_questions (quiz_id, question, op_a, op_b, op_c, correct_op) VALUES (?, ?, ?, ?, ?, ?)",
                (quiz_id, request.form['q1_text'], request.form['q1_a'], request.form['q1_b'], request.form['q1_c'], request.form['q1_correct'])
            )
            # Εισαγωγή 2ης ερώτησης
            if request.form.get('q2_text'):
                 c.execute(
                    "INSERT INTO quiz_questions (quiz_id, question, op_a, op_b, op_c, correct_op) VALUES (?, ?, ?, ?, ?, ?)",
                    (quiz_id, request.form['q2_text'], request.form['q2_a'], request.form['q2_b'], request.form['q2_c'], request.form['q2_correct'])
                )

        conn.commit()
        return redirect(url_for('instructor_dashboard'))

    anns = c.execute("SELECT * FROM announcements ORDER BY id DESC").fetchall()
    mats = c.execute("SELECT * FROM materials ORDER BY id DESC").fetchall()
    assigns = c.execute("SELECT * FROM assignments ORDER BY id DESC").fetchall()
    quizzes = c.execute("SELECT * FROM quizzes ORDER BY id DESC").fetchall()
    submissions = c.execute("SELECT * FROM submissions ORDER BY id DESC").fetchall()
    
    # ΝΕΟ: Φέρνουμε όλους τους βαθμούς για να τους βλέπει ο καθηγητής
    all_grades = c.execute("SELECT * FROM grades ORDER BY id DESC").fetchall()
    
    conn.close()
    return render_template('dashboard_admin.html', anns=anns, mats=mats, assigns=assigns, quizzes=quizzes, submissions=submissions, all_grades=all_grades)

# --- STUDENT ---
@app.route('/student')
def student_dashboard():
    if session.get('role') != 'student': return redirect(url_for('index'))
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    anns = c.execute("SELECT * FROM announcements ORDER BY id DESC").fetchall()
    mats = c.execute("SELECT * FROM materials ORDER BY id DESC").fetchall()
    assigns = c.execute("SELECT * FROM assignments ORDER BY id DESC").fetchall()
    quizzes = c.execute("SELECT * FROM quizzes ORDER BY id DESC").fetchall()
    my_grades = c.execute("SELECT * FROM grades WHERE student_username=?", (session['username'],)).fetchall()
    
    my_subs_query = c.execute("SELECT assign_id FROM submissions WHERE student_user=?", (session['username'],)).fetchall()
    submitted_ids = [row['assign_id'] for row in my_subs_query]
    
    conn.close()
    
    # Περνάμε και το 'today' για να ελέγξουμε τα deadline στο HTML
    return render_template('dashboard_student.html', 
                           anns=anns, mats=mats, assigns=assigns, quizzes=quizzes, 
                           grades=my_grades, submitted_ids=submitted_ids, 
                           today=str(datetime.date.today()))

# --- STUDENT ACTIONS ---
@app.route('/quiz/<int:quiz_id>', methods=['GET', 'POST'])
def take_quiz(quiz_id):
    if session.get('role') != 'student': return redirect(url_for('index'))
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    quiz = c.execute("SELECT * FROM quizzes WHERE id=?", (quiz_id,)).fetchone()
    questions = c.execute("SELECT * FROM quiz_questions WHERE quiz_id=?", (quiz_id,)).fetchall()
    
    if request.method == 'POST':
        score = 0
        total = len(questions)
        for q in questions:
            user_answer = request.form.get(f"q_{q['id']}")
            if user_answer == q['correct_op']:
                score += 1
        
        c.execute("DELETE FROM grades WHERE student_username=? AND quiz_title=?", (session['username'], quiz['title']))
        c.execute("INSERT INTO grades (student_username, quiz_title, score, total) VALUES (?, ?, ?, ?)",
                  (session['username'], quiz['title'], score, total))
        conn.commit()
        conn.close()
        flash(f"Το Quiz ολοκληρώθηκε! Πήρες {score} στα {total}.")
        return redirect(url_for('student_dashboard'))
    
    conn.close()
    return render_template('take_quiz.html', quiz=quiz, questions=questions)

@app.route('/assignment/<int:assign_id>', methods=['GET', 'POST'])
def submit_assignment(assign_id):
    if session.get('role') != 'student': return redirect(url_for('index'))
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    assign = c.execute("SELECT * FROM assignments WHERE id=?", (assign_id,)).fetchone()
    
    # ΕΛΕΓΧΟΣ deadline και στο Backend (για ασφάλεια)
    today = str(datetime.date.today())
    if assign['deadline'] and today > assign['deadline']:
        flash("Η προθεσμία έχει λήξει!")
        return redirect(url_for('student_dashboard'))
    
    if request.method == 'POST':
        safe_name, original_name = save_file(request.files['submission_file'])
        if safe_name:
            c.execute("INSERT INTO submissions (assign_id, student_user, filename, original_name, date) VALUES (?, ?, ?, ?, ?)",
                      (assign_id, session['username'], safe_name, original_name, str(datetime.date.today())))
            conn.commit()
            flash("Η εργασία υποβλήθηκε επιτυχώς!")
            conn.close()
            return redirect(url_for('student_dashboard'))
            
    conn.close()
    return render_template('submit_assign.html', assign=assign)

@app.route('/forum', methods=['GET', 'POST'])
def forum():
    if 'username' not in session: return redirect(url_for('login'))
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    if request.method == 'POST':
        c.execute("INSERT INTO forum (username, message, date) VALUES (?, ?, ?)", 
                  (session['username'], request.form['message'], str(datetime.date.today())))
        conn.commit()
    posts = c.execute("SELECT * FROM forum ORDER BY id DESC").fetchall()
    conn.close()
    return render_template('forum.html', posts=posts)

if __name__ == '__main__':
    init_db()
    app.run(debug=True)