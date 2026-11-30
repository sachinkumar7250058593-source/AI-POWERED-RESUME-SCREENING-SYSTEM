import re

SKILL_CATALOG = {
    "python": ("Python", "technical"),
    "java": ("Java", "technical"),
    "javascript": ("JavaScript", "technical"),
    "typescript": ("TypeScript", "technical"),
    "c++": ("C++", "technical"),
    "c#": ("C#", "technical"),
    "sql": ("SQL", "technical"),
    "html": ("HTML", "technical"),
    "css": ("CSS", "technical"),
    "react": ("React", "technical"),
    "angular": ("Angular", "technical"),
    "vue": ("Vue", "technical"),
    "node.js": ("Node.js", "technical"),
    "fastapi": ("FastAPI", "technical"),
    "django": ("Django", "technical"),
    "flask": ("Flask", "technical"),
    "spring boot": ("Spring Boot", "technical"),
    "rest api": ("REST APIs", "technical"),
    "machine learning": ("Machine Learning", "technical"),
    "deep learning": ("Deep Learning", "technical"),
    "natural language processing": ("NLP", "technical"),
    "tensorflow": ("TensorFlow", "technical"),
    "pytorch": ("PyTorch", "technical"),
    "scikit-learn": ("scikit-learn", "technical"),
    "pandas": ("Pandas", "technical"),
    "numpy": ("NumPy", "technical"),
    "data analysis": ("Data Analysis", "technical"),
    "data visualization": ("Data Visualization", "technical"),
    "power bi": ("Power BI", "technical"),
    "tableau": ("Tableau", "technical"),
    "aws": ("AWS", "cloud"),
    "azure": ("Azure", "cloud"),
    "gcp": ("Google Cloud", "cloud"),
    "docker": ("Docker", "devops"),
    "kubernetes": ("Kubernetes", "devops"),
    "terraform": ("Terraform", "devops"),
    "git": ("Git", "tools"),
    "linux": ("Linux", "tools"),
    "postgresql": ("PostgreSQL", "database"),
    "mysql": ("MySQL", "database"),
    "mongodb": ("MongoDB", "database"),
    "redis": ("Redis", "database"),
    "graphql": ("GraphQL", "technical"),
    "agile": ("Agile", "methodology"),
    "scrum": ("Scrum", "methodology"),
    "communication": ("Communication", "soft"),
    "leadership": ("Leadership", "soft"),
    "project management": ("Project Management", "soft"),
    "problem solving": ("Problem Solving", "soft"),
    "excel": ("Excel", "tools"),
}

_ALIASES = {"rest api": r"\brest(?:ful)?\s+apis?\b"}

SKILL_SYNONYMS = {
    "Python": ("python 3",),
    "REST APIs": ("rest api", "restful api", "restful apis"),
    "Machine Learning": ("ml",),
    "NLP": ("natural language processing",),
    "scikit-learn": ("sklearn", "scikit learn"),
    "AWS": ("amazon web services",),
    "Azure": ("microsoft azure",),
    "Google Cloud": ("gcp", "google cloud platform"),
    "Kubernetes": ("k8s",),
    "PostgreSQL": ("postgres",),
    "Node.js": ("nodejs",),
    "FastAPI": ("fast api",),
    "TensorFlow": ("tensor flow",),
}


def extract_skills(text: str) -> list[str]:
    lowered = text.lower()
    found = []
    for key, (display, _) in SKILL_CATALOG.items():
        if skill_pattern(display, key).search(lowered):
            found.append(display)
    return found


def skill_pattern(skill: str, canonical_key: str | None = None) -> re.Pattern:
    key = canonical_key or next(
        (name for name, (display, _) in SKILL_CATALOG.items() if display == skill),
        skill.lower(),
    )
    aliases = [key, *_synonyms_for(skill)]
    if key in _ALIASES:
        return re.compile(_ALIASES[key], re.I)
    alternatives = sorted(
        {
            r"\s+".join(re.escape(part) for part in alias.split())
            for alias in aliases
        },
        key=len,
        reverse=True,
    )
    return re.compile(
        rf"(?<![a-z0-9+#])(?:{'|'.join(alternatives)})(?![a-z0-9+#])",
        re.I,
    )


def _synonyms_for(skill: str) -> tuple[str, ...]:
    return SKILL_SYNONYMS.get(skill, ())


def skill_category(skill: str) -> str:
    for _, (display, category) in SKILL_CATALOG.items():
        if display == skill:
            return category
    return "technical"
