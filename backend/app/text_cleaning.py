"""Remove source-site chrome from public listing text, without touching genuine job terms."""
import re
import unicodedata


def _normalized_label(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(char for char in value if not unicodedata.combining(char))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", value).split())


def clean_listing_text(value) -> str:
    if not isinstance(value, str) or not value:
        return ""
    # This sentence is source-site boilerplate, not part of a public institution's notice.
    value = re.sub(
        r"(?i)memurobotu\\s+bir\\s+kamu\\s+kurumu\\s+sitesi\\s+değildir\\s*\\.?",
        "",
        value,
    )
    ignored_labels = {"kesfet", "yasal", "destek"}
    paragraphs = []
    for paragraph in re.split(r"\\n\\s*\\n|\\r\\n|\\r", value):
        clean = re.sub(r"\\s+", " ", paragraph).strip(" \\t|–—-")
        if not clean or _normalized_label(clean) in ignored_labels:
            continue
        paragraphs.append(clean)
    return "\\n\\n".join(paragraphs).strip()


