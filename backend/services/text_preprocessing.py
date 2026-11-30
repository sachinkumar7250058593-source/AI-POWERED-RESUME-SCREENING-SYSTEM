import re

from nltk.tokenize import RegexpTokenizer

_TOKENIZER = RegexpTokenizer(r"[a-z0-9]+(?:[.+#-][a-z0-9+#]+)*")
TFIDF_TOKEN_PATTERN = r"(?u)[A-Za-z0-9][A-Za-z0-9_+#.-]*"


def clean_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r"https?://\S+|www\.\S+", " ", text)
    text = re.sub(r"[^a-z0-9+#.\s-]", " ", text)
    return " ".join(_TOKENIZER.tokenize(text))
