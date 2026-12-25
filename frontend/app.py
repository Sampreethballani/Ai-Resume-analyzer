import os

import gradio as gr
import requests

API_URL = os.environ.get(
    "API_URL",
    "https://ai-resume-analyzer-wx0c.onrender.com/api/analyze_resume",
)
API_BASE_URL = API_URL.split("/api/", 1)[0].rstrip("/")
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_PUBLISHABLE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")


def _response_message(response: requests.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:300] or f"HTTP {response.status_code}"
    if isinstance(body, dict):
        return str(
            body.get("msg")
            or body.get("message")
            or body.get("error_description")
            or body.get("detail")
            or body.get("error")
            or f"HTTP {response.status_code}"
        )
    return f"HTTP {response.status_code}"


def _supabase_auth(path: str, payload: dict) -> dict:
    if not SUPABASE_URL or not SUPABASE_PUBLISHABLE_KEY:
        raise ValueError(
            "Set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY for the Gradio app first."
        )
    response = requests.post(
        f"{SUPABASE_URL}/auth/v1/{path}",
        headers={
            "apikey": SUPABASE_PUBLISHABLE_KEY,
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=20,
    )
    if not response.ok:
        raise ValueError(_response_message(response))
    return response.json()


def _backend_request(path: str, token: str | None, method: str = "GET", payload=None):
    if not API_BASE_URL:
        raise ValueError("API_URL is not configured.")
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = requests.request(
        method,
        f"{API_BASE_URL}/api/{path.lstrip('/')}",
        headers=headers,
        json=payload,
        timeout=120 if path.strip("/") == "analyze_resume" else 30,
    )
    if not response.ok:
        raise ValueError(f"Backend returned HTTP {response.status_code}: {_response_message(response)}")
    if response.status_code == 204:
        return None
    return response.json()


def sign_up(username: str, email: str, password: str):
    if not username or not username.strip():
        return None, "Enter a username."
    if not email or not email.strip() or not password:
        return None, "Enter your email and password."
    try:
        body = _supabase_auth(
            "signup",
            {
                "email": email.strip(),
                "password": password,
                "data": {"username": username.strip()},
            },
        )
        session = body.get("session") or body
        token = session.get("access_token") if isinstance(session, dict) else None
        if token:
            return token, "Account created and signed in. Your records will be tied to this account."
        return None, "Account created. Check your email if confirmation is enabled, then sign in."
    except (requests.RequestException, ValueError) as exc:
        return None, f"Could not create the account: {exc}"


def sign_in(email: str, password: str):
    if not email or not password:
        return None, "Enter your email and password."
    try:
        body = _supabase_auth(
            "token?grant_type=password",
            {"email": email.strip(), "password": password},
        )
        token = body.get("access_token")
        if not token:
            return None, "Supabase did not return a sign-in session."
        return token, "Signed in. Refresh your saved records to load them."
    except (requests.RequestException, ValueError) as exc:
        return None, f"Could not sign in: {exc}"


def sign_out(token: str | None):
    if token and SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY:
        try:
            requests.post(
                f"{SUPABASE_URL}/auth/v1/logout?scope=local",
                headers={
                    "apikey": SUPABASE_PUBLISHABLE_KEY,
                    "Authorization": f"Bearer {token}",
                },
                timeout=15,
            )
        except requests.RequestException:
            pass
    return None, "Signed out."


def _choices(rows: list, label_key: str):
    return [
        (f"{row[label_key]} · {row['created_at'][:10]}", row["id"])
        for row in rows
        if row.get("id") and row.get(label_key)
    ]


def _dropdown(choices=None, value=None):
    return gr.Dropdown(choices=choices or [], value=value)


def refresh_saved_records(token: str | None):
    if not token:
        return _dropdown(), _dropdown(), "Sign in first to load your records."
    try:
        resumes = _backend_request("resumes", token)
        jobs = _backend_request("job_descriptions", token)
        analyses = _backend_request("analyses", token)
        resume_choices = _choices(resumes, "resume_name")
        job_choices = _choices(jobs, "title")
        if analyses:
            history = "\n\n".join(
                f"### {row['created_at']}\n{row['analysis_result']}"
                for row in analyses
            )
        else:
            history = "No analyses saved yet."
        return _dropdown(resume_choices), _dropdown(job_choices), history
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        return _dropdown(), _dropdown(), f"Could not load saved records: {exc}"


def save_resume(token: str | None, name: str, resume_text: str, skills_text: str):
    if not token:
        return "Sign in first.", _dropdown()
    if not name or not name.strip() or not resume_text or not resume_text.strip():
        return "Enter a resume name and resume text.", _dropdown()
    skills = [item.strip() for item in (skills_text or "").split(",") if item.strip()]
    try:
        row = _backend_request(
            "resumes",
            token,
            method="POST",
            payload={
                "resume_name": name.strip(),
                "resume_text": resume_text.strip(),
                "skills": skills,
            },
        )
        choices = _choices(_backend_request("resumes", token), "resume_name")
        return f"Saved resume: {row['resume_name']}", _dropdown(choices, row["id"])
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        return f"Could not save the resume: {exc}", _dropdown()


def save_job_description(token: str | None, title: str, description: str):
    if not token:
        return "Sign in first.", _dropdown()
    if not title or not title.strip() or not description or not description.strip():
        return "Enter a job title and description.", _dropdown()
    try:
        row = _backend_request(
            "job_descriptions",
            token,
            method="POST",
            payload={"title": title.strip(), "description": description.strip()},
        )
        choices = _choices(_backend_request("job_descriptions", token), "title")
        return f"Saved job description: {row['title']}", _dropdown(choices, row["id"])
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        return f"Could not save the job description: {exc}", _dropdown()


def analyze_saved_records(token: str | None, resume_id: str | None, job_description_id: str | None):
    if not token:
        return "Sign in first."
    if not resume_id or not job_description_id:
        return "Choose a saved resume and job description."
    try:
        result = _backend_request(
            "analyze_resume",
            token,
            method="POST",
            payload={
                "resume_id": resume_id,
                "job_description_id": job_description_id,
            },
        )
        return result.get("Result", "The backend did not return an analysis.")
    except (requests.RequestException, ValueError, AttributeError) as exc:
        return f"Could not analyze these records: {exc}"


with gr.Blocks(title="AI Resume & Job Description Analyzer") as demo:
    session_token = gr.State(None)
    gr.Markdown("# AI Resume & Job Description Analyzer")
    gr.Markdown("Create an account, save resumes and job descriptions, then compare any saved pair.")

    with gr.Tab("Account"):
        username = gr.Textbox(label="Username (for new accounts)")
        email = gr.Textbox(label="Email")
        password = gr.Textbox(label="Password", type="password")
        with gr.Row():
            signup_button = gr.Button("Create account", variant="secondary")
            signin_button = gr.Button("Sign in", variant="primary")
            signout_button = gr.Button("Sign out")
        auth_status = gr.Markdown()

    with gr.Tab("Resumes"):
        resume_name = gr.Textbox(label="Resume name", placeholder="e.g. Backend Developer Resume")
        resume_text = gr.Textbox(label="Resume text", lines=12)
        skills_text = gr.Textbox(label="Skills, separated by commas", placeholder="Python, FastAPI, SQL")
        save_resume_button = gr.Button("Save resume", variant="primary")
        resume_status = gr.Markdown()

    with gr.Tab("Job descriptions"):
        job_title = gr.Textbox(label="Job title", placeholder="e.g. Python Backend Engineer")
        job_description_text = gr.Textbox(label="Job description", lines=12)
        save_job_button = gr.Button("Save job description", variant="primary")
        job_status = gr.Markdown()

    with gr.Tab("Analyze and history"):
        with gr.Row():
            resume_picker = gr.Dropdown(label="Saved resume", choices=[])
            job_picker = gr.Dropdown(label="Saved job description", choices=[])
        with gr.Row():
            refresh_button = gr.Button("Refresh saved records")
            analyze_button = gr.Button("Analyze selected pair", variant="primary")
        analysis_output = gr.Markdown()
        gr.Markdown("## Your recent analyses")
        history_output = gr.Markdown("Sign in and refresh to load your history.")

    signup_button.click(
        sign_up,
        inputs=[username, email, password],
        outputs=[session_token, auth_status],
    ).then(
        refresh_saved_records,
        inputs=[session_token],
        outputs=[resume_picker, job_picker, history_output],
    )
    signin_button.click(
        sign_in,
        inputs=[email, password],
        outputs=[session_token, auth_status],
    ).then(
        refresh_saved_records,
        inputs=[session_token],
        outputs=[resume_picker, job_picker, history_output],
    )
    signout_button.click(
        sign_out,
        inputs=[session_token],
        outputs=[session_token, auth_status],
    ).then(
        refresh_saved_records,
        inputs=[session_token],
        outputs=[resume_picker, job_picker, history_output],
    )
    save_resume_button.click(
        save_resume,
        inputs=[session_token, resume_name, resume_text, skills_text],
        outputs=[resume_status, resume_picker],
    )
    save_job_button.click(
        save_job_description,
        inputs=[session_token, job_title, job_description_text],
        outputs=[job_status, job_picker],
    )
    refresh_button.click(
        refresh_saved_records,
        inputs=[session_token],
        outputs=[resume_picker, job_picker, history_output],
    )
    analyze_button.click(
        analyze_saved_records,
        inputs=[session_token, resume_picker, job_picker],
        outputs=[analysis_output],
    )


if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", "7860")))
