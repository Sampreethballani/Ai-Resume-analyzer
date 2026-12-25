# Lecture 7 — Your Function, Live on a URL

## Current status

- The FastAPI backend is deployed on Render: https://ai-resume-analyzer-wx0c.onrender.com
- The analysis endpoint is POST /api/analyze_resume.
- Render runs the root app with uvicorn main:app --host 0.0.0.0 --port $PORT.
- analyzer.py reads GROQ_API_KEY from the environment. The key is stored in Render's environment settings and is not in this repository.
- The Gradio client is in frontend/app.py. Its default API_URL points to the deployed Render endpoint.
- Live checks passed: Swagger /docs loaded; a valid request returned HTTP 200 with an AI analysis; a request missing job_description returned HTTP 422.
- The local Gradio page opened at http://127.0.0.1:7860 and displayed both input fields.
- A synthetic resume and job description produced an analysis with matched skills, missing skills, a match score, and resume suggestions.
- .env is ignored by Git and is not tracked.

## Run the Gradio frontend locally

In PowerShell, from the project folder:

```powershell
python -m pip install -r .\frontend\requirements.txt
python .\frontend\app.py
```

The frontend already defaults to the Render endpoint. The optional override is:

```powershell
$env:API_URL = "https://ai-resume-analyzer-wx0c.onrender.com/api/analyze_resume"
```

Use synthetic resume and job-description text for the first request. The UI displays the backend's Result response. API_URL is a URL; never put the Groq key in the frontend.

## Render configuration

- Service type: Web Service
- Repository: Sampreethballani/Ai-Resume-analyzer
- Branch: main
- Runtime: Python
- Root directory: repository root (leave the optional field blank)
- Build command: pip install -r requirements.txt
- Start command: uvicorn main:app --host 0.0.0.0 --port $PORT
- Environment variable: GROQ_API_KEY (secret value stored in Render)
- Plan: Free

A free Render service can spin down while idle, so the first request after inactivity can take around a minute to wake up.

## Errors and what they taught us

| Error or issue | Cause and resolution |
| --- | --- |
| Root requirements file was empty | Added FastAPI, Pydantic, Requests, python-dotenv, and Uvicorn so a clean environment can install backend dependencies. |
| pydantic appeared twice in requirements | Removed the duplicate entry. |
| PowerShell could not print a Unicode character from a successful AI response | The request succeeded; the terminal encoding could not display one character. Printed an ASCII-safe excerpt to verify it. |
| py_compile could not create __pycache__ | The folder had a permission issue. Checked Python syntax with ast.parse instead. |
| Shell Git staging could not create .git/index.lock | The project Git metadata denied shell writes. Published the authorized final updates through GitHub's editor. |
| Vercel did not create a production deployment | Switched to Render, which detected and deployed the Python service from GitHub. |
| A Groq key was exposed during setup | Revoked it and replaced it. The replacement is held only in Render's environment settings. |

## Request flow

Gradio collects the resume and job-description text and sends a JSON POST request to Render. FastAPI and Pydantic validate both strings. FastAPI calls analyzer.py, which sends the prompt to Groq using the environment key. FastAPI returns the generated analysis in Result, and Gradio displays it.

## Completion status

Lecture 7 is complete: the backend is deployed, the public API passed valid and invalid request checks, and the local Gradio app returned an analysis through the deployed backend. The Gradio interface runs locally; the backend has the public URL.
