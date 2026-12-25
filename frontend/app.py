import os

import gradio as gr
import requests

API_URL = os.environ.get("API_URL")


def analyze_resume(resume: str, job_description: str) -> str:
    if not resume or not resume.strip():
        return "Please enter your resume text."
    if not job_description or not job_description.strip():
        return "Please enter a job description."
    if not API_URL:
        return "API_URL is not set. Set it to your deployed /api/analyze_resume URL."

    try:
        response = requests.post(
            API_URL,
            json={"resume": resume, "job_description": job_description},
            timeout=120,
        )
        response.raise_for_status()
        result = response.json().get("Result")
        if not result:
            return "The backend response did not include a Result field."
        return result
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        try:
            detail = exc.response.json() if exc.response is not None else str(exc)
        except ValueError:
            detail = exc.response.text if exc.response is not None else str(exc)
        return f"Backend returned HTTP {status}: {detail}"
    except requests.RequestException as exc:
        return f"Could not reach the backend: {exc}"


demo = gr.Interface(
    fn=analyze_resume,
    inputs=[
        gr.Textbox(label="Resume text", lines=12, placeholder="Paste resume text here"),
        gr.Textbox(label="Job description", lines=12, placeholder="Paste job description here"),
    ],
    outputs=gr.Markdown(label="Resume analysis"),
    title="AI Resume & Job Description Analyzer",
    description="The Gradio app sends both text fields to the FastAPI backend for analysis.",
)

if __name__ == "__main__":
    demo.launch()
