# ResumeAI

ResumeAI is a locally runnable resume-to-job analysis platform built to make resume relevance easier to inspect and improve. It combines a React dashboard with a modular FastAPI backend for document extraction, explainable text and skill comparisons, grounded improvement suggestions, account-isolated analysis history, and downloadable reports.

The default matching engine uses TF-IDF and cosine similarity. Optional local Sentence Transformers support adds semantic and weighted hybrid matching; scanned PDFs can be processed with Tesseract OCR. No paid API or external AI service is required.

> **Important:** Match scores describe textual similarity only. They are not hiring probabilities, qualification decisions, or guaranteed ATS scores. A skill not detected in a resume is not proof that the candidate does not have it. Suggested wording is a draft that candidates must verify.

## Table of contents

- [Project overview](#project-overview)
- [Live demo](#live-demo)
- [Technology stack](#technology-stack)
- [Architecture and data flow](#architecture-and-data-flow)
- [AI and NLP methodology](#ai-and-nlp-methodology)
  - [Document extraction and OCR](#document-extraction-and-ocr)
  - [Text preprocessing and keywords](#text-preprocessing-and-keywords)
  - [Matching modes and score formulas](#matching-modes-and-score-formulas)
  - [Skills and recommendations](#skills-and-recommendations)
  - [Human-labeled model evaluation](#human-labeled-model-evaluation)
- [Implemented features](#implemented-features)
- [Requirements and local setup](#requirements-and-local-setup)
- [Environment variables](#environment-variables)
- [Deployment](#deployment)
- [Accounts and authentication](#accounts-and-authentication)
- [Testing and production build](#testing-and-production-build)
- [Privacy, security, and limitations](#privacy-security-and-limitations)
- [Screenshots](#screenshots)

## Project overview

ResumeAI accepts a PDF or DOCX resume and a job description, extracts readable content, and returns a set of complementary diagnostics:

- TF-IDF, semantic, or hybrid resume-to-job textual similarity.
- Matched, missing, and additional skills, with required and preferred skills distinguished.
- Keyword and identifiable resume-section comparisons.
- Resume strengths and content-grounded improvement suggestions.
- Account-specific history and downloadable PDF analysis reports.

The application requires a user account. Run both services locally to keep browser-to-backend processing on your machine. In a hosted setup, the browser sends resume content to the backend you configure; deploy only to infrastructure you trust.

## Live demo

**Status: Not deployed.** No public demo URL is currently available. Add a verified demo link here if you deploy the application.

## Technology stack

| Category | Technologies |
|---|---|
| Frontend | React 18, JavaScript, Vite, Tailwind CSS |
| Visualizations and icons | Recharts, Lucide React |
| Backend and API | Python 3.11, FastAPI, Pydantic, REST, Uvicorn |
| Text analysis and matching | scikit-learn, NumPy, pandas, NLTK |
| Optional semantic matching | Sentence Transformers and a locally stored `all-MiniLM-L6-v2` model |
| Document processing | PyMuPDF, python-docx, Pillow, pytesseract, Tesseract OCR executable |
| Reports and persistence | ReportLab, SQLite |
| Authentication | Argon2id password hashing, signed JWT session cookies |
| Testing | pytest, HTTPX, Vitest, Testing Library |

## Architecture and data flow

### Main components

- `src/` — React application, matching-mode controls, analysis views, visualizations, and PDF download.
- `backend/main.py` — FastAPI application setup, CORS configuration, and local environment loading.
- `backend/auth.py` and `backend/routes/auth.py` — password-based account registration and login, JWT session cookies, logout revocation, and the current-user endpoint.
- `backend/routes/` — authenticated resume, analysis, history, report, and preference API routes.
- `backend/services/` — document parsing/OCR, job and skill analysis, text similarity, recommendations, and report generation.
- `backend/database.py` — SQLite connection, schema initialization, and additive migration logic.
- `backend/evaluation.py` and `backend/evaluate.py` — evaluation metrics over manually labeled datasets; these are separate from automated unit tests.

### Request flow

1. A user signs in; the backend sets an HttpOnly session cookie. The frontend does not receive or store the JWT value.
2. The user submits a PDF/DOCX resume, job description, and selected matching mode from the dashboard.
3. An authenticated API route validates the upload and parses its content in memory. Scanned PDFs may use OCR when native text is insufficient.
4. The analysis services preprocess the text, identify skills and keywords, calculate the selected similarity score, and produce explainable findings and grounded suggestions.
5. The backend returns the analysis and stores account-owned history in SQLite. The user can later retrieve their own history, download a report, or delete an analysis.

Resume file bytes are not retained after processing. Analysis records do retain candidate details and selected resume excerpts; see [Privacy, security, and limitations](#privacy-security-and-limitations).

## AI and NLP methodology

### Document extraction and OCR

PDFs are first read with PyMuPDF. OCR is attempted only if the entire PDF contains fewer than 40 characters of native text. PyMuPDF renders pages for `pytesseract`; readable PDFs do not invoke OCR. OCR is bounded to 20 pages and 25 megapixels per rendered page. DOCX extraction uses `python-docx` and is unchanged by the OCR path.

Uploads are limited to PDF/DOCX and 5 MB. Results and generated reports identify native-text versus OCR extraction and the number of OCR pages.

### Text preprocessing and keywords

Text preprocessing lowercases content, removes URLs and unsupported punctuation, and preserves technical tokens such as `C++`, `C#`, and `Node.js`. The TF-IDF vectorizer uses unigrams and bigrams, sublinear term frequency, up to 8,000 features, scikit-learn's smoothed inverse document frequency, and L2-normalized vectors.

Keyword relevance is reported separately from the overall score. It uses TF-IDF-based analysis of job-description terms; it is not a hiring prediction.

### Matching modes and score formulas

The user can choose **TF-IDF**, **Semantic**, or **Hybrid** matching. TF-IDF is the default and requires no model download.

Cosine similarity is:

```text
cosine(a, b) = dot(a, b) / (||a||₂ × ||b||₂)
```

Scores are calculated as follows:

- **TF-IDF:** `round(100 × clamp(cosine(tfidf_resume, tfidf_job), 0, 1))`
- **Semantic:** the local sentence-embedding vectors are L2-normalized; `round(100 × clamp(cosine(embedding_resume, embedding_job), 0, 1))`
- **Hybrid:** `round(w_tfidf × tfidf_score + w_semantic × semantic_score)`. The configured weights are normalized to sum to 1 before use.
- **Fallback:** if the semantic model cannot load or inference fails, the selected score falls back to TF-IDF. Semantic and hybrid components are shown as unavailable, with the fallback reason.

Semantic and hybrid modes use Sentence Transformers with a locally stored `all-MiniLM-L6-v2` model. The model is loaded from disk with local-only inference; the application does not download it during analysis. Embedding similarity can miss domain-specific meaning, context, or negation, and does not guarantee hiring relevance.

Section-level bars independently compare each identifiable resume section to the job description using TF-IDF. They are diagnostic values and do not sum to the overall score.

Required-skill coverage is calculated separately:

```text
100 × matched explicit required skills
    / explicit required skills found in the job description
```

The result is rounded to an integer. When the job description has no explicit required skills, coverage is not shown as zero.

### Skills and recommendations

The editable skill taxonomy uses bounded phrase/alias matching to reduce substring false positives. Examples include PostgreSQL/Postgres, Kubernetes/K8s, AWS/Amazon Web Services, and NLP/Natural Language Processing. Job-description wording is used to classify detected skills as required, preferred, or unclear.

Skill recognition is limited to the taxonomy. A skill not found in the resume is reported as not mentioned/detected, not proof that a candidate lacks it.

Improvement suggestions are based on extracted resume content and job requirements. Draft wording is clearly a suggestion requiring candidate verification; ResumeAI does not establish unprovided experience, achievements, skills, certifications, or metrics as facts.

### Human-labeled model evaluation

Automated unit tests verify code behavior. They are **not** model-performance evaluation, and this repository does not claim model accuracy or provide fabricated benchmark results.

To evaluate skill detection or relevance ranking, prepare a JSONL dataset with manually reviewed labels, one JSON object per resume/job pair:

```json
{"query_id":"backend-role","resume_id":"candidate-001","resume_text":"Skills\nPython\nExperience\nBuilt Python services.","job_description":"Required: Python and REST APIs. Build reliable services and collaborate with teams.","relevant_skills":["Python"],"relevance_rating":3}
```

Each record must include:

- `job_description` with at least 50 characters.
- `relevant_skills`: manually verified canonical taxonomy labels genuinely evidenced in that resume and relevant to that job.
- Either `resume_text`, or `resume_id` that resolves through a separate local JSON object mapping IDs to text.
- Optional `query_id` and integer `relevance_rating` from 0 (not relevant) to 4 (highly relevant). Ranking metrics require at least two resumes per query group, valid ratings, and at least one relevant item.

Run the evaluation from the repository root:

```powershell
cd backend
python evaluate.py .\evaluation.jsonl --output .\evaluation-report.json
```

For ID-only JSONL records:

```powershell
python evaluate.py .\evaluation.jsonl --resume-texts .\local-resume-texts.json --output .\evaluation-report.json
```

The report includes the dataset SHA-256, micro-averaged skill precision/recall/F1, and MRR/NDCG only when valid grouped relevance labels exist. MRR treats ratings above 0 as relevant; NDCG uses graded labels. Accuracy is deliberately omitted because this workflow is not a validated binary classification task. Do not put real candidate data in public fixtures or reports.

## Implemented features

- PDF/DOCX upload validation (5 MB), in-memory parsing, native PDF text extraction, optional OCR, and extraction-method reporting.
- Selectable TF-IDF, local semantic, or weighted hybrid scoring, with explicit TF-IDF fallback if the optional model is unavailable.
- Required/preferred/unclear skill classification, synonyms, matched/missing/additional skills, and separate required-skill coverage.
- Score-component comparison, section-level relevance diagnostics, matched/missing keywords, resume breakdown, strengths, and content-grounded improvement suggestions.
- SQLite analysis history and preferences, individual history deletion, and downloadable PDF reports with matching details.
- Argon2id account registration, login/logout, HttpOnly JWT sessions, profile display, session expiry/revocation, and owner-isolated analysis/report/history/preferences.
- Responsive interface, local REST API, and OpenAPI documentation.

## Requirements and local setup

- Python 3.10+ (tested with Python 3.11)
- Node.js 20+ and npm
- Windows, macOS, or Linux
- Optional for scanned PDFs: Tesseract OCR system executable
- Optional for semantic/hybrid matching: `sentence-transformers` and a model directory downloaded on this machine

No paid API or third-party account is required. The baseline works without Tesseract or Sentence Transformers. Configure a private JWT signing secret before starting the API.

### Start the backend

From the project root, open PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
$secret = python -c "import secrets; print(secrets.token_urlsafe(48))"
(Get-Content .env) -replace '^JWT_SECRET_KEY=.*$', "JWT_SECRET_KEY=$secret" | Set-Content -Encoding ascii .env
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

If PowerShell script activation is disabled, use `.\.venv\Scripts\python.exe` instead of `python`.

The generated signing key is private to this local installation: do not commit or share `backend/.env`. `RESUMEAI_COOKIE_SECURE=false` is for local HTTP development only (it is set in `backend/.env.example`); set it to `true` behind HTTPS in production. The code defaults to secure cookies if the setting is omitted.

The API is at <http://localhost:8000>, interactive docs at <http://localhost:8000/docs>, and health check at <http://localhost:8000/api/health>.

### Start the frontend

In a second terminal at the project root:

```powershell
npm.cmd install
npm.cmd run dev
```

Open <http://localhost:5173>. During local development, the frontend sends `/api` requests through Vite's same-origin proxy so the browser accepts the HttpOnly authentication cookie. The proxy targets `http://127.0.0.1:8000` by default. If the backend runs on another port, set `RESUMEAI_API_PROXY_TARGET` in the root `.env` file (for example `http://127.0.0.1:8001`) and restart Vite. For production builds, set `VITE_API_URL` to the public backend origin; it is a URL, not a secret.

### Configure OCR (optional)

The Python package `pytesseract` does not install the Tesseract executable. Install Tesseract separately:

- **Windows:** install Tesseract OCR using the UB Mannheim Windows distribution. The usual executable path is `C:\Program Files\Tesseract-OCR\tesseract.exe`. If it is not on `PATH`, set `TESSERACT_CMD` in `backend/.env` to that full path.
- **macOS:** `brew install tesseract`
- **Debian/Ubuntu:** `sudo apt install tesseract-ocr`

Set `RESUMEAI_OCR_LANGUAGE` to an installed Tesseract language code (default `eng`). If Tesseract is missing or OCR cannot read a scan, the API returns a clear error rather than saving an empty analysis.

### Configure semantic matching (optional)

From `backend` with its virtual environment active:

```powershell
python -m pip install -r requirements-semantic.txt
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2').save('models/all-MiniLM-L6-v2')"
```

The model download happens once during setup and requires internet access. Set `RESUMEAI_SEMANTIC_MODEL` in `backend/.env` to the saved model directory, for example `C:\path\to\backend\models\all-MiniLM-L6-v2`, then restart the API. No model is downloaded during analysis. If the optional package/model is missing or local inference fails, semantic and hybrid requests automatically use TF-IDF; the result shows the requested and actual modes and the fallback reason.

Set hybrid weights in `backend/.env`:

```dotenv
RESUMEAI_HYBRID_TFIDF_WEIGHT=0.7
RESUMEAI_HYBRID_SEMANTIC_WEIGHT=0.3
```

Weights must be finite, non-negative, and have a positive sum; they are normalized by the backend. Restart the API after changing `.env`.

## Environment variables

| Variable | Component | Purpose | Example / default |
|---|---|---|---|
| `RESUMEAI_API_PROXY_TARGET` | Local Vite server | Backend origin targeted by the same-origin `/api` development proxy | `http://127.0.0.1:8000` |
| `VITE_API_URL` | Production frontend build | Public backend API origin; embedded in built frontend assets | Set by deployment |
| `CORS_ORIGINS` | Backend | Comma-separated exact browser origins allowed to call the API with credentials | `http://localhost:5173` |
| `JWT_SECRET_KEY` | Backend | Private JWT signing key; use at least 32 random bytes | Generated secret; required |
| `JWT_EXPIRE_MINUTES` | Backend | Session lifetime, 1–1440 minutes | `30` |
| `RESUMEAI_COOKIE_SECURE` | Backend | Send session cookie only over HTTPS | `false` locally; `true` in production |
| `RESUMEAI_DATA_DIR` | Backend | Directory for SQLite persistent data | `./data` locally |
| `RESUMEAI_MATCH_MODE` | Backend | Default matching mode | `tfidf` |
| `RESUMEAI_SEMANTIC_MODEL` | Backend | Path to an already downloaded local model | Empty (TF-IDF baseline) |
| `RESUMEAI_HYBRID_TFIDF_WEIGHT` | Backend | TF-IDF component weight for hybrid mode | `0.5` |
| `RESUMEAI_HYBRID_SEMANTIC_WEIGHT` | Backend | Semantic component weight for hybrid mode | `0.5` |
| `RESUMEAI_OCR_LANGUAGE` | Backend | Installed Tesseract language code | `eng` |
| `TESSERACT_CMD` | Backend | Optional path to Tesseract executable | Empty (use `PATH`) |
| `PORT` | Backend host | Port supplied by the deployment platform; read by the Docker start command | `8000` locally |

Never put JWT secrets, passwords, or other credentials in `VITE_*` variables: Vite embeds those values in public JavaScript bundles. `backend/.env.example` contains placeholders only. Copy it to an ignored `backend/.env` for local secrets.

## Deployment

### Netlify frontend

1. Create a Netlify site from the project repository. Set the **base directory** to the repository root, build command to `npm run build`, and publish directory to `dist`.
2. Set `VITE_API_URL` to the HTTPS origin of the deployed FastAPI API (for example `https://api.example.com`), then trigger a new deploy. It is a public URL, not a secret.
3. Assign the frontend a custom domain such as `app.example.com`.

### Render FastAPI backend (Docker)

1. Create a Render **Web Service** using Docker. Set its **root directory** to `backend` so Render builds `backend/Dockerfile` with the backend directory as context. The image installs Tesseract and starts Uvicorn on `0.0.0.0:$PORT` (default 8000).
2. Add a persistent disk mounted at `/var/data`; set `RESUMEAI_DATA_DIR=/var/data`. SQLite must live on persistent storage, not the ephemeral container filesystem. Keep this as a single backend instance; SQLite on a mounted local disk is not a shared multi-instance database.
3. Configure backend environment variables in the hosting dashboard (not source control): `JWT_SECRET_KEY` (fresh random secret), `CORS_ORIGINS=https://app.example.com`, `RESUMEAI_COOKIE_SECURE=true`, `RESUMEAI_DATA_DIR=/var/data`, and `JWT_EXPIRE_MINUTES=30`. Set the remaining optional values as needed. Ensure the database directory is writable by the service.
4. Assign the API a custom domain such as `api.example.com` and configure DNS/TLS using the provider's instructions. In Netlify, set `VITE_API_URL=https://api.example.com` and redeploy.
5. The frontend and API should use HTTPS and custom domains under the same registrable domain (for example `app.example.com` and `api.example.com`). The session cookie uses `SameSite=Strict`; the default `*.netlify.app` and `*.onrender.com` domains are cross-site and are not an appropriate cookie-auth deployment pair.
6. Back up the mounted SQLite database. Restrict CORS to the exact production frontend origin; never use `*`. Do not enable multiple backend instances with this SQLite design.

The Docker image includes the Tesseract executable. For semantic/hybrid matching, build a custom image that additionally installs `requirements-semantic.txt`, provide persistent model storage, download the model into that mounted storage during setup, and set `RESUMEAI_SEMANTIC_MODEL` to its path. Do not rely on an ephemeral container filesystem for the model. TF-IDF remains available without the optional model. Model download requires internet during setup; inference uses local files.

For other Python hosting platforms, use `backend/Dockerfile` or install `backend/requirements.txt`, bind Uvicorn to `0.0.0.0:$PORT`, configure the same environment variables, install Tesseract if OCR is required, and attach durable writable storage for `RESUMEAI_DATA_DIR`.

## Accounts and authentication

- Sign up with a name, valid email address, and password of at least 12 characters. Passwords are hashed with Argon2id; plaintext passwords are never stored.
- Login and signup establish a signed JWT session in an `HttpOnly`, `SameSite=Strict` cookie scoped to `/api`. The frontend never stores or receives the JWT value. Sessions expire after 30 minutes by default (`JWT_EXPIRE_MINUTES`, maximum 24 hours); API requests reject expired or revoked sessions.
- Logout revokes the active token in SQLite and clears the cookie. Expired or revoked sessions return the UI to login with a notice; explicit logout returns to the public landing page.
- All resume parsing, analysis, history, report, and preference endpoints require authentication. Every analysis read, report download, and delete is filtered by the authenticated account ID. Cross-account IDs return 404. Preferences are stored per account.
- The database initializes additive migrations on startup. Existing analysis rows are retained with a null owner, remain inaccessible to new accounts, and are not automatically assigned to any user. Existing singleton preferences are preserved but are not exposed as account preferences.
- Configure `JWT_SECRET_KEY` with a randomly generated value of at least 32 bytes. Keep it secret and stable between restarts; changing it invalidates current sessions. Keep `CORS_ORIGINS` restricted to trusted frontend origins.

Authentication endpoints: `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, and `GET /api/auth/me`. FastAPI docs are available at <http://localhost:8000/docs>.

## Testing and production build

From the repository root, run backend tests:

```powershell
cd backend
python -m pip install -r requirements-dev.txt
python -m pytest
```

From the repository root, run frontend tests and build:

```powershell
npm.cmd test
npm.cmd run build
```

Backend tests cover account registration/password hashing, successful and invalid login, duplicate email, protected APIs, token expiry/logout revocation, rejected browser origins, legacy-schema migration, cross-account analysis/report/delete/preferences isolation, native PDF extraction, DOCX/API analysis, OCR invocation and missing-binary handling, an image-only PDF (the real Tesseract test runs when Tesseract is installed), semantic model loading/fallback/scoring, hybrid weights, skill aliases, evaluation metrics, report contents, and history behavior. Frontend tests cover signup/login gating, authenticated analysis rendering, profile/preferences, and logout.

These automated tests establish tested application behavior for their cases; they do **not** establish model accuracy, hiring outcomes, or performance on an independently labeled dataset. Use the [human-labeled evaluation workflow](#human-labeled-model-evaluation) for reproducible model evaluation when suitable labels are available.

## Privacy, security, and limitations

- Resume bytes and extracted text are processed in memory and not retained. SQLite stores account records and Argon2 password hashes, plus candidate details, scores, recommendations, and resume section excerpts for account-isolated history/reports. Delete analyses in the app or remove `backend/data/resumeai.sqlite3` while the server is stopped.
- Local use keeps resume content on the machine running the backend. When hosted, the browser sends it to the configured backend; protect that service and its storage accordingly.
- OCR requires a separately installed Tesseract executable and suitable language data. OCR accuracy depends on scan quality; handwritten resumes are not supported.
- Semantic matching requires a separately installed optional package and local model weights. A small embedding model can still produce misleading similarity for domain-specific or negated statements.
- Skill detection uses a finite editable taxonomy. Section/recommendation logic uses recognizable headings and heuristic patterns.
- There is no email verification, password reset, MFA, rate limiting, or cloud sync. SQLite is intended for a trusted, single local deployment; before public exposure, add rate limiting/abuse monitoring, HTTPS, secret management, backups, and appropriate operational controls. There is no hiring/ATS guarantee.
- Production deployment requires HTTPS, a private signing key, exact CORS origins, secure cookies, durable writable storage for SQLite, backups, and a single backend instance. Hosted semantic matching also requires persistent local model files.

## Screenshots

The landing page capture is included below. The root-level login, dashboard, and history captures contain account or candidate details and are excluded from Git; do not publish them as-is.

| View | Screenshot |
|---|---|
| Landing page | ![ResumeAI landing page](screenshots/landing-page.png) |
| Dashboard | Add a sanitized capture as `screenshots/dashboard.png` |
| Analysis results | Add a sanitized capture as `screenshots/analysis-results.png` |
| History and profile | Add a sanitized capture as `screenshots/history.png` |

Only add genuine screenshots after removing or redacting account emails, candidate names, resume content, and other personal data.
