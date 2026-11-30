import re

from services.skill_extractor import extract_skills

_SECTION_PATTERNS = {
    "education": r"\b(education|academic background|coursework)\b",
    "skills": r"\b(technical skills|skills|technologies|tech stack)\b",
    "projects": r"\b(projects|selected projects|personal projects)\b",
    "experience": r"\b(experience|employment|professional experience|work history|internship)\b",
    "certifications": r"\b(certifications|certificates|licenses)\b",
}


def extract_sections(text: str) -> dict[str, list[str]]:
    lines = [line.strip(" •-\t") for line in text.splitlines() if line.strip()]
    result: dict[str, list[str]] = {section: [] for section in _SECTION_PATTERNS}
    active = None
    for line in lines:
        normalized_heading = re.sub(r"[:\s]+$", "", line).strip()
        heading = next((section for section, pattern in _SECTION_PATTERNS.items() if re.fullmatch(pattern, normalized_heading, re.I)), None)
        if heading:
            active = heading
        elif active:
            result[active].append(line[:220])
    return result


def build_recommendations(
    resume_text: str,
    sections: dict,
    missing_skills: list[str],
    job_keywords: list[str],
    preferred_skills: list[str] | None = None,
) -> tuple[list[str], list[dict]]:
    strengths = []
    improvements = []
    lowered = resume_text.lower()
    filled_sections = [name for name, lines in sections.items() if lines]

    for label, predicate in [
        ("contact details", lambda: bool(re.search(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", resume_text))),
        ("project experience", lambda: bool(sections["projects"])),
        ("work experience", lambda: bool(sections["experience"])),
        ("certifications", lambda: bool(sections["certifications"])),
        ("technical skills", lambda: bool(sections["skills"]) or len(extract_skills(resume_text)) >= 3),
    ]:
        if predicate():
            strengths.append(f"Your resume includes {label}, making relevant experience easier to find.")
    if re.search(r"\b(increased|improved|reduced|saved|grew|achieved|delivered)\b", lowered) and re.search(r"\b\d+(?:\.\d+)?%?\b", lowered):
        strengths.append("Some experience or project statements include action verbs and measurable figures.")
    if len(filled_sections) >= 3:
        strengths.append(f"Your resume has clearly identifiable sections: {', '.join(filled_sections[:4])}.")
    if not strengths:
        strengths.append("Resume content was extracted successfully; review the section breakdown to spot details worth emphasizing.")

    if missing_skills:
        skills = missing_skills[:6]
        improvements.append({
            "title": "Required skills not detected",
            "why": f"The description mentions {', '.join(skills)} but these were not detected in the resume.",
            "action": "If you genuinely have these skills, add them in context to your skills section or a relevant project. Do not list skills you do not have.",
            "draft": None,
        })
    if preferred_skills:
        improvements.append({
            "title": "Preferred skills not detected",
            "why": f"These are listed as preferred, not required, and were not detected in the resume: {', '.join(preferred_skills[:6])}.",
            "action": "Treat these as optional. Mention them only if you genuinely have relevant experience; prioritize the required skills first.",
            "draft": None,
        })
    if not sections["projects"]:
        improvements.append({
            "title": "Add a projects section",
            "why": "Relevant projects can demonstrate applied skills when work experience alone does not tell the whole story.",
            "action": "Include a project you actually completed, your contribution, the tools you used, and the outcome.",
            "draft": None,
        })
    elif not re.search(r"\b\d+(?:\.\d+)?%?\b", " ".join(sections["projects"])):
        improvements.append({
            "title": "Make project descriptions more specific",
            "why": "A clear action, implementation detail, and verified outcome help readers understand your contribution.",
            "action": "Add the real scale, result, or evaluation metric if you can verify it.",
            "draft": "Draft (verify every detail): “Built [what you actually built] using [tools], resulting in [verified outcome or evaluation].”",
        })
    work_samples = " ".join(sections["experience"] + sections["projects"])
    weak_action = re.search(
        r"\b(helped|assisted|worked on|was responsible for|responsible for|involved in)\b",
        work_samples,
        re.I,
    )
    if weak_action:
        improvements.append({
            "title": "Lead with your specific contribution",
            "why": f"A work or project line uses the broad phrase “{weak_action.group(0)},” which can make your individual contribution harder to identify.",
            "action": "If accurate, replace the broad phrase with the specific action you personally took. Keep the scope factual and do not imply ownership you did not have.",
            "before": next(
                (line for line in sections["experience"] + sections["projects"] if weak_action.group(0).lower() in line.lower()),
                None,
            ),
            "draft": "After (draft—verify): “[Specific action you took] [the actual task] using [tools you used] to [verified outcome].”",
        })
    if sections["projects"] and len(" ".join(sections["projects"])) < 100:
        project_line = sections["projects"][0]
        improvements.append({
            "title": "Add useful detail to a project description",
            "why": "The project section has very little descriptive text, so its implementation and your contribution may be difficult to assess.",
            "action": "Add the actual problem, your individual contribution, and tools used. Include an outcome only when you can verify it.",
            "before": project_line,
            "draft": "After (draft—verify): “Created [the actual project] to [problem addressed], using [tools you used]. [Add a verified outcome if available.]”",
        })
    if work_samples and not re.search(r"\b\d+(?:\.\d+)?%?\b", work_samples):
        improvements.append({
            "title": "Add verified outcomes where available",
            "why": "Specific outcomes give context to otherwise vague responsibilities.",
            "action": "Where records support it, quantify actual volume, time saved, quality, users, or delivery scope. Leave figures out if you cannot verify them.",
            "draft": None,
        })
    if not sections["education"]:
        improvements.append({
            "title": "Make education easy to locate",
            "why": "Education requirements are part of many job descriptions and can be missed if this section is absent.",
            "action": "Add your actual qualification, institution, and completion date if relevant.",
            "draft": None,
        })
    if job_keywords:
        improvements.append({
            "title": "Reflect relevant job-description language",
            "why": "Accurate shared terminology can make relevant experience easier for both recruiters and text-based systems to recognize.",
            "action": "Use these terms only where they describe real experience: " + ", ".join(job_keywords[:5]) + ".",
            "draft": None,
        })
    if not sections["experience"] and not sections["projects"]:
        improvements.append({
            "title": "Add experience or applied work",
            "why": "The resume does not have a clearly labeled experience or projects section.",
            "action": "Describe genuine employment, internship, volunteering, coursework, or independent work with your individual contribution.",
            "draft": None,
        })
    return strengths[:5], improvements[:7]
