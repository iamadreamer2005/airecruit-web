# AIRecruit ??? Intelligent Job Matching & Automated Interview System

A submission-ready, high-motion web application that matches candidates to jobs with AI scoring and runs a fully automated **3-level interview**:

1. **Technical MCQ** ??? randomized questions with shuffled options
2. **Semantic Technical Evaluation** ??? free-text answer scored with TF-IDF similarity + key-concept coverage
3. **Live HR Round** ??? camera + microphone capture, audio sampling, optional AI transcription, and a local emotional-context readout (language tone + camera engagement)

Built with Flask + SQLite + scikit-learn. No external AI service is required for core functionality; everything runs locally.

---

## ??? Features

- **Candidate & Recruiter authentication** (session-based)
- **Resume parsing** ??? upload PDF/TXT, auto-extract skills, education and experience
- **AI job matching** ??? TF-IDF + cosine similarity ranks candidates per role
- **Role-aware interviews** ??? aptitude ??? technical ??? HR; the aptitude round must clear **60%** to advance, and a retry restarts at Round 1:
  - Jobs are classified **IT / Non-IT** into sub-areas (software/web, data/AI, infra, sales & marketing, ???) and each round draws from role-matched question pools
  - With `OPENAI_API_KEY` set, an agentic AI drafts the aptitude + technical questions straight from the job posting and an LLM judge scores the HR answer
  - HR questions are scored with question-specific keywords
- **Live voice round** ??? browser mic recording via `MediaRecorder`, signal-level quality sampling (RMS + silence), optional server-side transcription with OpenAI
- **Explainable scoring** ??? transparent weights and per-question feedback
- **Detailed report** ??? animated score ring, per-round breakdown and a question-by-question audit trail
- **Premium UI** ??? warm graphite dark theme with a single violet accent; the landing page adds a 3D WebGL hero, scroll-driven animation (GSAP ScrollTrigger), duotone imagery and a kinetic stats ticker (no front-end build step; see `DESIGN.md`)
- **Growth plans** ??? any failed interview round triggers targeted course recommendations (offline library by default, AI-tailored when `OPENAI_API_KEY` is set) so candidates can prepare and retake until they're placed
- **Sample job catalog** ??? six demo openings are seeded automatically for the demo recruiter

---

## ???? Tech Stack

| Layer      | Technology                                  |
|------------|---------------------------------------------|
| Backend    | Python 3.9+, Flask, Werkzeug                |
| Database   | SQLite (auto-created at first run)          |
| NLP        | scikit-learn (TF-IDF, cosine similarity), VADER sentiment |
| PDF parsing| PyMuPDF (`fitz`)                            |
| Frontend   | Jinja2 templates, Bootstrap 5 grid, custom CSS/JS |
| Browser API| `getUserMedia`, `MediaRecorder`, Web Audio   |
| Optional   | OpenAI API for speech-to-text transcription |

---

## ???? Project Structure

```
AIRecruit_Phase2_FINAL_VSCode/
????????? app.py                  # Flask application (routes, DB, scoring engine)
????????? requirements.txt        # Python dependencies
????????? README.md
????????? airecruit.db            # SQLite database (created automatically)
????????? static/
???   ????????? css/app.css         # Premium design system (dark graphite + violet)
???   ????????? js/app.js           # Motion layer shared by product pages
???   ????????? js/landing.js       # Landing-only Three.js hero + GSAP scroll choreography
???   ????????? uploads/            # Resume + interview audio uploads
????????? templates/
    ????????? base.html           # Layout, nav, animated background, toasts
    ????????? index.html          # Landing page (3D hero, ticker, scroll animations)
    ????????? login.html          # Sign in
    ????????? register.html       # Create account
    ????????? candidate_dashboard.html
    ????????? recruiter_dashboard.html
    ????????? interview.html      # 3-level randomized interview + live HR round
    ????????? report.html         # Animated scorecard + question breakdown
    ????????? 404.html            # Styled not-found page
```

---

## ???? Quick Start (Windows)

Open a terminal in the project folder:

```powershell
# 1. Create a virtual environment (once)
py -m venv .venv

# 2. Activate it
.venv\Scripts\Activate.ps1
#    If PowerShell blocks activation, run instead:
#    .venv\Scripts\activate.bat

# 3. Install dependencies (once)
pip install -r requirements.txt

# 4. Run the app
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

## ???? Quick Start (macOS / Linux)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

> The first run creates `airecruit.db` automatically and seeds the question banks and a demo job. Existing databases are migrated in place (extra columns/tables are added, nothing is deleted).

---

## ???? Demo Accounts

| Role      | Email                     | Password |
|-----------|---------------------------|----------|
| Recruiter | `recruiter@airecruit.com` | `123456` |

For a candidate, register a new account from the **Get Started** button.

---

## ???? How to Use the App

### Candidate flow
1. Register ??? the dashboard opens.
2. Fill in your **profile** (skills, education, experience) and/or **upload a resume** (PDF/TXT) ??? the AI extracts fields automatically.
3. **Apply** to a job to get an AI match score, then **Take Interview**.
4. Complete the 3 levels, review your animated **report**, and check the question-by-question breakdown.

### Recruiter flow
1. Log in as the demo recruiter (or register a recruiter account).
2. **Post a job** with title, company, skills and description.
3. Watch the **ranked applicants table** ??? candidates are ordered by AI match score, with medals for the top 3.
4. Candidates who finish interviews get a final score that is the **average of the three rounds**, with the HR round blending 65% answer content + 10% audio quality + 25% emotional context.

---

## ??????? How the Interview Engine Works

Every attempt is **randomized** so no two interviews are identical:

- **Level 1 ??? MCQ:** 5 questions are randomly drawn from a bank of 15; the four options are shuffled per question.
- **Level 2 ??? Technical:** one question is randomly drawn from a bank of 10. Your text answer is scored by:
  - **60%** TF-IDF cosine similarity against the question's model answer
  - **40%** coverage of the key concepts extracted from that model answer
  - Short one-line answers are capped so they cannot score highly.
- **Level 3 ??? HR:** one question is randomly drawn from a bank of 10, each with its own topic keywords. Your answer is scored on **relevance** (question-specific + behavioral keywords), **structure** (STAR-style evidence + length) and **communication** (sentiment + fluency). The final HR score blends **65% answer content + 10% audio-signal quality + 25% emotional context** ??? an explainable readout of language tone (VADER sentiment + confidence cues) and camera engagement (face presence + expressiveness, sampled locally via the browser's `FaceDetector`).

The exact questions you were asked are recorded (with your answers and per-question scores) in the `interview_questions` table and shown on the report ??? a full audit trail.

### Voice recording & optional transcription
- The browser records your microphone with `MediaRecorder` while you speak (no SpeechRecognition dependency).
- The recording is **sampled** with the Web Audio API (RMS energy + silence coverage) and uploaded to `/api/audio-upload` ??? this yields the audio-quality portion of the HR score.
- **Automatic transcription (optional):** set an `OPENAI_API_KEY` and the recorded answer is transcribed via the OpenAI transcription API:

```powershell
$env:OPENAI_API_KEY = "your-api-key"
python app.py
```

- Without a key, the recorded audio is still kept and you can simply **type your answer** in the box that appears ??? the interview remains fully usable.

> ?????? **Camera/microphone access requires a secure context.** `http://127.0.0.1` works locally. For public deployment, serve over **HTTPS** or the browser will block `getUserMedia`.

---

## ?????? Configuration

Edit the top of `app.py`:

| Constant            | Default | Purpose                             |
|---------------------|---------|-------------------------------------|
| `MCQ_PER_INTERVIEW` | `5`     | Number of random MCQ questions per attempt |
| `DB`                | `airecruit.db` | SQLite database filename      |
| `MAX_CONTENT_LENGTH`| 12 MB   | Upload size limit (resumes + audio) |
| `OPENAI_API_KEY` (env)| ???    | Enables automatic speech transcription |

Gating: the aptitude round must score **??? 60%** to advance ??? fail it and the attempt ends with a growth plan. The technical round always advances to HR, and the attempt passes when the HR round scores **??? 60%**. **Final = average of the three rounds** ?? **HR = 65% content + 10% audio + 25% emotional context**.

---

## ???? Production Deployment

### Prerequisites
- Python 3.11+
- Reverse proxy (nginx recommended) with SSL certificates
- Valid domain name with HTTPS (required for camera/microphone access)

### Quick Start (Production)

```bash
# 1. Clone and setup
git clone <repo>
cd AIRecruit_Phase2_FINAL_VSCode

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate    # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env with your production values:
# - Generate SECRET_KEY: openssl rand -base64 32
# - Set FLASK_ENV=production
# - Add OPENAI_API_KEY if using AI features

# 5. Initialize database (run once)
python app.py

# 6. Run with Gunicorn
gunicorn -c gunicorn.conf.py app:app
```

### Nginx Reverse Proxy Configuration

```nginx
server {
    listen 80;
    server_name your-domain.com;
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    # Security headers
    add_header X-Frame-Options "SAMEORIGIN";
    add_header X-Content-Type-Options "nosniff";
    add_header X-XSS-Protection "1; mode=block";
    add_header Referrer-Policy "strict-origin-when-cross-origin";
    add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data: https:; connect-src 'self' https://api.openai.com;";

    client_max_body_size 12M;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 60s;
        proxy_send_timeout 60s;
    }

    # Static files
    location /static/ {
        alias /path/to/AIRecruit_Phase2_FINAL_VSCode/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

### Database Backup & Restore

```bash
# Create backup
python scripts/db_backup.py backup

# List backups
python scripts/db_backup.py list

# Restore from backup
python scripts/db_backup.py restore --input airecruit_backup_20260101_120000.db
```

### Systemd Service (Linux)

Create `/etc/systemd/system/airecruit.service`:

```ini
[Unit]
Description=AIRecruit - Intelligent Job Matching & Interview System
After=network.target

[Service]
Type=notify
User=www-data
Group=www-data
WorkingDirectory=/path/to/AIRecruit_Phase2_FINAL_VSCode
Environment=PATH=/path/to/AIRecruit_Phase2_FINAL_VSCode/.venv/bin
EnvironmentFile=/path/to/AIRecruit_Phase2_FINAL_VSCode/.env
ExecStart=/path/to/AIRecruit_Phase2_FINAL_VSCode/.venv/bin/gunicorn -c gunicorn.conf.py app:app
ExecReload=/bin/kill -s HUP $MAINPID
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now airecruit
sudo systemctl status airecruit
```

---

## ???? Troubleshooting

| Problem | Solution |
|---------|----------|
| `pip` not found / command not recognized | Use `py -m pip install -r requirements.txt` |
| Port 5000 already in use | Run `python app.py` in a different terminal, or change the port in the `if __name__ == "__main__"` block (`app.run(debug=True, port=5001)`) |
| Camera or mic doesn't start | You're on HTTP (not localhost) ??? use HTTPS in production; check browser site permissions; grant access in the address-bar padlock menu |
| "Audio recording is not supported" | Older browser ??? update Chrome/Edge/Firefox; the page falls back to a typed answer |
| Transcript stays empty | No `OPENAI_API_KEY` set ??? expected; type your answer in the revealed box instead |
| Question banks empty | Delete `airecruit.db` and restart once to reseed, or the app refuses to start the interview |
| `ModuleNotFoundError: openai` | `pip install openai` (included in `requirements.txt`) ??? only needed for transcription |
| MySQL-style SQL errors | This project uses SQLite only ??? no separate DB server required |

---

## ???? Privacy Notes

- All data stays in the local `airecruit.db`; no account data leaves your machine.
- Audio is stored under `static/uploads/interviews/` for replay/transcription. For production, move recordings to private object storage with authenticated access.
- The evaluator measures **explainable signals only**: language tone (sentiment + confidence cues from the answer text) and camera engagement (face presence + expressiveness, sampled locally in the browser). It deliberately does **not** classify personality, honesty, identity or emotional *state* ??? every component of the emotional-context score is reported on the scorecard so the basis for the number is always visible.
- If you choose to set `OPENAI_API_KEY`, recorded answers are sent to OpenAI for transcription only.

---

## ???? Roadmap Ideas

- More question banks (roles/difficulty levels) and adaptive difficulty
- Candidate comparison view for recruiters with export to CSV/PDF
- Email notifications and interview scheduling
- Deployment guide (Gunicorn + HTTPS + hosted SQLite/Postgres)