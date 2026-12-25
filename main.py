import os
from typing import Any
from uuid import UUID

import requests
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from analyzer import analyze_resume

app = FastAPI(title="AI Resume Analyzer")


class ResumeCreate(BaseModel):
    resume_name: str = Field(min_length=1, max_length=150)
    resume_text: str = Field(min_length=1)
    skills: list[str] = Field(default_factory=list)


class JobDescriptionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1)


class AnalyzeRequest(BaseModel):
    resume_id: UUID
    job_description_id: UUID


def _settings() -> tuple[str, str, str]:
    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    publishable_key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
    secret_key = os.getenv("SUPABASE_SECRET_KEY", "")
    if not base_url or not publishable_key or not secret_key:
        raise HTTPException(
            status_code=503,
            detail="Supabase backend settings are not configured.",
        )
    return base_url, publishable_key, secret_key


def _current_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Sign in is required.")

    base_url, publishable_key, _ = _settings()
    try:
        response = requests.get(
            f"{base_url}/auth/v1/user",
            headers={
                "apikey": publishable_key,
                "Authorization": authorization,
            },
            timeout=15,
        )
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail="Could not verify the Supabase sign-in session.",
        ) from exc

    if response.status_code in (401, 403):
        raise HTTPException(status_code=401, detail="Your sign-in session expired. Sign in again.")
    if not response.ok:
        raise HTTPException(status_code=502, detail="Supabase could not verify the session.")

    user = response.json()
    if not user.get("id"):
        raise HTTPException(status_code=401, detail="Supabase returned an invalid user session.")
    return user


def _database_request(
    method: str,
    table: str,
    *,
    params: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    prefer: str | None = None,
) -> Any:
    base_url, _, secret_key = _settings()
    headers = {
        "apikey": secret_key,
        "Content-Type": "application/json",
    }
    if not secret_key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {secret_key}"
    if prefer:
        headers["Prefer"] = prefer

    try:
        response = requests.request(
            method,
            f"{base_url}/rest/v1/{table}",
            headers=headers,
            params=params,
            json=payload,
            timeout=20,
        )
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail="Could not reach the Supabase database.") from exc

    if not response.ok:
        if response.status_code == 409 or "23505" in response.text:
            raise HTTPException(
                status_code=409,
                detail="That username is already in use. Choose a different username in your account.",
            )
        raise HTTPException(status_code=502, detail="Supabase rejected the database request.")

    if not response.content:
        return []
    try:
        return response.json()
    except ValueError:
        return []


def _ensure_user_profile(user: dict[str, Any]) -> str:
    user_id = str(user["id"])
    metadata = user.get("user_metadata") or {}
    username = metadata.get("username")
    if not isinstance(username, str) or not username.strip():
        username = f"user_{user_id[:8]}"

    _database_request(
        "POST",
        "users",
        params={"on_conflict": "id"},
        payload={"id": user_id, "username": username.strip()},
        prefer="resolution=merge-duplicates,return=representation",
    )
    return user_id


@app.post("/api/resumes")
def create_resume(data: ResumeCreate, user: dict[str, Any] = Depends(_current_user)):
    user_id = _ensure_user_profile(user)
    row = _database_request(
        "POST",
        "resumes",
        params={"select": "id,resume_name,skills,created_at"},
        payload={
            "user_id": user_id,
            "resume_name": data.resume_name.strip(),
            "resume_text": data.resume_text.strip(),
            "skills": [skill.strip() for skill in data.skills if skill.strip()],
        },
        prefer="return=representation",
    )
    return row[0]


@app.get("/api/resumes")
def list_resumes(user: dict[str, Any] = Depends(_current_user)):
    user_id = _ensure_user_profile(user)
    return _database_request(
        "GET",
        "resumes",
        params={
            "select": "id,resume_name,skills,created_at",
            "user_id": f"eq.{user_id}",
            "order": "created_at.desc",
        },
    )


@app.post("/api/job_descriptions")
def create_job_description(
    data: JobDescriptionCreate,
    user: dict[str, Any] = Depends(_current_user),
):
    user_id = _ensure_user_profile(user)
    row = _database_request(
        "POST",
        "job_descriptions",
        params={"select": "id,title,created_at"},
        payload={
            "user_id": user_id,
            "title": data.title.strip(),
            "description": data.description.strip(),
        },
        prefer="return=representation",
    )
    return row[0]


@app.get("/api/job_descriptions")
def list_job_descriptions(user: dict[str, Any] = Depends(_current_user)):
    user_id = _ensure_user_profile(user)
    return _database_request(
        "GET",
        "job_descriptions",
        params={
            "select": "id,title,created_at",
            "user_id": f"eq.{user_id}",
            "order": "created_at.desc",
        },
    )


@app.post("/api/analyze_resume")
def analyze_resume_api(data: AnalyzeRequest, user: dict[str, Any] = Depends(_current_user)):
    user_id = _ensure_user_profile(user)

    resume_rows = _database_request(
        "GET",
        "resumes",
        params={
            "select": "resume_text",
            "id": f"eq.{data.resume_id}",
            "user_id": f"eq.{user_id}",
            "limit": "1",
        },
    )
    job_rows = _database_request(
        "GET",
        "job_descriptions",
        params={
            "select": "description",
            "id": f"eq.{data.job_description_id}",
            "user_id": f"eq.{user_id}",
            "limit": "1",
        },
    )
    if not resume_rows or not job_rows:
        raise HTTPException(
            status_code=404,
            detail="Resume or job description was not found for this account.",
        )

    result = analyze_resume(resume_rows[0]["resume_text"], job_rows[0]["description"])
    saved = _database_request(
        "POST",
        "analyses",
        params={"select": "id,created_at"},
        payload={
            "user_id": user_id,
            "resume_id": str(data.resume_id),
            "job_description_id": str(data.job_description_id),
            "analysis_result": result,
        },
        prefer="return=representation",
    )
    return {"id": saved[0]["id"], "created_at": saved[0]["created_at"], "Result": result}


@app.get("/api/analyses")
def list_analyses(user: dict[str, Any] = Depends(_current_user)):
    user_id = _ensure_user_profile(user)
    return _database_request(
        "GET",
        "analyses",
        params={
            "select": "id,resume_id,job_description_id,analysis_result,created_at",
            "user_id": f"eq.{user_id}",
            "order": "created_at.desc",
            "limit": "50",
        },
    )
