import os
import requests 
from dotenv import load_dotenv

load_dotenv()


SYSTEM_PROMPT="You are a Resume Analyzer and Technical Recruiter. Compare the provided resume against the job description to evaluate overall fit and decide whether to shortlist the candidate.List matched qualifications, explicitly identify missing or weak skills/keywords, and give a clear match score (0–100%).Respond concisely with structured bullet points and actionable suggestions to close the gaps.Do not invent candidate skills, qualifications, experience or achievements. Base your analysis only on the provided resume and job description."





def analyze_resume(resume,job_description):
    user_message=f"""
                  Resume: {resume}
                  job_description: {job_description}
                  """
    print(user_message)

    r=requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization" : "Bearer " + os.environ["GROQ_API_KEY"]
        },
        json={
            "model": "openai/gpt-oss-20b",
            "messages": [
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT

                },
                {
                    "role":"user",
                    "content":user_message
                }
            ]
        }
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


if __name__=="__main__":
     resume = "Python, SQL, FastAPI, Machine Learning"

     job_description = "Looking for a Python developer with FastAPI and AWS knowledge"
    

     result = analyze_resume(resume, job_description)

     print(result)
