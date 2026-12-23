import os, re, sqlite3
import json
import random
import uuid
from functools import wraps
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

# Load environment variables from .env file (if python-dotenv is installed)
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from sklearn.metrics.pairwise import cosine_similarity

try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
except ImportError:
    SentimentIntensityAnalyzer = None

# Security extensions
try:
    from flask_wtf.csrf import CSRFProtect
except ImportError:
    CSRFProtect = None

try:
    from flask_limiter import Limiter
    from flask_limiter.util import get_remote_address
except ImportError:
    Limiter = None
    get_remote_address = None

app = Flask(__name__)
# Private uploads folders (outside static/)
UPLOAD_BASE = Path(app.root_path).parent / "uploads"
RESUME_DIR = UPLOAD_BASE / "resumes"
INTERVIEW_AUDIO_DIR = UPLOAD_BASE / "interviews"
RESUME_DIR.mkdir(parents=True, exist_ok=True)
INTERVIEW_AUDIO_DIR.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------------------------------
# Security configuration
# --------------------------------------------------------------------------
# Secret key from environment variable (required for production)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")

# Session cookie security
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=os.environ.get("FLASK_ENV") == "production",  # Secure cookies in production
    SESSION_COOKIE_SAMESITE='Lax',
    PERMANENT_SESSION_LIFETIME=3600,  # 1 hour
)

# CSRF protection
if CSRFProtect:
    csrf = CSRFProtect(app)
else:
    csrf = None

# Rate limiting
if Limiter and get_remote_address:
    limiter = Limiter(
        app=app,
        key_func=get_remote_address,
        default_limits=["1000000 per minute", "10000000 per hour"],
        storage_uri="memory://",
    )
else:
    limiter = None

# --------------------------------------------------------------------------
# Interview configuration (job-ready knobs)
# --------------------------------------------------------------------------
MCQ_PER_INTERVIEW = 5   # aptitude MCQ questions drawn per round-1 attempt
APTITUDE_PER_ROUND = MCQ_PER_INTERVIEW
ROUND_PASS_MARK = 60.0  # a round must score >= this mark to advance to the next
# Hard timeout for every LLM HTTP call so a slow provider can never stall the
# free-tier worker (Render kills workers that exceed request timeouts).
LLM_REQUEST_TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "20"))

app.config['MAX_CONTENT_LENGTH'] = 12 * 1024 * 1024
# Private uploads folder (outside static/); override with UPLOAD_DIR on hosted deploys
UPLOAD_BASE = Path(os.environ.get("UPLOAD_DIR") or (Path(app.root_path).parent / "uploads"))
app.config["UPLOAD_FOLDER"] = str(UPLOAD_BASE)
app.config["RESUME_FOLDER"] = str(UPLOAD_BASE / "resumes")
app.config["INTERVIEW_AUDIO_FOLDER"] = str(UPLOAD_BASE / "interviews")
os.makedirs(app.config["RESUME_FOLDER"], exist_ok=True)
os.makedirs(app.config["INTERVIEW_AUDIO_FOLDER"], exist_ok=True)

DB = os.environ.get("DATABASE_URL") or os.environ.get("DB_PATH") or os.path.join(app.root_path, "airecruit.db")
ALLOWED_EXTENSIONS = {"pdf", "txt"}
ALLOWED_AUDIO_EXTENSIONS = {"webm", "wav", "mp3", "ogg", "m4a"}
MAX_RESUME_SIZE = 5 * 1024 * 1024  # 5 MB
MAX_AUDIO_SIZE = 10 * 1024 * 1024  # 10 MB

# --------------------------------------------------------------------------
# Question banks — seeded once, drawn at random per interview attempt.
# --------------------------------------------------------------------------
MCQ_BANK = [
    ("Which data structure follows LIFO?", "Queue", "Stack", "Array", "Linked List", "B"),
    ("Which language is commonly used for machine learning?", "Python", "HTML", "CSS", "SQL only", "A"),
    ("Which metric measures similarity between two vectors by their angle?", "Accuracy", "Cosine similarity", "Recall", "RMSE", "B"),
    ("Which SQL command retrieves records?", "INSERT", "UPDATE", "SELECT", "DELETE", "C"),
    ("What does NLP stand for?", "Neural Logic Program", "Natural Language Processing", "Network Learning Protocol", "New Language Parser", "B"),
    ("What is the time complexity of binary search on a sorted array?", "O(n)", "O(log n)", "O(n log n)", "O(n^2)", "B"),
    ("Which HTTP status code means 'Not Found'?", "200", "301", "404", "500", "C"),
    ("Which of the following is NOT an object-oriented programming principle?", "Encapsulation", "Inheritance", "Compilation", "Polymorphism", "C"),
    ("Which property must a primary key always have?", "Can be NULL", "Unique and non-null", "Can change freely", "Optional", "B"),
    ("Which Git command saves changes with a commit message?", "git add", "git push", "git commit", "git merge", "C"),
    ("Which data structure operates in FIFO order?", "Stack", "Queue", "Tree", "Graph", "B"),
    ("What does HTML stand for?", "HyperText Markup Language", "HighText Machine Language", "Hyperlink Markup Language", "Home Tool Markup Language", "A"),
    ("Which data format is most commonly used in REST APIs?", "XML only", "JSON", "CSV", "YAML only", "B"),
    ("Which SQL clause filters groups created by GROUP BY?", "WHERE", "HAVING", "ORDER BY", "LIMIT", "B"),
    ("In machine learning, overfitting means the model:", "Performs well on training data but poorly on new data", "Performs poorly on training data",     "Cannot be trained at all", "Always generalizes perfectly", "A"),
]

# Generic aptitude items used for every role (plus the IT-fundamentals items
# above for IT roles). These power Round 1 of the gated interview.
APTITUDE_BANK = [
    ("A train travels 60 km in 45 minutes. What is its average speed in km/h?", "70", "75", "80", "90", "C"),
    ("If 5 machines produce 300 units in 8 hours, how many units can 4 machines produce in the same time?", "240", "250", "260", "300", "A"),
    ("Complete the series: 2, 6, 12, 20, 30, ?", "36", "40", "42", "44", "C"),
    ("A jacket is sold at a 25% profit. If the cost price is $80, what is the selling price?", "95", "100", "105", "110", "B"),
    ("Doctor is to Hospital as Teacher is to ___?", "Library", "School", "Student", "Exam", "B"),
    ("In a certain code, 'CAT' is written as 'DBU'. How is 'DOG' written?", "EPG", "EPH", "EQI", "FPH", "B"),
    ("All roses are flowers. Some flowers fade quickly. Which statement must be true?", "All roses fade quickly", "Some flowers are roses", "Some roses fade quickly", "No conclusion follows", "B"),
    ("Which of these numbers is NOT a prime number?", "13", "17", "21", "23", "C"),
    ("A number is increased by 20% and becomes 120. What was the original number?", "96", "100", "104", "108", "B"),
    ("A and B together finish a task in 6 days; A alone takes 10 days. How long would B alone take?", "12 days", "13 days", "14 days", "15 days", "D"),
    ("The average of five numbers is 24. If one number is removed, the average becomes 20. What was the removed number?", "40", "36", "34", "30", "A"),
    ("Pointing to a photo, Riya says: 'She is the daughter of my grandfather's only son.' How is the girl related to Riya?", "Niece", "Sister", "Cousin", "Aunt", "B"),
]

TECHNICAL_BANK = [
    ("Explain the difference between a process and a thread.",
     "A process is an independent program in execution with its own memory space, while a thread is a smaller execution unit within a process and shares memory with other threads of the same process."),
    ("Explain the difference between SQL and NoSQL databases.",
     "SQL databases are relational and store data in structured tables with fixed schemas, enforcing strong consistency and ACID transactions. NoSQL databases are non-relational, offer flexible schemas and scale horizontally, which suits unstructured or rapidly changing data at the cost of some consistency."),
    ("Explain how the HTTP request/response cycle works with REST APIs.",
     "A client sends an HTTP request with a method such as GET, POST, PUT or DELETE to a REST API endpoint. The server processes the request, performs the operation and returns an HTTP response with a status code, headers and usually a JSON body. REST maps these methods to CRUD operations and keeps the interaction stateless."),
    ("Explain the difference between an array and a linked list.",
     "An array stores elements in contiguous memory, giving constant-time random access by index but expensive insertions and deletions. A linked list stores nodes with pointers, enabling efficient insertion and deletion at any position but requiring traversal for access. Arrays can be fixed-size or dynamic, while linked lists grow naturally."),
    ("Explain what a database index is and why it matters.",
     "A database index is a data structure, usually a B-tree, that speeds up search and filter queries by letting the database find rows without scanning the entire table. Indexes dramatically improve read performance on large tables, but they consume storage and slow down inserts and updates, so they must be chosen carefully."),
    ("Explain the difference between synchronous and asynchronous programming.",
     "Synchronous programming executes tasks one after another and blocks until each finishes, which is simple but can waste time waiting. Asynchronous programming starts a task, continues with other work and handles the result later via callbacks, promises or async/await, improving responsiveness and concurrency for I/O-heavy workloads."),
    ("Explain how Git branching and merging work.",
     "A branch is a movable pointer to a commit that lets developers work on features or fixes in isolation. Merging combines changes from one branch into another, and Git flags conflicts when the same lines changed. Branching enables parallel development, and reviewed pull requests merge feature branches into the main branch."),
    ("Explain the difference between a list and a tuple in Python.",
     "A list is a mutable sequence defined with square brackets, so elements can be added, removed or changed after creation. A tuple is an immutable sequence defined with parentheses, so its contents cannot change once created. Tuples are lighter and can be dictionary keys, while lists are used when data needs to change."),
    ("Explain what an API endpoint is and the role of HTTP methods.",
     "An API endpoint is a specific URL where a client accesses a resource or triggers an operation on a server. HTTP methods define the action: GET retrieves data, POST creates a resource, PUT or PATCH updates it, and DELETE removes it. The endpoint URL plus the method identifies both the resource and the intended operation."),
    ("Explain the difference between supervised and unsupervised machine learning.",
     "Supervised learning trains a model on labeled data, where each example has an input and a known output, to predict results on new data for tasks like classification and regression. Unsupervised learning finds patterns in unlabeled data without predefined outputs, for tasks like clustering and dimensionality reduction."),
]

HR_BANK = [
    ("Tell me about a difficult problem you faced during a project and how you solved it.",
     "problem,challenge,issue,situation,task,approach,solution,solved,result,outcome,learned,improved"),
    ("Describe a time you worked effectively within a team.",
     "team,group,collaboration,collaborated,helped,communicated,member,goal,together,contributed,shared"),
    ("Where do you see yourself in the next five years, and how does this role fit in?",
     "goal,plan,career,grow,growth,learn,future,skills,develop,role,position,contribute"),
    ("Tell me about a time you received constructive criticism and how you responded.",
     "feedback,criticism,improve,improved,accepted,listened,changed,learned,applied,response"),
    ("Describe a situation where you took a leadership role.",
     "led,lead,leadership,team,guided,motivated,organized,responsible,initiative,direction,result"),
    ("Why should we hire you for this role?",
     "skills,experience,value,contribute,company,role,passion,fit,strengths,achievements,enthusiasm"),
    ("Tell me about a time you failed at something and what you learned from it.",
     "failed,failure,mistake,learned,lesson,improved,tried,attempt,reflected,changed,outcome"),
    ("How do you handle pressure or tight deadlines?",
     "pressure,deadline,stress,managed,prioritized,organized,calm,focused,planned,tasks,delivered"),
    ("Describe a time you had a disagreement with a colleague and how you resolved it.",
     "disagreement,conflict,colleague,resolved,listened,compromise,discussion,understood,agreement,worked"),
    ("What are your greatest strengths and one area you are working to improve?",
     "strengths,weaknesses,improve,improving,working,learn,skills,honest,development,growth,effort"),
]

# Role-aware technical pools for Round 2. `it-software` holds the classic
# engineering/CS bank; extra pools make questions match the detected role.
TECHNICAL_ROLE_BANKS = {
    "it-data": [
        ("Explain the difference between classification and regression in machine learning.",
         "Classification predicts discrete categories or labels, such as spam or not-spam, while regression predicts continuous values such as price or temperature. Both are supervised learning tasks, but they use different evaluation metrics: accuracy, precision and recall for classification versus MAE or RMSE for regression."),
        ("What is overfitting in machine learning, and how can you prevent it?",
         "Overfitting happens when a model learns noise from the training data and performs well there but poorly on new data. It is prevented with more training data, simpler models, regularization, cross-validation, early stopping, feature selection and sometimes data augmentation."),
        ("Explain the difference between an INNER JOIN and a LEFT JOIN in SQL.",
         "An INNER JOIN returns only rows that have matching values in both tables, while a LEFT JOIN returns every row from the left table with matching rows from the right, filling unmatched right-side columns with NULL."),
        ("What is the difference between precision and recall, and when is each more important?",
         "Precision is the share of predicted positives that are actually correct, while recall is the share of actual positives that the model finds. Recall matters more when missing positives is costly, such as in fraud or disease detection; precision matters more when false positives are costly, such as in search results or spam filtering."),
    ],
    "non-sales": [
        ("Explain the difference between consultative selling and pitching a product.",
         "Consultative selling starts by asking questions to discover the prospect's needs, pains and goals, then builds a tailored solution around them. Pitching leads with the product's features. Strong salespeople combine both: consult to diagnose, position the solution against the customer's objectives, quantify the value and then close."),
        ("A prospect says 'your price is too high'. How do you respond?",
         "You should not discount immediately. Acknowledge the concern, then explore what the prospect compares against and which features matter most. Reframe the price around return on investment, total cost of ownership and the cost of inaction, offer package options, and only consider a strategic discount once value is agreed."),
        ("What is the difference between a lead, a prospect and an opportunity?",
         "A lead is an unqualified contact. A prospect has been qualified as a fit — they have a need, budget and decision authority. An opportunity is an actively engaged deal that is progressing through the pipeline with a defined next step and expected close date."),
        ("Explain how you would forecast a sales pipeline for next quarter.",
         "I would export the CRM pipeline, weight each deal by its stage probability, and sum the expected revenue. I would also review deal velocity and aging, compare pipeline coverage against the quota target, update it weekly with the manager, and adjust for seasonality and expected churn."),
        ("Why do CAC and LTV matter, and what is a healthy relationship between them?",
         "CAC is the cost of acquiring a customer and LTV is the value a customer generates over the relationship. A healthy business keeps an LTV to CAC ratio of roughly 3 to 1 or higher. The metrics guide how much to spend per channel and where retention and upsell programs pay off."),
        ("Walk me through a marketing funnel and the metrics you track at each stage.",
         "The funnel moves from awareness to consideration to conversion to retention. I track reach, impressions and CTR at the top; engagement and lead volume in the middle; conversion rate, cost per acquisition and revenue at the bottom; then churn, repeat rate and LTV for retention. Every change is A/B tested and attributed."),
    ],
    "non-it-general": [
        ("Describe how you would prioritise competing tasks when several deadlines arrive at once.",
         "I would list every task with its deadline and impact, then rank them using an urgency and importance matrix. I would communicate early about any risk, break large work into smaller steps, delegate where possible, and re-check priorities with stakeholders before dropping anything."),
        ("Explain how you would communicate a complex topic to a non-expert colleague.",
         "I would start from what the colleague already knows, use plain language and a simple analogy, keep the explanation structured around one main idea, and check understanding with questions before adding detail. Visuals and short examples help more than jargon."),
        ("Describe a situation where attention to detail prevented a costly mistake.",
         "An example is double-checking invoices, contracts or data entries before they are submitted. Reviewing figures line by line, verifying against source documents and using a second pass or checklist catches errors early, which protects revenue, compliance and trust."),
    ],
}

# Every technical pool by category slug, seeded idempotently in init_db().
TECHNICAL_BANKS = {"it-software": TECHNICAL_BANK, **TECHNICAL_ROLE_BANKS}

DEMO_JOBS = [
    ("Python Developer", "AIRecruit Demo",
     "Develop Python Flask applications and APIs. Work with SQL databases, REST APIs and Git in a small, fast-moving team.",
     "Python, Flask, SQL, REST API, Git"),
    ("Frontend Developer", "TechNova Solutions",
     "Build responsive, accessible interfaces with React — component design, API integration and performance included.",
     "JavaScript, React, HTML, CSS, REST API, Git"),
    ("Data Analyst", "InsightWorks",
     "Turn raw data into decisions: clean datasets, build dashboards and present findings to stakeholders.",
     "SQL, Python, Pandas, NumPy, Excel, Statistics"),
    ("Machine Learning Engineer", "NeuroForge AI",
     "Design and ship machine-learning models into production — NLP, model evaluation and deployment pipelines.",
     "Python, Machine Learning, Deep Learning, NLP, Scikit-learn, TensorFlow"),
    ("Full Stack Developer", "CloudNest",
     "Ship features end to end across a Flask API, a React front end and a SQL data layer.",
     "Python, Flask, JavaScript, React, SQL, REST API, Git"),
]

# Offline course library powering growth-plan recommendations after a failed
# interview round. Focus maps to the round the course targets: mcq | technical | hr.
COURSE_BANK = [
    ("CS50x — Introduction to Computer Science", "Harvard University · edX",
     "https://cs50.harvard.edu/x/", "mcq",
     "computer science programming algorithms c python"),
    ("Data Structures & Algorithms", "LeetCode Explore",
     "https://leetcode.com/explore/", "mcq",
     "data structures algorithms arrays linked lists stacks queues trees"),
    ("SQLBolt — Learn SQL", "SQLBolt",
     "https://sqlbolt.com/", "mcq",
     "sql databases queries select join"),
    ("Git & GitHub Fundamentals", "GitHub Skills",
     "https://skills.github.com/", "mcq",
     "git github version control branching merging"),
    ("Responsive Web Design & JavaScript", "freeCodeCamp",
     "https://www.freecodecamp.org/learn/", "mcq",
     "html css javascript web"),
    ("Python for Everybody", "University of Michigan · Coursera",
     "https://www.coursera.org/specializations/python", "technical",
     "python programming fundamentals"),
    ("Pandas, NumPy & Data Science with Python", "Kaggle Learn",
     "https://www.kaggle.com/learn", "technical",
     "python pandas numpy data science machine learning"),
    ("The Flask Mega-Tutorial", "Miguel Grinberg",
     "https://blog.miguelgrinberg.com/post/the-flask-mega-tutorial-part-i-hello-world", "technical",
     "flask python web rest api"),
    ("Machine Learning Crash Course", "Google",
     "https://developers.google.com/machine-learning/crash-course", "technical",
     "machine learning tensorflow models"),
    ("React & Modern JavaScript", "freeCodeCamp",
     "https://www.freecodecamp.org/learn/", "technical",
     "javascript react frontend components"),
    ("Improving Communication Skills", "University of Pennsylvania · Coursera",
     "https://www.coursera.org/search?query=communication", "hr",
     "communication speaking clarity listening"),
    ("STAR Method & Behavioral Interview Prep", "Big Interview",
     "https://biginterview.com/blog/star-interview-method", "hr",
     "interview star method behavioral answers storytelling"),
    ("Leadership & Teamwork Essentials", "Coursera",
     "https://www.coursera.org/search?query=leadership%20teamwork", "hr",
     "leadership teamwork collaboration feedback"),
]

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('candidate','recruiter'))
    );
    CREATE TABLE IF NOT EXISTS candidates(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE NOT NULL,
        skills TEXT DEFAULT '',
        education TEXT DEFAULT '',
        experience TEXT DEFAULT '',
        resume TEXT DEFAULT '',
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS jobs(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        recruiter_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        company TEXT NOT NULL,
        description TEXT NOT NULL,
        skills TEXT NOT NULL,
        FOREIGN KEY(recruiter_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS applications(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER NOT NULL,
        job_id INTEGER NOT NULL,
        status TEXT DEFAULT 'Applied',
        match_score REAL DEFAULT 0,
        FOREIGN KEY(candidate_id) REFERENCES candidates(id),
        FOREIGN KEY(job_id) REFERENCES jobs(id),
        UNIQUE(candidate_id, job_id)
    );
    CREATE TABLE IF NOT EXISTS questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question TEXT NOT NULL,
        option_a TEXT NOT NULL,
        option_b TEXT NOT NULL,
        option_c TEXT NOT NULL,
        option_d TEXT NOT NULL,
        answer TEXT NOT NULL,
        category TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS interviews(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        candidate_id INTEGER NOT NULL,
        job_id INTEGER NOT NULL,
        mcq_score REAL DEFAULT 0,
        technical_score REAL DEFAULT 0,
        hr_score REAL DEFAULT 0,
        final_score REAL DEFAULT 0,
        aptitude_score REAL DEFAULT 0,
        stage TEXT DEFAULT '',
        status TEXT DEFAULT '',
        FOREIGN KEY(candidate_id) REFERENCES candidates(id),
        FOREIGN KEY(job_id) REFERENCES jobs(id)
    );
    CREATE TABLE IF NOT EXISTS technical_questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question TEXT NOT NULL,
        model_answer TEXT NOT NULL,
        category TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS hr_questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        question TEXT NOT NULL,
        keywords TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS interview_questions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        interview_id INTEGER NOT NULL,
        level TEXT NOT NULL,
        question TEXT NOT NULL,
        candidate_answer TEXT DEFAULT '',
        score REAL DEFAULT 0,
        feedback TEXT DEFAULT '',
        FOREIGN KEY(interview_id) REFERENCES interviews(id)
    );
    CREATE TABLE IF NOT EXISTS courses(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        provider TEXT NOT NULL,
        url TEXT NOT NULL,
        focus TEXT NOT NULL,
        topics TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS attempt_questions(
        attempt_id INTEGER NOT NULL,
        round TEXT NOT NULL,
        seq INTEGER NOT NULL,
        question TEXT NOT NULL,
        options TEXT DEFAULT NULL,
        answer TEXT DEFAULT '',
        model_answer TEXT DEFAULT '',
        keywords TEXT DEFAULT '',
        PRIMARY KEY(attempt_id, round, seq)
    );
    """)
    # Migrations: older database files were created before some columns existed.
    # CREATE TABLE IF NOT EXISTS never alters existing tables, so add missing
    # columns here to keep old databases working without losing their data.
    def _ensure_column(table, column, decl):
        cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")

    _ensure_column("questions", "category", "TEXT DEFAULT ''")
    _ensure_column("technical_questions", "category", "TEXT DEFAULT ''")
    _ensure_column("interviews", "aptitude_score", "REAL DEFAULT 0")
    _ensure_column("interviews", "stage", "TEXT DEFAULT ''")
    _ensure_column("interviews", "status", "TEXT DEFAULT ''")
    _ensure_column("candidates", "resume", "TEXT DEFAULT ''")

    # Seed question banks (idempotent — only missing questions are added, so
    # existing databases get the expanded banks without duplicates).
    existing_qs = {row[0] for row in conn.execute("SELECT question FROM questions").fetchall()}
    for bank, category in ((MCQ_BANK, "it-fundamentals"), (APTITUDE_BANK, "general")):
        for q in bank:
            if q[0] not in existing_qs:
                conn.execute("INSERT INTO questions(question,option_a,option_b,option_c,option_d,answer,category) VALUES(?,?,?,?,?,?,?)",
                             q + (category,))
    for category, rows in TECHNICAL_BANKS.items():
        if conn.execute("SELECT COUNT(*) FROM technical_questions WHERE category=?", (category,)).fetchone()[0] == 0:
            conn.executemany("INSERT INTO technical_questions(question,model_answer,category) VALUES(?,?,?)",
                             [(question, model_answer, category) for question, model_answer in rows])
    if conn.execute("SELECT COUNT(*) FROM hr_questions").fetchone()[0] == 0:
        conn.executemany("INSERT INTO hr_questions(question,keywords) VALUES(?,?)", HR_BANK)
    # Demo recruiter account plus a small catalog of sample openings. Seeding
    # is idempotent, so existing databases pick up new postings on restart.
    recruiter = conn.execute("SELECT id FROM users WHERE email='recruiter@airecruit.com'").fetchone()
    if recruiter:
        recruiter_id = recruiter["id"]
    else:
        conn.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                     ("Demo Recruiter", "recruiter@airecruit.com", generate_password_hash("123456"), "recruiter"))
        recruiter_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    # Demo candidate account (same password) so the whole flow can be walked live.
    demo_candidate = conn.execute("SELECT id FROM users WHERE email='candidate@airecruit.com'").fetchone()
    if not demo_candidate:
        conn.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                     ("Demo Candidate", "candidate@airecruit.com", generate_password_hash("123456"), "candidate"))
        demo_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.execute("INSERT INTO candidates(user_id) VALUES(?)", (demo_id,))
    for title, company, description, skills in DEMO_JOBS:
        exists = conn.execute("SELECT 1 FROM jobs WHERE title=? AND company=?", (title, company)).fetchone()
        if not exists:
            conn.execute("INSERT INTO jobs(recruiter_id,title,company,description,skills) VALUES(?,?,?,?,?)",
                         (recruiter_id, title, company, description, skills))

    # Offline course library powering growth-plan recommendations.
    if conn.execute("SELECT COUNT(*) FROM courses").fetchone()[0] == 0:
        conn.executemany("INSERT INTO courses(title,provider,url,focus,topics) VALUES(?,?,?,?,?)", COURSE_BANK)
    # Lightweight schema migration for existing SQLite databases.
    interview_cols = {row[1] for row in conn.execute("PRAGMA table_info(interviews)").fetchall()}
    for col, definition in {
        'audio_score': 'REAL DEFAULT 0',
        'audio_duration': 'REAL DEFAULT 0',
        'audio_rms': 'REAL DEFAULT 0',
        'audio_silence': 'REAL DEFAULT 1',
        'audio_path': "TEXT DEFAULT ''",
        'aptitude_score': 'REAL DEFAULT 0',
        'stage': "TEXT DEFAULT ''",
        'status': "TEXT DEFAULT ''",
        'emotion_score': 'REAL DEFAULT 0',
        'emotion_tone': "TEXT DEFAULT ''",
        'facial_presence': 'REAL DEFAULT 0',
        'facial_expressiveness': 'REAL DEFAULT 0',
    }.items():
        if col not in interview_cols:
            conn.execute(f"ALTER TABLE interviews ADD COLUMN {col} {definition}")
    if 'stage' not in interview_cols:
        # Existing one-shot attempts: mark them finished by their final score.
        conn.execute("""UPDATE interviews SET stage='done',
                         status=CASE WHEN final_score >= ? THEN 'passed' ELSE 'failed' END""",
                     (ROUND_PASS_MARK,))
    q_cols = {row[1] for row in conn.execute("PRAGMA table_info(questions)").fetchall()}
    if 'category' not in q_cols:
        conn.execute("ALTER TABLE questions ADD COLUMN category TEXT DEFAULT ''")
    t_cols = {row[1] for row in conn.execute("PRAGMA table_info(technical_questions)").fetchall()}
    if 'category' not in t_cols:
        conn.execute("ALTER TABLE technical_questions ADD COLUMN category TEXT DEFAULT ''")
    conn.execute("UPDATE questions SET category='it-fundamentals' WHERE category=''")
    conn.execute("UPDATE technical_questions SET category='it-software' WHERE category=''")

    conn.commit()
    conn.close()

def login_required(role=None):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                flash("Access denied.")
                return redirect(url_for("dashboard"))
            return f(*args, **kwargs)
        return wrapper
    return decorator

def allowed(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def allowed_audio(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_AUDIO_EXTENSIONS


# Guarded route for serving private uploads
@app.route("/uploads/<path:filename>")
@login_required()
def serve_upload(filename):
    """Serve private upload files (resumes, interview audio) with authentication."""
    # Prevent directory traversal
    filename = secure_filename(filename)
    if not filename:
        abort(404)
    
    # Check resume folder first
    resume_path = RESUME_DIR / filename
    if resume_path.exists():
        return send_file(resume_path)
    
    # Check interview audio folder
    audio_path = INTERVIEW_AUDIO_DIR / filename
    if audio_path.exists():
        return send_file(audio_path)
    
    abort(404)

def extract_text(path):
    path_str = str(path)
    ext = path_str.rsplit(".",1)[-1].lower()
    if ext == "txt":
        with open(path_str, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    if ext == "pdf" and fitz:
        doc = fitz.open(path_str)
        return "\n".join(page.get_text() for page in doc)
    return ""

def extract_resume_fields(text):
    lower = text.lower()
    known_skills = [
        "python","java","c++","sql","mysql","postgresql","flask","django",
        "javascript","html","css","react","git","github","machine learning",
        "deep learning","nlp","tensorflow","pandas","numpy","scikit-learn",
        "rest api","fastapi","aws","docker","linux"
    ]
    skills = [s for s in known_skills if s in lower]
    education_terms = ["b.e", "btech", "b.tech", "m.e", "mtech", "m.tech",
                       "b.sc", "m.sc", "computer science", "information science"]
    education = [e for e in education_terms if e in lower]
    exp_match = re.findall(r'(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\s*(?:of)?\s*experience', lower)
    experience = exp_match[0] + " years" if exp_match else "Not detected"
    return ", ".join(skills), ", ".join(education), experience

def match_score(candidate_text, job_text):
    candidate_text = candidate_text.strip() or "no information"
    job_text = job_text.strip() or "no information"
    vectorizer = TfidfVectorizer(stop_words="english")
    matrix = vectorizer.fit_transform([candidate_text, job_text])
    score = cosine_similarity(matrix[0:1], matrix[1:2])[0][0] * 100
    return round(float(score), 2)

def extract_keywords(text, top=10):
    """Most informative content words (stop words and short tokens removed)."""
    freq = {}
    for w in re.findall(r"[a-zA-Z][a-zA-Z-]{2,}", (text or "").lower()):
        if w in ENGLISH_STOP_WORDS or len(w) < 4:
            continue
        freq[w] = freq.get(w, 0) + 1
    return sorted(freq, key=freq.get, reverse=True)[:top]

def score_technical(candidate, model_answer):
    """Explainable technical scoring: TF-IDF similarity + key-concept coverage.
    Answers that are too short are capped so one-liners cannot score highly."""
    candidate = (candidate or "").strip()
    if not candidate:
        return 0.0, "No answer provided."
    word_count = len(re.findall(r"\b[\w'-]+\b", candidate))
    similarity = match_score(candidate, model_answer)
    keywords = extract_keywords(model_answer)
    coverage = (sum(1 for w in keywords if w in candidate.lower()) / len(keywords) * 100) if keywords else 50.0
    score = similarity * 0.6 + coverage * 0.4
    if word_count < 20:
        score = min(score, 40.0)
    elif word_count < 35:
        score = min(score, 60.0)
    score = round(min(100.0, max(0.0, score)), 2)
    if score >= 80:
        feedback = "Strong, accurate technical explanation with good coverage of the key concepts."
    elif score >= 55:
        feedback = "Decent answer. Add more depth, precise terminology and an example to score higher."
    else:
        feedback = "Weak answer. Cover the core concepts of the question in more detail."
    return score, feedback

# --------------------------------------------------------------------------
# Growth-plan engine — when a round is failed, suggest targeted courses so the
# candidate can prepare and retake the interview. Local library ranking by
# default; when OPENAI_API_KEY is set, the model tailors a short coaching note.
# --------------------------------------------------------------------------
def _course_tokens(text):
    return set(re.findall(r"[a-z][a-z0-9+#.-]*", (text or "").lower()))

ROUND_LABELS = {"mcq": "Aptitude", "technical": "Technical", "hr": "HR"}
ROUND_REASONS = {
    "mcq": "build up the core fundamentals behind it — logical reasoning plus the CS basics (data structures, algorithms, SQL, Git, web) that keep appearing in role tests.",
    "technical": "go deeper on the role's core concepts so your explanations carry precise terminology and examples.",
    "hr": "structure your story better — clear communication and STAR-style (situation, action, result) answers.",
}
FOCUS_EXTRA_TERMS = {
    "mcq": "data structures algorithms sql git web html css javascript http computer science",
    "technical": "python programming framework api database machine learning engineering",
    "hr": "communication leadership teamwork interviewing",
}

def recommend_courses(conn, job, scores):
    """Return up to three course recommendations for the candidate's weak rounds.

    Courses in the local library are ranked by how well their topics overlap the
    job's title/skills/description, so suggestions stay relevant to the actual
    role the candidate is interviewing for.
    """
    failed = [r for r in ("mcq", "technical", "hr") if scores.get(r, 0) < 60]
    failed.sort(key=lambda r: scores.get(r, 0))  # weakest round first
    if not failed:
        return []
    job_data = dict(job)
    job_text = " ".join(str(v) for v in (job_data.get("title", ""), job_data.get("skills", ""),
                                          job_data.get("description", "")) if v)
    job_tokens = _course_tokens(job_text)

    pool = {}
    for course in conn.execute("SELECT * FROM courses").fetchall():
        if course["focus"] in failed:
            pool.setdefault(course["focus"], []).append(course)

    def rank(course, focus):
        tokens = _course_tokens(f"{course['title']} {course['topics']} {FOCUS_EXTRA_TERMS[focus]}")
        return len(tokens & job_tokens)

    for focus in failed:
        pool.get(focus, []).sort(key=lambda c: (-rank(c, focus), c["id"]))

    picked, picked_ids = [], set()
    # One best pick per failed round (weakest round first), then fill to three.
    for focus in failed:
        for course in pool.get(focus, []):
            if course["id"] not in picked_ids:
                picked.append((focus, course))
                picked_ids.add(course["id"])
                break
    for focus in failed:
        for course in pool.get(focus, []):
            if len(picked) >= 3:
                break
            if course["id"] not in picked_ids:
                picked.append((focus, course))
                picked_ids.add(course["id"])
    return [{
        "title": course["title"],
        "provider": course["provider"],
        "url": course["url"],
        "focus": focus,
        "reason": (f"You scored {scores.get(focus, 0):.0f}% in the {ROUND_LABELS[focus]} round — "
                    f"{ROUND_REASONS[focus]}"),
    } for focus, course in picked[:3]]

def ai_course_guidance(job_title, scores, recommendations):
    """Optional: tailor the growth plan with an LLM when a key is configured."""
    if not recommendations or not _ai_enabled():
        return ""
    try:
        catalog = "\n".join(
            f"- {r['title']} ({r['provider']}) — {r['url']} — {r['reason']}" for r in recommendations)
        client, model, _provider = _llm_client()
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system",
                 "content": "You are a friendly career coach inside a hiring platform. Write one short "
                            "encouraging paragraph (max 90 words) guiding a candidate who just failed an "
                            "interview round. Reference the most relevant courses from the provided list by "
                            "name. No markdown formatting."},
                {"role": "user",
                 "content": (f"Role: {job_title}. Scores — MCQ {scores.get('mcq', 0):.0f}%, "
                             f"Technical {scores.get('technical', 0):.0f}%, "
                             f"HR {scores.get('hr', 0):.0f}%. Available courses:\n{catalog}")},
            ],
            temperature=0.5,
            max_tokens=800,
            timeout=LLM_REQUEST_TIMEOUT)
        return (response.choices[0].message.content or "").strip()
    except Exception:
        app.logger.warning("AI course guidance unavailable; using the local plan.", exc_info=True)
        return ""

# --------------------------------------------------------------------------
# Gated, role-aware interview engine
#   Round 1 Aptitude → (>=60%) → Round 2 Technical → Round 3 HR (pass/fail).
#   The aptitude round gates the way in; the technical round always advances
#   to HR; the attempt passes when the HR round scores >= ROUND_PASS_MARK.
#   Questions are chosen from curated pools matched to the detected job role;
#   Set AI_QUESTIONS=1 to let an agentic LLM draft questions from the posting instead.
# --------------------------------------------------------------------------
LETTERS = "ABCD"
ROUND_NAMES = {"aptitude": "Aptitude", "technical": "Technical", "hr": "HR"}

CATEGORY_KEYWORDS = [
    ("data", "IT", "IT · Data / AI / ML",
     ["data", "analyst", "analytics", "machine learning", "deep learning", " ml", " ai", "tensorflow", "pandas", "numpy", "statistics", "nlp"]),
    ("software", "IT", "IT · Software / Web",
     ["python", "flask", "django", "react", "javascript", "typescript", "html", "css", "frontend", "backend", "full stack", "full-stack", "web", "java", "software", "api", "git", "node", "angular", "developer", "programming"]),
    ("infra", "IT", "IT · Infrastructure / Cloud",
     ["devops", "cloud", "aws", "azure", "docker", "kubernetes", "linux", "network", "sysadmin", "infrastructure", "ci/cd", "cicd"]),
    ("sales", "Non-IT", "Non-IT · Sales / Marketing",
     ["sales", "marketing", "business development", "account manager", "brand", "advertis", "seo", "content", "market", "crm", "revenue"]),
    ("finance", "Non-IT", "Non-IT · Finance / Admin",
     ["finance", "accounting", "accountant", "audit", "payroll", "bookkeep", "tax", "invoice", "budget"]),
    ("hr-admin", "Non-IT", "Non-IT · HR / Admin",
     ["human resource", "human resources", "recruit", "talent", "admin", "office"]),
    ("support", "Non-IT", "Non-IT · Support / Operations",
     ["customer support", "customer service", "support", "operations", "logistics", "call center", "delivery", "retail"]),
]
IT_HINT_WORDS = ["it ", "technology", "software", "developer", "engineer", "computer", "programming", "code", "web", "cloud", "tech"]


def job_category(job):
    """Classify a job as an IT or Non-IT sub-category from its posting text."""
    data = dict(job)
    text = " ".join(str(v).lower() for v in (data.get("title", ""), data.get("title", ""),
                                              data.get("skills", ""), data.get("description", "")) if v)
    best = (0, "general", "Non-IT", "General (Non-IT)")
    for slug, domain, label, keywords in CATEGORY_KEYWORDS:
        score = sum(1 for kw in keywords if kw in text)
        if score > best[0]:
            best = (score, slug, domain, label)
    if best[0] > 0:
        return {"slug": best[1], "domain": best[2], "label": best[3]}
    if any(w in text for w in IT_HINT_WORDS):
        return {"slug": "software", "domain": "IT", "label": "IT · Software / Web"}
    return {"slug": "general", "domain": "Non-IT", "label": "General (Non-IT)"}


def technical_pool_slug(category):
    slug = category["slug"]
    if category["domain"] == "IT":
        return slug if slug in TECHNICAL_BANKS else "it-software"
    return slug if slug in TECHNICAL_BANKS else "non-it-general"


NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
NVIDIA_CHAT_MODEL = os.environ.get("NVIDIA_CHAT_MODEL", "qwen/qwen4-35b-a3b")


def _llm_provider():
    """Return ('openai'|'nvidia', api_key) for the first configured LLM provider."""
    if os.getenv("OPENAI_API_KEY"):
        return "openai", os.environ["OPENAI_API_KEY"]
    if os.getenv("NVIDIA_NIM_API_KEY"):
        return "nvidia", os.environ["NVIDIA_NIM_API_KEY"]
    return None, None


def _ai_enabled():
    return _llm_provider()[0] is not None


def _ai_questions_enabled():
    """Role-aware curated banks are instant and reliable on free hosting; set AI_QUESTIONS=1
    to let an LLM draft questions from the job posting instead (can be slow)."""
    return _ai_enabled() and os.environ.get("AI_QUESTIONS", "0") == "1"


def _llm_client():
    """OpenAI-compatible client for either OpenAI or NVIDIA NIM (no OpenAI credits needed)."""
    provider, key = _llm_provider()
    from openai import OpenAI
    if provider == "nvidia":
        return OpenAI(api_key=key, base_url=NVIDIA_BASE_URL), NVIDIA_CHAT_MODEL, provider
    return OpenAI(api_key=key), os.environ.get("OPENAI_CHAT_MODEL", "gpt-4o-mini"), provider


def _chat_json(messages, temperature=0.5, max_tokens=3000):
    """Run a chat completion that must answer with JSON."""
    messages = [dict(m) for m in messages]
    for m in messages:
        if m.get("role") == "system":
            m["content"] = (m.get("content") or "") + " Output only valid JSON with no markdown or commentary."
            break
    client, model, provider = _llm_client()
    kwargs = dict(model=model, messages=messages, temperature=temperature, max_tokens=max_tokens)
    kwargs["timeout"] = LLM_REQUEST_TIMEOUT
    if provider == "openai":
        kwargs["response_format"] = {"type": "json_object"}
    response = client.chat.completions.create(**kwargs)
    raw = (response.choices[0].message.content or "").strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.I).strip()
    return json.loads(raw or "{}")


def _job_blurb(job, category):
    data = dict(job)
    return " | ".join(str(v) for v in (data.get("title", ""), data.get("skills", ""),
                                        data.get("description", ""), category["label"]) if v)


def _agent_aptitude_questions(job, category):
    """Agentic draft of 5 aptitude MCQs tuned to the job role."""
    data = _chat_json([
        {"role": "system", "content": (
            "You are an AI interviewer. Draft " + str(APTITUDE_PER_ROUND) + " aptitude / reasoning multiple-choice "
            "questions appropriate for the given role. Return strict JSON: "
            "{\"questions\": [{\"question\": \"...\", \"options\": [\"a\",\"b\",\"c\",\"d\"], "
            "\"correct\": <0-3 index>}]}. Questions must be answerable from reasoning alone, "
            "with exactly one clearly correct option and no ambiguity.")},
        {"role": "user", "content": f"Job posting: {_job_blurb(job, category)}"},
    ], temperature=0.7)
    items = data.get("questions") or data.get("mcqs") or []
    result = []
    for item in items[:APTITUDE_PER_ROUND]:
        question = (item.get("question") or "").strip()
        options = [str(o).strip() for o in (item.get("options") or []) if str(o).strip()][:4]
        correct = item.get("correct", 0)
        if not question or len(options) < 2:
            continue
        paired = [{"l": LETTERS[i], "t": options[i]} for i in range(len(options))]
        # Resolve the correct option *after* the shuffle: the stored answer letter
        # must match the label the candidate actually sees, not the pre-shuffle one.
        if isinstance(correct, str):
            if correct in LETTERS:
                correct_idx = LETTERS.index(correct.upper())
            elif correct.isdigit():
                correct_idx = int(correct)
            else:
                correct_idx = None
        elif isinstance(correct, int):
            correct_idx = correct if 0 <= correct < len(options) else None
        else:
            correct_idx = None
        random.shuffle(paired)
        answer = "A"
        if correct_idx is not None:
            answer = next((p["l"] for p in paired if p["t"] == options[correct_idx]), "A")
        result.append({"question": question, "options": paired, "answer": answer})
    return result or None


def _agent_technical_question(job, category):
    """Agentic draft of one open technical question with a model answer."""
    data = _chat_json([
        {"role": "system", "content": (
            "You are an AI technical interviewer. Write ONE open-ended technical "
            "question plus a concise model answer for the given role. Return strict JSON: "
            "{\"question\": \"...\", \"model_answer\": \"...\"}. The question should probe "
            "understanding, not facts the candidate could memorize.")},
        {"role": "user", "content": f"Job posting: {_job_blurb(job, category)}"},
    ], temperature=0.6)
    question = (data.get("question") or "").strip()
    model_answer = (data.get("model_answer") or "").strip()
    if question and model_answer:
        return {"question": question, "model_answer": model_answer}
    return None


def prepare_round_questions(conn, attempt, job, category):
    """Make sure the current round has stored questions, then return them.

    Rows live in attempt_questions so scoring always matches what the candidate
    actually saw, and a page refresh reuses them instead of re-rolling.
    """
    round_name = attempt["stage"]
    if round_name not in ROUND_NAMES:
        return []
    existing = conn.execute("SELECT COUNT(*) FROM attempt_questions WHERE attempt_id=? AND round=?",
                            (attempt["id"], round_name)).fetchone()[0]
    rows = []
    if not existing:
        if round_name == "aptitude":
            picks = []
            if _ai_questions_enabled():
                try:
                    picks = _agent_aptitude_questions(job, category) or []
                except Exception:
                    app.logger.warning("Agent aptitude generation failed; using curated pool.", exc_info=True)
                    picks = []
            if not picks:
                categories = ["general"]
                if category["domain"] == "IT":
                    categories.append("it-fundamentals")
                placeholders = ",".join("?" for _ in categories)
                pool = conn.execute(
                    f"SELECT * FROM questions WHERE category IN ({placeholders}) ORDER BY RANDOM() LIMIT ?",
                    categories + [APTITUDE_PER_ROUND]).fetchall()
                for q in pool:
                    correct_text = q[f"option_{q['answer'].lower()}"] if q["answer"] in LETTERS else None
                    paired = [{"l": LETTERS[i], "t": q[f"option_{LETTERS[i].lower()}"]} for i in range(4)]
                    random.shuffle(paired)
                    # Re-label the correct option after the shuffle, otherwise the
                    # stored answer letter no longer points at the right option text.
                    answer = q["answer"]
                    if correct_text is not None:
                        answer = next((p["l"] for p in paired if p["t"] == correct_text), q["answer"])
                    picks.append({"question": q["question"], "options": paired, "answer": answer})
            for seq, item in enumerate(picks, 1):
                conn.execute("INSERT INTO attempt_questions(attempt_id,round,seq,question,options,answer) VALUES(?,?,?,?,?,?)",
                             (attempt["id"], round_name, seq, item["question"], json.dumps(item["options"]), item["answer"]))
        elif round_name == "technical":
            pick = None
            if _ai_questions_enabled():
                try:
                    pick = _agent_technical_question(job, category)
                except Exception:
                    app.logger.warning("Agent technical question failed; using curated pool.", exc_info=True)
                    pick = None
            if not pick:
                pool_slug = technical_pool_slug(category)
                q = conn.execute("SELECT * FROM technical_questions WHERE category=? ORDER BY RANDOM() LIMIT 1",
                                 (pool_slug,)).fetchone()
                if q:
                    pick = {"question": q["question"], "model_answer": q["model_answer"]}
            if pick:
                conn.execute("INSERT INTO attempt_questions(attempt_id,round,seq,question,model_answer) VALUES(?,?,?,?,?)",
                             (attempt["id"], round_name, 1, pick["question"], pick["model_answer"]))
        elif round_name == "hr":
            q = conn.execute("SELECT * FROM hr_questions ORDER BY RANDOM() LIMIT 1").fetchone()
            if q:
                conn.execute("INSERT INTO attempt_questions(attempt_id,round,seq,question,keywords) VALUES(?,?,?,?,?)",
                             (attempt["id"], round_name, 1, q["question"], q["keywords"]))
        conn.commit()
        rows = conn.execute("SELECT * FROM attempt_questions WHERE attempt_id=? AND round=? ORDER BY seq",
                            (attempt["id"], round_name)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM attempt_questions WHERE attempt_id=? AND round=? ORDER BY seq",
                            (attempt["id"], round_name)).fetchall()
    out = []
    for row in rows:
        item = {"seq": row["seq"], "question": row["question"], "options": None,
                "keywords": row["keywords"] or "", "model_answer": row["model_answer"] or ""}
        if row["options"]:
            try:
                item["options"] = json.loads(row["options"])
            except ValueError:
                item["options"] = None
        out.append(item)
    return out


def llm_hr_judge(question, answer, job_title):
    """HR content evaluation with an LLM judge when a key is configured."""
    if not _ai_enabled() or not (answer or "").strip():
        return None
    try:
        data = _chat_json([
            {"role": "system", "content": (
                "You are a fair HR interviewer. Score the candidate's spoken/text answer "
                "to the behavioral question. Return strict JSON with numeric keys 0-100: "
                "relevance, structure, communication, hr_score, plus a short feedback string. "
                "Reward specific STAR-style evidence (situation, action, result); never infer "
                "emotion, personality or honesty from the voice.")},
            {"role": "user", "content": f"Role: {job_title}\nQuestion: {question}\nAnswer: {answer}"},
        ], temperature=0.3, max_tokens=2000)
        for key in ("relevance", "structure", "communication", "hr_score"):
            data[key] = max(0.0, min(100.0, float(data.get(key, 0))))
        data["hr_score"] = round(data["hr_score"], 2)
        data["feedback"] = str(data.get("feedback") or "").strip()
        return data
    except Exception:
        app.logger.warning("LLM HR judge unavailable; using the local engine.", exc_info=True)
        return None


def _render_attempt(conn, attempt):
    """Render report.html for one finished attempt (shared by report routes)."""
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (attempt["job_id"],)).fetchone()
    details = []
    if attempt:
        rows = conn.execute("SELECT level,question,candidate_answer,score,feedback FROM interview_questions WHERE interview_id=? ORDER BY id",
                            (attempt["id"],)).fetchall()
        details = [{"level": r["level"], "question": r["question"], "answer": r["candidate_answer"],
                    "score": r["score"], "feedback": r["feedback"] or ""} for r in rows]
    aptitude = attempt["aptitude_score"] or attempt["mcq_score"] or 0
    technical = attempt["technical_score"] or 0
    hr = attempt["hr_score"] or 0
    qualified = attempt["status"] == "passed"
    level_key = {"MCQ": "mcq", "Aptitude": "mcq", "Technical": "technical", "HR": "hr"}
    attempted = {level_key.get(d["level"], "") for d in details}
    attempted.discard("")
    # Growth plans only target rounds the candidate actually reached.
    scores = {}
    for key, value in (("mcq", aptitude), ("technical", technical), ("hr", hr)):
        if key in attempted:
            scores[key] = value
    recommendations, ai_guidance = [], ""
    if not qualified and job:
        recommendations = recommend_courses(conn, job, scores)
        ai_guidance = ai_course_guidance(job["title"], scores, recommendations)
    return render_template(
        "report.html", job=job, aptitude=aptitude, technical=technical, hr=hr,
        final=attempt["final_score"] or 0, audio_score=attempt["audio_score"] or 0,
        emotion_score=attempt["emotion_score"] or 0,
        emotion_tone=attempt["emotion_tone"] or "",
        facial_presence=attempt["facial_presence"] or 0,
        facial_expressiveness=attempt["facial_expressiveness"] or 0,
        camera_used=(attempt["facial_presence"] or 0) > 0 or (attempt["facial_expressiveness"] or 0) > 0,
        qualified=qualified,
        attempted_aptitude="mcq" in attempted,
        attempted_technical="technical" in attempted,
        attempted_hr="hr" in attempted,
        passed_aptitude=aptitude >= ROUND_PASS_MARK,
        passed_technical=technical >= ROUND_PASS_MARK,
        passed_hr=hr >= ROUND_PASS_MARK,
        pass_mark=int(ROUND_PASS_MARK),
        details=details, recommendations=recommendations, ai_guidance=ai_guidance)


@app.context_processor
def inject_user():
    return {"current_user": session.get("name"), "role": session.get("role")}

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET","POST"])
@limiter.limit("1000000 per minute") if limiter else lambda f: f
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "candidate")
        if role not in ("candidate", "recruiter"):
            role = "candidate"
        if not name or not email or not password:
            flash("Please fill in all fields.")
            return render_template("register.html")
        conn = get_db()
        try:
            cur = conn.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                               (name,email,generate_password_hash(password),role))
            user_id = cur.lastrowid
            if role == "candidate":
                conn.execute("INSERT INTO candidates(user_id) VALUES(?)", (user_id,))
            conn.commit()
            flash("Registration successful. Please log in.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Email already registered.")
        finally:
            conn.close()
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
@limiter.limit("1000000 per minute") if limiter else lambda f: f
def login():
    if request.method == "POST":
        email, password = request.form["email"].strip().lower(), request.form["password"]
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password"], password):
            session.update(user_id=user["id"], name=user["name"], role=user["role"])
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required()
def dashboard():
    if session["role"] == "candidate":
        return redirect(url_for("candidate_dashboard"))
    return redirect(url_for("recruiter_dashboard"))

@app.route("/candidate")
@login_required("candidate")
def candidate_dashboard():
    conn = get_db()
    candidate = conn.execute("SELECT * FROM candidates WHERE user_id=?", (session["user_id"],)).fetchone()
    jobs = conn.execute("SELECT * FROM jobs ORDER BY id DESC").fetchall()
    applications = conn.execute("""
        SELECT applications.*, jobs.title, jobs.company
        FROM applications JOIN jobs ON jobs.id=applications.job_id
        WHERE applications.candidate_id=? ORDER BY applications.id DESC
    """, (candidate["id"],)).fetchall()
    conn.close()
    return render_template("candidate_dashboard.html", candidate=candidate, jobs=jobs, applications=applications)

@app.route("/profile", methods=["POST"])
@login_required("candidate")
def profile():
    conn = get_db()
    conn.execute("""UPDATE candidates SET skills=?, education=?, experience=?
                    WHERE user_id=?""",
                 (request.form["skills"],request.form["education"],
                  request.form["experience"],session["user_id"]))
    conn.commit(); conn.close()
    flash("Profile updated.")
    return redirect(url_for("candidate_dashboard"))

@app.route("/resume", methods=["POST"])
@login_required("candidate")
def resume():
    file = request.files.get("resume")
    if not file or not file.filename or not allowed(file.filename):
        flash("Upload a PDF or TXT resume.")
        return redirect(url_for("candidate_dashboard"))
    
    # Check file size
    file.seek(0, os.SEEK_END)
    file_size = file.tell()
    file.seek(0)
    if file_size > MAX_RESUME_SIZE:
        flash(f"Resume file too large. Maximum size is {MAX_RESUME_SIZE // (1024*1024)} MB.")
        return redirect(url_for("candidate_dashboard"))
    
    filename = secure_filename(file.filename)
    path = RESUME_DIR / f"{session['user_id']}_{filename}"
    file.save(path)
    text = extract_text(path)
    skills, education, experience = extract_resume_fields(text)
    conn = get_db()
    conn.execute("""UPDATE candidates SET resume=?, skills=?, education=?, experience=?
                    WHERE user_id=?""",
                 (filename, skills, education, experience, session["user_id"]))
    conn.commit(); conn.close()
    flash("Resume parsed successfully.")
    return redirect(url_for("candidate_dashboard"))

@app.route("/apply/<int:job_id>")
@login_required("candidate")
def apply(job_id):
    conn = get_db()
    candidate = conn.execute("SELECT * FROM candidates WHERE user_id=?", (session["user_id"],)).fetchone()
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not job:
        conn.close(); flash("Job not found."); return redirect(url_for("candidate_dashboard"))
    candidate_text = " ".join([candidate["skills"] or "", candidate["education"] or "", candidate["experience"] or ""])
    job_text = " ".join([job["title"], job["description"], job["skills"]])
    score = match_score(candidate_text, job_text)
    try:
        conn.execute("""INSERT INTO applications(candidate_id,job_id,match_score)
                        VALUES(?,?,?)""", (candidate["id"],job_id,score))
        conn.commit(); flash(f"Application submitted. AI match: {score}%")
    except sqlite3.IntegrityError:
        flash("You have already applied for this job.")
    conn.close()
    return redirect(url_for("candidate_dashboard"))

@app.route("/recruiter")
@login_required("recruiter")
def recruiter_dashboard():
    conn = get_db()
    jobs = conn.execute("SELECT * FROM jobs WHERE recruiter_id=? ORDER BY id DESC", (session["user_id"],)).fetchall()
    applicants = conn.execute("""
        SELECT applications.*, jobs.title, jobs.company, users.name, users.email,
               candidates.skills, candidates.education, candidates.experience,
               (SELECT emotion_tone FROM interviews
                 WHERE candidate_id=applications.candidate_id AND job_id=applications.job_id
                   AND status IN ('passed','failed') ORDER BY id DESC LIMIT 1) AS emotion_tone,
               (SELECT emotion_score FROM interviews
                 WHERE candidate_id=applications.candidate_id AND job_id=applications.job_id
                   AND status IN ('passed','failed') ORDER BY id DESC LIMIT 1) AS emotion_score
        FROM applications
        JOIN jobs ON jobs.id=applications.job_id
        JOIN candidates ON candidates.id=applications.candidate_id
        JOIN users ON users.id=candidates.user_id
        WHERE jobs.recruiter_id=? ORDER BY applications.match_score DESC
    """, (session["user_id"],)).fetchall()
    conn.close()
    return render_template("recruiter_dashboard.html", jobs=jobs, applicants=applicants)

@app.route("/job/new", methods=["POST"])
@login_required("recruiter")
def new_job():
    conn = get_db()
    conn.execute("""INSERT INTO jobs(recruiter_id,title,company,description,skills)
                    VALUES(?,?,?,?,?)""",
                 (session["user_id"],request.form["title"],request.form["company"],
                  request.form["description"],request.form["skills"]))
    conn.commit(); conn.close()
    flash("Job posted.")
    return redirect(url_for("recruiter_dashboard"))


def evaluate_hr_answer(answer, hr_question=None):
    """Explainable HR evaluation. When an hr_questions row is supplied, its
    topic keywords are blended into the relevance model so scoring is specific
    to the actual question the candidate was asked."""
    answer=(answer or "").strip()
    if not answer:
        return {"relevance":0.0,"structure":0.0,"communication":0.0,
                "hr_score":0.0,"word_count":0,
                "feedback":"No spoken answer was captured."}

    base = ("teamwork problem solving communication responsibility learning adaptability "
            "challenge action result outcome leadership collaboration")
    if hr_question and hr_question["keywords"]:
        base = base + " " + hr_question["keywords"]
    relevance=match_score(answer, base)

    words=re.findall(r"\b[\w'-]+\b",answer)
    word_count=len(words)
    lower=answer.lower()
    terms=["problem","challenge","issue","situation","task","action","solution",
           "solved","result","outcome","learned","improved","because","therefore"]
    hits=sum(1 for t in terms if t in lower)
    length_component=min(100.0,(word_count/90.0)*100.0)
    structure=min(100.0,length_component*.55+min(hits,7)/7*45)

    if SentimentIntensityAnalyzer:
        compound=SentimentIntensityAnalyzer().polarity_scores(answer)["compound"]
        communication=((compound+1)/2)*45+min(word_count/80,1)*35
    else:
        communication=min(100.0,45+min(word_count/80,1)*35)
    communication=min(100.0,communication)

    # Very short answers are capped: a one-liner cannot be a "strong" response.
    if word_count < 12:
        structure = min(structure, 45.0)
        communication = min(communication, 60.0)
    hr_score=round(relevance*.40+structure*.35+communication*.25,2)

    if hr_score>=80:
        feedback="Strong, relevant response with clear evidence and outcome."
    elif hr_score>=60:
        feedback="Good response. Add a clearer action and measurable result."
    else:
        feedback="Try a structured STAR-style answer: situation, action, result."

    return {"relevance":round(relevance,2),"structure":round(structure,2),
            "communication":round(communication,2),"hr_score":hr_score,
            "word_count":word_count,"feedback":feedback}


def emotion_readout(answer, facial_presence=0.0, facial_expressiveness=0.0):
    """Explainable emotional-context readout for the HR round.

    Two local, signal-based inputs:
      - language tone: VADER sentiment plus confidence cues (agency vs hedging)
        read from the typed/transcribed answer;
      - camera engagement: face presence + expressiveness sampled by the
        browser's FaceDetector while the candidate speaks.

    This deliberately measures tone and engagement signals only — never
    personality, honesty, or identity — and every component is returned so
    the report can show exactly what was measured.
    """
    answer = (answer or "").strip()
    lower = " " + answer.lower() + " "
    sentiment, tone, confidence = 50.0, "neutral", 50.0
    if answer:
        if SentimentIntensityAnalyzer:
            compound = SentimentIntensityAnalyzer().polarity_scores(answer)["compound"]
            sentiment = (compound + 1) / 2 * 100
            if compound >= 0.15:
                tone = "positive"
            elif compound <= -0.15:
                tone = "reserved"
        agency = sum(1 for w in (" i ", " we ", " my ", " our ") if w in lower)
        hedges = sum(1 for w in ("maybe", "perhaps", "i think", "probably", "not sure", "kind of", "sort of") if w in lower)
        confidence = max(0.0, min(100.0, 50 + agency * 3 - hedges * 8))
    tone_score = sentiment * 0.6 + confidence * 0.4
    camera_used = facial_presence > 0 or facial_expressiveness > 0
    facial_score = max(0.0, min(100.0, facial_presence * 70 + facial_expressiveness * 30))
    if camera_used:
        score = tone_score * 0.5 + facial_score * 0.5
        label = "engaged & positive" if score >= 66 else "engaged" if score >= 50 else "reserved delivery"
    else:
        score = tone_score
        label = tone
    return {
        "score": round(score, 2),
        "tone": tone,
        "sentiment": round(sentiment, 1),
        "confidence": round(confidence, 1),
        "facial_presence": round(facial_presence * 100, 1),
        "facial_expressiveness": round(facial_expressiveness * 100, 1),
        "camera_used": camera_used,
        "label": label,
    }


@app.route("/api/transcribe", methods=["POST"])
@login_required("candidate")
def transcribe_audio():
    audio = request.files.get("audio")
    if not audio:
        return jsonify({"transcript": "", "error": "No audio supplied."}), 400

    # Prefer NVIDIA NIM if configured, otherwise fall back to OpenAI.
    # If neither server provider is configured, return immediately so the browser's
    # built-in SpeechRecognition (Chrome/Edge) can provide the live transcript.
    nvidia_key = os.getenv("NVIDIA_NIM_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    nim_endpoint = os.getenv("NVIDIA_NIM_ENDPOINT")
    if not (nvidia_key and nim_endpoint) and not openai_key:
        return jsonify({"transcript": "", "configured": False, "provider": None})

    # Prepare file tuple for multipart upload
    file_tuple = (audio.filename, audio.stream, audio.mimetype or "audio/webm")

    # ---- NVIDIA NIM path ----
    if nvidia_key and nim_endpoint:
        try:
            import requests
            headers = {"Authorization": f"Bearer {nvidia_key}"}
            files = {"file": file_tuple}
            data = {"language": os.getenv("NVIDIA_NIM_LANGUAGE", "en-US")}
            # NVCF endpoints reject an unexpected "model" field unless overridden explicitly.
            if os.getenv("NVIDIA_NIM_MODEL"):
                data["model"] = os.environ["NVIDIA_NIM_MODEL"]
            resp = requests.post(nim_endpoint, headers=headers, files=files, data=data, timeout=60)
            if resp.status_code != 200:
                raise RuntimeError(f"NVIDIA NIM error {resp.status_code}: {resp.text}")
            payload = resp.json()
            # Expected JSON contains a "text" field (adjust if different)
            transcript = payload.get("text") or payload.get("transcript") or ""
            return jsonify({"transcript": transcript, "configured": True, "provider": "nvidia"})
        except Exception as exc:
            app.logger.exception("NVIDIA NIM transcription failed")
            # fall through to OpenAI if key exists, else return error
            if not openai_key:
                return jsonify({"transcript": "", "configured": True, "error": str(exc)}), 502

    # ---- OpenAI path (original) ----
    if openai_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=openai_key)
            result = client.audio.transcriptions.create(
                model="gpt-4o-mini-transcribe", file=file_tuple
            )
            return jsonify({"transcript": getattr(result, "text", ""), "configured": True, "provider": "openai"})
        except Exception as exc:
            app.logger.exception("OpenAI transcription failed")
            return jsonify({"transcript": "", "configured": True, "error": str(exc)}), 502

    # No provider configured
    return jsonify({"transcript": "", "configured": False})

@app.route("/api/audio-upload", methods=["POST"])
@login_required("candidate")
def audio_upload():
    audio = request.files.get("audio")
    if not audio or not audio.filename:
        return jsonify({"ok": False, "error": "No audio recording received."}), 400

    # Check file size using content_length if available (FileStorage has it)
    audio_size = getattr(audio, "content_length", None)
    if audio_size is None:
        # fallback: read stream to bytes (small files)
        try:
            audio.stream.seek(0, os.SEEK_END)
            audio_size = audio.stream.tell()
            audio.stream.seek(0)
        except Exception:
            audio_size = 0
    if audio_size and audio_size > MAX_AUDIO_SIZE:
        return jsonify({"ok": False, "error": f"Audio file too large. Maximum size is {MAX_AUDIO_SIZE // (1024*1024)} MB."}), 400

    # Validate audio file extension
    ext = Path(audio.filename).suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        ext = '.webm'  # Default to webm for browser recordings

    filename = f"{session['user_id']}_{uuid.uuid4().hex}{ext}"
    path = INTERVIEW_AUDIO_DIR / filename
    try:
        audio.save(path)
    except Exception as exc:
        app.logger.exception("Failed to save audio file")
        return jsonify({"ok": False, "error": "Could not save audio file."}), 500

    try:
        duration = float(request.form.get("duration", 0) or 0)
        rms = float(request.form.get("rms", 0) or 0)
        silence = float(request.form.get("silence", 1) or 1)
    except ValueError:
        duration, rms, silence = 0, 0, 1

    # This score measures recording quality only (audibility + usable speech
    # coverage). It deliberately does not infer emotion, personality, honesty,
    # confidence, or other sensitive traits from the voice.
    audibility = min(100.0, max(0.0, rms * 2600.0))
    speech_coverage = max(0.0, min(100.0, (1.0 - silence) * 100.0))
    audio_score = round(audibility * 0.55 + speech_coverage * 0.45, 2)

    return jsonify({
        "ok": True,
        "audio_score": audio_score,
        "duration": round(duration, 2),
        "rms": round(rms, 5),
        "silence": round(silence, 4),
        "audio_path": f"uploads/interviews/{filename}"
    })

@app.route("/api/hr-evaluate", methods=["POST"])
@login_required("candidate")
def hr_evaluate():
    data=request.get_json(silent=True) or {}
    return jsonify(evaluate_hr_answer(data.get("transcript","")))

@app.route("/interview/<int:job_id>")
@login_required("candidate")
def interview(job_id):
    """Resume an in-progress gated attempt or start a fresh one at Round 1."""
    conn = get_db()
    candidate = conn.execute("SELECT * FROM candidates WHERE user_id=?", (session["user_id"],)).fetchone()
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not job or not candidate:
        conn.close(); flash("Job not found."); return redirect(url_for("candidate_dashboard"))
    attempt = conn.execute("""SELECT * FROM interviews WHERE candidate_id=? AND job_id=? AND status='in_progress'
                              ORDER BY id DESC LIMIT 1""", (candidate["id"], job_id)).fetchone()
    if not attempt:
        cur = conn.execute("INSERT INTO interviews(candidate_id,job_id,stage,status) VALUES(?,?,?,?)",
                           (candidate["id"], job_id, "aptitude", "in_progress"))
        attempt = conn.execute("SELECT * FROM interviews WHERE id=?", (cur.lastrowid,)).fetchone()
        conn.commit()
    if attempt["status"] in ("passed", "failed"):
        conn.close()
        return redirect(url_for("attempt_report", attempt_id=attempt["id"]))
    category = job_category(job)
    questions = prepare_round_questions(conn, attempt, job, category)
    if not questions:
        conn.close()
        flash("No questions are available for this round yet. Please try again shortly.")
        return redirect(url_for("candidate_dashboard"))
    stage = attempt["stage"]
    round_order = ["aptitude", "technical", "hr"]
    phase_names = ["Aptitude", "Technical", "HR"]
    round_idx = round_order.index(stage) if stage in round_order else 0
    conn.close()
    return render_template("interview.html", job=job, current_round=stage, category=category,
                           questions=questions, pass_mark=int(ROUND_PASS_MARK),
                           round_idx=round_idx, phase_names=phase_names, attempt_id=attempt["id"])


def _current_attempt(conn, candidate_id, job_id, stage):
    """Fetch the candidate's active attempt for this job+round, or None."""
    return conn.execute("""SELECT * FROM interviews
                           WHERE candidate_id=? AND job_id=? AND status='in_progress' AND stage=?
                           ORDER BY id DESC LIMIT 1""", (candidate_id, job_id, stage)).fetchone()


@app.route("/interview/<int:job_id>/aptitude", methods=["POST"])
@login_required("candidate")
def submit_aptitude(job_id):
    conn = get_db()
    candidate = conn.execute("SELECT * FROM candidates WHERE user_id=?", (session["user_id"],)).fetchone()
    attempt = _current_attempt(conn, candidate["id"], job_id, "aptitude")
    if not attempt:
        conn.close(); flash("That round is no longer active — restart the interview.")
        return redirect(url_for("interview", job_id=job_id))
    rows = conn.execute("SELECT * FROM attempt_questions WHERE attempt_id=? AND round='aptitude' ORDER BY seq",
                        (attempt["id"],)).fetchall()
    if not rows:
        conn.close(); flash("Round questions expired — restart the interview.")
        return redirect(url_for("interview", job_id=job_id))
    correct = sum(1 for q in rows if request.form.get(f"q{q['seq']}") == q["answer"])
    aptitude = round(correct / len(rows) * 100, 2)
    passed = aptitude >= ROUND_PASS_MARK
    for q in rows:
        chosen = request.form.get(f"q{q['seq']}", "")
        conn.execute("INSERT INTO interview_questions(interview_id,level,question,candidate_answer,score,feedback) VALUES(?,?,?,?,?,?)",
                     (attempt["id"], "Aptitude", q["question"], chosen,
                      100.0 if chosen == q["answer"] else 0.0, ""))
    if passed:
        conn.execute("UPDATE interviews SET aptitude_score=?, stage='technical' WHERE id=?", (aptitude, attempt["id"]))
        flash(f"Round 1 cleared with {aptitude:.0f}%. Round 2 (Technical) is now unlocked.")
        target = url_for("interview", job_id=job_id)
    else:
        conn.execute("UPDATE interviews SET aptitude_score=?, stage='done', status='failed' WHERE id=?", (aptitude, attempt["id"]))
        flash(f"Aptitude round scored {aptitude:.0f}% — you need {int(ROUND_PASS_MARK)}% to advance. Review your growth plan and retake.")
        target = url_for("attempt_report", attempt_id=attempt["id"])
    conn.commit(); conn.close()
    return redirect(target)


@app.route("/interview/<int:job_id>/technical", methods=["POST"])
@login_required("candidate")
def submit_technical(job_id):
    conn = get_db()
    candidate = conn.execute("SELECT * FROM candidates WHERE user_id=?", (session["user_id"],)).fetchone()
    attempt = _current_attempt(conn, candidate["id"], job_id, "technical")
    if not attempt:
        conn.close(); flash("That round is no longer active — restart the interview.")
        return redirect(url_for("interview", job_id=job_id))
    q = conn.execute("SELECT * FROM attempt_questions WHERE attempt_id=? AND round='technical' LIMIT 1",
                     (attempt["id"],)).fetchone()
    answer = request.form.get("technical_answer", "")
    if q:
        technical, feedback = score_technical(answer, q["model_answer"])
        conn.execute("INSERT INTO interview_questions(interview_id,level,question,candidate_answer,score,feedback) VALUES(?,?,?,?,?,?)",
                     (attempt["id"], "Technical", q["question"], answer, technical, feedback))
    else:
        technical, feedback = score_technical(answer, "Provide a thorough, well-structured technical explanation.")
    # The technical round no longer gates progression: candidates always
    # advance to the HR round, regardless of the technical score.
    conn.execute("UPDATE interviews SET technical_score=?, stage='hr' WHERE id=?", (technical, attempt["id"]))
    flash(f"Round 2 complete — you scored {technical:.0f}%. Round 3 (HR) is now unlocked.")
    conn.commit(); conn.close()
    return redirect(url_for("interview", job_id=job_id))


@app.route("/interview/<int:job_id>/hr", methods=["POST"])
@login_required("candidate")
def submit_hr(job_id):
    conn = get_db()
    candidate = conn.execute("SELECT * FROM candidates WHERE user_id=?", (session["user_id"],)).fetchone()
    attempt = _current_attempt(conn, candidate["id"], job_id, "hr")
    if not attempt:
        conn.close(); flash("That round is no longer active — restart the interview.")
        return redirect(url_for("interview", job_id=job_id))
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    q = conn.execute("SELECT * FROM attempt_questions WHERE attempt_id=? AND round='hr' LIMIT 1",
                     (attempt["id"],)).fetchone()
    hr_answer = request.form.get("hr_answer", "")
    question_text = q["question"] if q else "Tell us about a time you solved a difficult problem."
    llm_result = llm_hr_judge(question_text, hr_answer, job["title"] if job else "")
    if llm_result:
        hr_content, feedback = llm_result["hr_score"], llm_result["feedback"]
    else:
        local = evaluate_hr_answer(hr_answer, {"keywords": (q["keywords"] if q else "")})
        hr_content, feedback = local["hr_score"], local["feedback"]
    try:
        audio_score = float(request.form.get("audio_score", 0) or 0)
        audio_duration = float(request.form.get("audio_duration", 0) or 0)
        audio_rms = float(request.form.get("audio_rms", 0) or 0)
        audio_silence = float(request.form.get("audio_silence", 1) or 1)
    except ValueError:
        audio_score, audio_duration, audio_rms, audio_silence = 0, 0, 0, 1
    audio_path = request.form.get("audio_path", "")
    try:
        facial_presence = float(request.form.get("facial_presence", 0) or 0)
        facial_expressiveness = float(request.form.get("facial_expressiveness", 0) or 0)
    except ValueError:
        facial_presence, facial_expressiveness = 0.0, 0.0
    # Emotional context: explainable language tone + camera engagement.
    emotion = emotion_readout(hr_answer, facial_presence, facial_expressiveness)
    # HR = 65% answer content + 10% audio-signal quality + 25% emotional context.
    hr = round(float(hr_content) * 0.65 + audio_score * 0.10 + emotion["score"] * 0.25, 2)
    passed = hr >= ROUND_PASS_MARK
    if q:
        conn.execute("INSERT INTO interview_questions(interview_id,level,question,candidate_answer,score,feedback) VALUES(?,?,?,?,?,?)",
                     (attempt["id"], "HR", q["question"], hr_answer, hr_content, feedback))
    final = round(((attempt["aptitude_score"] or 0) + (attempt["technical_score"] or 0) + hr) / 3.0, 2)
    if passed:
        conn.execute("UPDATE interviews SET hr_score=?, final_score=?, audio_score=?, audio_duration=?, audio_rms=?, audio_silence=?, audio_path=?, emotion_score=?, emotion_tone=?, facial_presence=?, facial_expressiveness=?, stage='done', status='passed' WHERE id=?",
                     (hr, final, audio_score, audio_duration, audio_rms, audio_silence, audio_path,
                      emotion["score"], emotion["tone"], facial_presence, facial_expressiveness, attempt["id"]))
        flash(f"Congratulations — all three rounds cleared ({final:.1f}% average).")
    else:
        conn.execute("UPDATE interviews SET hr_score=?, final_score=?, audio_score=?, audio_duration=?, audio_rms=?, audio_silence=?, audio_path=?, emotion_score=?, emotion_tone=?, facial_presence=?, facial_expressiveness=?, stage='done', status='failed' WHERE id=?",
                     (hr, final, audio_score, audio_duration, audio_rms, audio_silence, audio_path,
                      emotion["score"], emotion["tone"], facial_presence, facial_expressiveness, attempt["id"]))
        flash(f"HR round scored {hr:.0f}% — you need {int(ROUND_PASS_MARK)}% to pass. Review your growth plan and retake.")
    conn.commit(); conn.close()
    return redirect(url_for("attempt_report", attempt_id=attempt["id"]))


@app.route("/report/attempt/<int:attempt_id>")
@login_required("candidate")
def attempt_report(attempt_id):
    conn = get_db()
    candidate = conn.execute("SELECT * FROM candidates WHERE user_id=?", (session["user_id"],)).fetchone()
    attempt = conn.execute("SELECT * FROM interviews WHERE id=? AND candidate_id=?",
                           (attempt_id, candidate["id"])).fetchone()
    if not attempt:
        conn.close(); flash("Report not found."); return redirect(url_for("candidate_dashboard"))
    html = _render_attempt(conn, attempt)
    conn.close()
    return html


@app.route("/report/<int:job_id>")
@login_required("candidate")
def latest_report(job_id):
    """Latest finished attempt for a job (used from the dashboard)."""
    conn = get_db()
    candidate = conn.execute("SELECT * FROM candidates WHERE user_id=?", (session["user_id"],)).fetchone()
    result = conn.execute("""SELECT * FROM interviews WHERE candidate_id=? AND job_id=?
                             AND status IN ('passed','failed') ORDER BY id DESC LIMIT 1""",
                          (candidate["id"], job_id)).fetchone()
    if not result:
        conn.close(); flash("No completed interview report found for this job yet.")
        return redirect(url_for("candidate_dashboard"))
    html = _render_attempt(conn, result)
    conn.close()
    return html

@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


# CSRF exemption for browser API endpoints called via fetch() from the interview page.
if csrf:
    for _api_view in (transcribe_audio, audio_upload, hr_evaluate):
        csrf.exempt(_api_view)

# Seed the SQLite schema on import so WSGI servers (gunicorn) work without running app.py.
init_db()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )
