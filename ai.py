from groq import Groq
import os
import json
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))


def analyze_resume(resume_text, role):
    """
    Analyze either:
      - A complete resume, OR
      - A simple list of skills.

    Returns a JSON dict with:
      - skills
      - missing_skills
      - roadmap
      - projects
      - interview_questions
      - resume_improvements (if resume detected)
      - ats_score (if resume detected)
    """

    prompt = f"""
You are an expert software engineer and hiring manager.

The following input may either be:

1. A complete resume (with experience, education, projects, etc.)
OR
2. A list of current skills only.

Your task:
- Determine which one it is (resume vs skill list).
- Use the target role to guide your analysis.

Role:
{role}

Input:
{resume_text}

If it is a SKILL LIST:
- Identify existing skills
- Find missing skills for the target role
- Create a learning roadmap (ordered steps)
- Suggest resume improvements (how to present these skills effectively)
- Generate interview questions
- Recommend projects
- Estimate an ATS score (0–100) based on how well these skills match the role

If it is a FULL RESUME:
- Extract key skills from the resume
- Find missing skills for the target role
- Create a learning roadmap
- Suggest concrete resume improvements (content, wording, structure, keywords)
- Generate interview questions tailored to the resume and role
- Recommend projects to strengthen the profile
- Estimate an ATS score (0–100)

Return ONLY valid JSON. No explanations, no markdown, no extra text.

Use this exact JSON structure:

{{
  "skills": [],
  "missing_skills": [],
  "roadmap": [],
  "projects": [],
  "interview_questions": [],
  "resume_improvements": [],
  "ats_score": 0
}}
"""

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a strict hiring manager. "
                        "You always respond with valid JSON only, no extra text, no markdown."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            temperature=0.2,
            # If your Groq client version supports it, this helps enforce JSON:
            # response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content

        # Strip out any accidental markdown or surrounding text
        start = content.find("{")
        end = content.rfind("}") + 1
        if start == -1 or end <= start:
            raise ValueError("No JSON object found in response")

        data = json.loads(content[start:end])

        # Ensure all expected keys exist
        expected_keys = [
            "skills",
            "missing_skills",
            "roadmap",
            "projects",
            "interview_questions",
            "resume_improvements",
            "ats_score",
        ]
        for key in expected_keys:
            if key not in data:
                if key == "ats_score":
                    data[key] = 0
                else:
                    data[key] = []

        return data

    except Exception as e:
        return {
            "skills": [],
            "missing_skills": [],
            "roadmap": [],
            "projects": [],
            "interview_questions": [],
            "resume_improvements": [],
            "ats_score": 0,
            "error": str(e),
        }