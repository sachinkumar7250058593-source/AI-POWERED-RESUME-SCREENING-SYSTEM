import re

from services.skill_extractor import SKILL_CATALOG, extract_skills, skill_pattern

_PREFERRED_CUES = re.compile(r"\b(preferred|nice to have|bonus|ideally|a plus|desirable)\b", re.I)
_REQUIRED_CUES = re.compile(
    r"\b(require(?:s|d)?|requirements?|must[- ]have|you will need|minimum(?: qualifications?)?|qualifications required)\b",
    re.I,
)


def analyze_job_description(text: str) -> dict:
    skills = extract_skills(text)
    required = []
    preferred = []
    unspecified = []
    for skill in skills:
        key = next((name for name, (label, _) in SKILL_CATALOG.items() if label == skill), skill.lower())
        contexts = [
            sentence for sentence in re.split(r"[\n.!?;]+", text)
            if skill_pattern(skill, key).search(sentence)
        ]
        classifications = []
        for context in contexts:
            skill_match = skill_pattern(skill, key).search(context)
            if not skill_match:
                continue
            required_cues = list(_REQUIRED_CUES.finditer(context))
            preferred_cues = list(_PREFERRED_CUES.finditer(context))
            if not required_cues and not preferred_cues:
                classifications.append("unspecified")
                continue
            nearest_required = min(
                (abs(cue.start() - skill_match.start()) for cue in required_cues),
                default=float("inf"),
            )
            nearest_preferred = min(
                (abs(cue.start() - skill_match.start()) for cue in preferred_cues),
                default=float("inf"),
            )
            if nearest_required == nearest_preferred:
                classifications.append("unspecified")
            else:
                classifications.append("required" if nearest_required < nearest_preferred else "preferred")
        # If a job states a skill as required anywhere, don't demote it because it
        # also appears in an optional section elsewhere.
        if "required" in classifications:
            required.append(skill)
        elif "preferred" in classifications:
            preferred.append(skill)
        else:
            unspecified.append(skill)

    experience = re.findall(
        r"\b(?:at least\s+)?\d{1,2}\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)\s+(?:of\s+)?(?:relevant\s+)?experience\b",
        text,
        re.I,
    )
    education = re.findall(
        r"\b(?:bachelor'?s?|master'?s?|ph\.?d\.?|associate'?s?|b\.?s\.?|m\.?s\.?|degree|diploma)\b[^.;\n]{0,80}",
        text,
        re.I,
    )
    return {
        "required_skills": required,
        "preferred_skills": preferred,
        "unspecified_skills": unspecified,
        "experience_requirements": list(dict.fromkeys(item.strip() for item in experience))[:5],
        "education_requirements": list(dict.fromkeys(item.strip() for item in education))[:5],
    }
