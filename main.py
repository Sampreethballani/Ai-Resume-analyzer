from pydantic import BaseModel
from fastapi import FastAPI

from analyzer import analyze_resume

app=FastAPI()




class ResumeRequest(BaseModel):
    resume:str
    job_description:str


@app.post("/api/analyze_resume")

def analyze_resume_api(data:ResumeRequest):
    result = analyze_resume(data.resume,data.job_description)
    return {"Result":result}
