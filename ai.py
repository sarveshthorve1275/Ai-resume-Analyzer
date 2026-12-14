
import os
import json
from pathlib import Path

from groq import Groq
from dotenv import load_dotenv


# Load .env from the project directory
BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

load_dotenv(dotenv_path=ENV_PATH, override=True)

api_key = os.getenv("GROQ_API_KEY")
model_name = os.getenv("GROQ_MODEL")

if not api_key:
    raise ValueError("GROQ_API_KEY is missing from your .env file.")

if not model_name:
    raise ValueError("GROQ_MODEL is missing from your .env file.")

client = Groq(api_key=api_key)


def analyze_resume(resume_text, role):
    """
    Analyze a resume or list of skills.

    Returns:
        skills
        missing_skills
        roadmap
        projects
        interview_questions
        resume_improvements
        ats_score
        match_percentage
        suggested_roles
    """

    if not resume_text or not resume_text.strip():
        raise ValueError("Resume text or skills cannot be empty.")

    if not role or not role.strip():
        raise ValueError("Please provide a target job role.")

    prompt = f"""
You are an expert ATS evaluator, technical recruiter,
software engineer, and career advisor.

Analyze the following candidate information.

TARGET ROLE:
{role}

CANDIDATE RESUME:
{resume_text}

YOUR TASK:

1. Identify the candidate's existing technical and professional skills.
2. Identify important missing skills for the target role.
3. Create a practical, ordered learning roadmap.
4. Recommend useful real-world projects.
5. Generate relevant technical and HR interview questions.
6. Provide EXACTLY FIVE specific resume improvement tips.
7. Calculate an estimated ATS score from 0 to 100.
8. Calculate an estimated target-role match percentage from 0 to 100.
9. Suggest exactly THREE realistic job roles based on the candidate's profile.

IMPROVEMENT TIPS:
Each of the five tips must:
- Explain a specific weakness or missing detail.
- Tell the candidate exactly what to improve.
- Include an example wherever useful.
- Avoid generic advice.
- Never invent achievements or experience.

Examples:
"Add measurable results to project descriptions.
Example: Replace 'Created a website' with
'Developed a responsive website with 5 major features'."

"Add a GitHub profile link and upload your project source code."

SCORING:

ATS SCORE:
Evaluate resume structure, relevant keywords, skills,
projects, experience, and education.

MATCH PERCENTAGE:
Evaluate how closely the candidate's actual skills
and experience match the target role.

Do not give artificially high scores.
Use realistic estimates based only on the resume.
Do not assume missing information is confirmed experience.

SUGGESTED ROLES:
Return exactly three roles.
Each role must include:
- role
- match_percentage
- reason

Return ONLY valid JSON.

Use exactly this structure:

{{
    "skills": [],
    "missing_skills": [],
    "roadmap": [],
    "projects": [],
    "interview_questions": [],
    "resume_improvements": [
        "Specific improvement tip 1",
        "Specific improvement tip 2",
        "Specific improvement tip 3",
        "Specific improvement tip 4",
        "Specific improvement tip 5"
    ],
    "ats_score": 0,
    "match_percentage": 0,
    "suggested_roles": [
        {{
            "role": "Example Job Role",
            "match_percentage": 75,
            "reason": "Brief explanation"
        }}
    ]
}}
"""

    try:
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an expert resume evaluator. "
                        "Return only valid JSON. "
                        "Do not include markdown or explanations "
                        "outside the JSON object."
                    )
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.2,
            response_format={"type": "json_object"}
        )

        content = response.choices[0].message.content

        if not content:
            raise ValueError("Groq returned an empty response.")

        data = json.loads(content)

        if not isinstance(data, dict):
            raise ValueError("AI response must be a JSON object.")

        list_fields = [
            "skills",
            "missing_skills",
            "roadmap",
            "projects",
            "interview_questions",
            "resume_improvements",
            "suggested_roles"
        ]

        for key in list_fields:
            if key not in data:
                data[key] = []

            if not isinstance(data[key], list):
                raise ValueError(
                    f"Invalid AI response: {key} must be a list."
                )

        # Validate scores
        for key in ["ats_score", "match_percentage"]:

            if key not in data:
                raise ValueError(f"AI response is missing {key}.")

            try:
                score = float(data[key])
            except (ValueError, TypeError):
                raise ValueError(f"Invalid score returned for {key}.")

            if not 0 <= score <= 100:
                raise ValueError(f"{key} must be between 0 and 100.")

            data[key] = round(score)

        # Validate suggested roles
        for job in data["suggested_roles"]:

            if not isinstance(job, dict):
                raise ValueError("Invalid suggested role format.")

            for key in ["role", "match_percentage", "reason"]:
                if key not in job:
                    raise ValueError(
                        f"Suggested role is missing {key}."
                    )

            try:
                job_score = float(job["match_percentage"])
            except (ValueError, TypeError):
                raise ValueError(
                    "Invalid suggested role match percentage."
                )

            if not 0 <= job_score <= 100:
                raise ValueError(
                    "Suggested role percentage must be between 0 and 100."
                )

            job["match_percentage"] = round(job_score)

        return data

    except Exception as e:
        print("Resume Analysis Error:", str(e))

        raise RuntimeError(
            f"Resume analysis failed: {str(e)}"
        ) from e
