# Lecture 7 — Your Function, Live on a URL

## Current status

- FastAPI backend files are in the repository root: `main.py` exposes `app`.
- Resume analysis endpoint: `POST /api/analyze_resume`.
- Groq credentials are read from the `GROQ_API_KEY` environment variable by `analyzer.py`.
- Gradio client is in `frontend/app.py`. It reads the backend endpoint from `API_URL`.
- Backend requirements are listed in the root `requirements.txt`; Gradio requirements are in `frontend/requirements.txt`.
- `.env` is ignored by Git and is not tracked.
- Local checks passed: Swagger `/docs` loaded with HTTP 200; a valid request returned HTTP 200 with an LLM response; a request missing a required field returned HTTP 422; the Gradio client function successfully called the local backend.
- The public Vercel deployment and the public-URL request have not been verified yet.

## Run the Gradio frontend locally

In PowerShell, from the project folder:

```powershell
$env:API_URL = "https://YOUR-VERCEL-DOMAIN/api/analyze_resume"
python -m pip install -r .\frontend\requirements.txt
python .\frontend\app.py
```

Use a synthetic sample resume and job description for the first request. The UI should show the backend's `Result` response. `API_URL` is only a URL; never put the Groq key in the frontend.

## Finish the Vercel deployment

1. Revoke the previously exposed Groq key and create a replacement. Update the local `.env` yourself; do not paste the key into chat or commit it.
2. In Vercel, import the GitHub repository and keep the project root at the repository root, where `main.py` and `requirements.txt` are located.
3. Add `GROQ_API_KEY` to Vercel's Production and Preview environments using the replacement key, then deploy.
4. Open `https://YOUR-VERCEL-DOMAIN/docs` and verify the API documentation loads.
5. Send a valid JSON request to `https://YOUR-VERCEL-DOMAIN/api/analyze_resume`, then repeat without one required field and confirm HTTP 422.
6. Set the local `API_URL` to the deployed endpoint and exercise the Gradio UI with synthetic inputs.

## Errors and what they taught us

| Error or issue | Cause and resolution |
| --- | --- |
| Root requirements file was empty | Added FastAPI, Pydantic, Requests, python-dotenv, and Uvicorn so the backend can be installed in a clean environment. |
| `pydantic` appeared twice in requirements | Removed the duplicate entry. |
| PowerShell displayed a Unicode `UnicodeEncodeError` while printing a successful response | The HTTP request succeeded; the terminal's Windows encoding could not display one character. This was an output-display problem, not an API failure. |
| A temporary local server process stopped | Restarted Uvicorn in a persistent terminal before continuing the checks. |
| `py_compile` could not create `__pycache__` | The folder had a permission issue. Python source syntax was checked with `ast.parse` instead. |
| Shell Git staging could not create `.git/index.lock` | The project Git metadata did not allow the shell process to write. Staging is being done through Cursor Source Control. |

## Request flow

Gradio collects resume and job-description text, sends a JSON POST request to FastAPI, Pydantic validates the two strings, FastAPI calls `analyzer.py`, and that function sends the prompt to Groq. FastAPI returns the generated analysis as `Result`, and Gradio displays it.

## Completion boundary

Local backend and Gradio-client checks are done. The assignment is not fully complete until Vercel has deployed successfully, the live URL and live POST have been verified, the Gradio UI has been exercised against that URL, and the final commit has been pushed to GitHub.
