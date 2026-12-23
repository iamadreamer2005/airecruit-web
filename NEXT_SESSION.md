# NEXT SESSION ??? Recommended Work

Start here, then read `migrate.txt` (full handoff) and `DESIGN.md` (design system) before
touching code.

## ?????? PROJECT MANDATE (owner's instruction ??? treat as the #1 requirement)

> **This is NOT a demo project anymore. It must become a real, working, production-ready
> project.** Treat every item in the backlog below as REQUIRED work, not nice-to-haves.
> The bar is: an authenticated, secure, deployable app that real candidates and
> recruiters could use ??? not a portfolio piece.

Acceptance for "working project" (target for this roadmap):
- Runs from a documented, reproducible setup (pinned deps already done).
- Secure by default: no hardcoded secrets, no debug mode, CSRF + hardened session
  cookies + rate limiting, safe file handling.
- Candidate/recruiter data is private: audio + resumes are NOT publicly served.
- Tests exist and pass for scoring, routes, and migrations.
- The full candidate ??? apply ??? interview ??? report loop and the recruiter loop work
  end-to-end with zero errors and sensible UX (empty/loading/error states).
- Docs (README, landing copy) match behavior exactly.

## First: verify the current state (agent couldn't run anything)

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests   # tests/test_scoring.py, new, unverified
.venv\Scripts\python.exe app.py                          # must be python app.py (seeds DB)
```
If any test fails, fix it first. Then walk the checklist in `migrate.txt` ??13.

## Finished this session (do not redo)

- MCQ answer-letter shuffle bug fixed (local pool + AI path)
- `recommend_courses` KeyError fixed ?? `candidates.resume` old-DB migration fixed
- `ROUND_LABELS` capitalization ?? register role/field validation
- Radio inputs keyboard-focusable + focus ring ?? mobile nav wrap
- 404 handler + styled `templates/404.html`
- Stale copy fixed (README 40/35/25, landing "Weighted 40 ?? 35 ?? 25")
- `requirements.txt` pinned to verified versions
- Emotional context in HR (65/10/25) + honest privacy copy
- Technical???HR gate removed (aptitude gate + HR pass/fail remain)

## Required roadmap (in order ??? all mandatory per the mandate)

1. **Tests that prove it works** ??? expand `tests/` beyond scoring: DB migration on a
   stubbed old schema, route smoke tests (Flask test client), HR formula edge cases.
   All must pass before anything else is declared done.
2. **Auth & session hardening** ??? random `SECRET_KEY` from env var, `debug=False` in
   production, `SESSION_COOKIE_HTTPONLY/SECURE/SAMESITE='Lax'`, CSRF protection on all
   POST forms, login/register rate limiting. Remove the hardcoded demo secret entirely.
3. **Privacy & file handling** ??? move `static/uploads/interviews/` (and resumes) outside
   the public static folder; serve through a guarded route or private storage.
   Enforce size/type/mime checks on `/resume` and `/api/audio-upload`; reject
   over-limit audio explicitly instead of the global 12 MB cap.
4. **Deployment readiness** ??? documented run for production (HTTPS required for
   getUserMedia), WSGI/gunicorn notes, env-var config, DB backup/export script.
5. **FaceDetector fallback** ??? Chromium-only today; provide a local fallback signal
   (or clearly degrade) so Firefox/Safari candidates aren't scored inconsistently.
6. **Browser-level test of the HR round** ??? MediaRecorder + FaceDetector + upload is
   the least-tested, most fragile area; must be verified manually in Chrome.
7. **Copy-drift discipline** ??? README/landing/FAQ must match behavior; update together
   on every change (they drifted twice already).
8. **Polish UX gaps found while hardening** ??? form error states inline, password
   confirmation/strength, email normalization edge cases, table empty states.

## Rules to keep

- Keep class names / element IDs stable ??? JS hooks into them (see migrate.txt ??8).
- Every score stays explainable and visible on the report.
- No emojis in UI markup (inline SVGs) ?? one accent color ?? no glassmorphism/
  gradient text/neon ??? per `.agents/skills/` and `DESIGN.md`.
- On behavior changes, update README + landing FAQ + interview/report notes together.