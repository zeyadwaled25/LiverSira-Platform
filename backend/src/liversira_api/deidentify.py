"""Remove what identifies a patient from report text, automatically, before it is analysed or stored.

The image's metadata (EXIF, PNG text chunks) is already removed by ``storage.strip_metadata``. This
does the same for the report: labelled fields (``Name:``, ``MRN:``, ``DOB:``, ``Phone:``...), dates,
long numbers (national IDs, record or phone numbers), e-mail addresses and titled names (``Mr. X``)
are replaced by a placeholder such as ``[NAME]``. Measurements (``2.3 x 1.8 cm``), segments
(``segment VII``) and short numbers are left alone, so the report reader reads the same findings.

It is a rule-based filter, versioned as ``DEIDENTIFY_VERSION`` and recorded with each case: it lowers
the risk of storing identifiers, it does not prove that none is left (decision N-12).
"""

import re

DEIDENTIFY_VERSION = "deid_rules_v1"

_LABELS = (r"patient(?:'s)?\s+name|name|full\s+name|mrn|medical\s+record(?:\s+(?:no\.?|number))?|"
           r"record\s+(?:no\.?|number)|hospital\s+(?:no\.?|number)|national\s+id|id(?:\s+(?:no\.?|number))?|"
           r"ssn|dob|d\.o\.b\.?|date\s+of\s+birth|birth\s*date|phone|tel(?:ephone)?|mobile|address|"
           r"accession(?:\s+(?:no\.?|number))?|referring\s+(?:physician|doctor)|ref(?:erred)?\s+by")
_LABEL_KIND = [("name", r"name|patient|referring|ref"), ("date", r"dob|d\.o\.b|birth"),
               ("phone", r"phone|tel|mobile"), ("address", r"address")]

# Order matters: whole labelled fields first, then the free-text patterns.
_RULES: list[tuple[str, re.Pattern]] = [
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("date", re.compile(r"\b\d{4}[-/.]\d{1,2}[-/.]\d{1,2}\b|\b\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}\b")),
    ("date", re.compile(r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"
                        r"\.?,?\s+\d{4}\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+"
                        r"\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}\b", re.IGNORECASE)),
    ("phone", re.compile(r"(?<![\w.])\+\d[\d\s-]{7,}\d\b")),
    ("id", re.compile(r"\b\d{7,}\b")),
    ("name", re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Mx)\.?\s+[A-Z][a-zA-Z'-]+(?:\s+[A-Z][a-zA-Z'-]+){0,2}")),
]
_FIELD = re.compile(rf"(?im)^(?P<label>[ \t]*(?:{_LABELS})[ \t]*[:#][ \t]*)(?P<value>\S.*?)[ \t]*$")
PLACEHOLDER = {"name": "[NAME]", "date": "[DATE]", "phone": "[PHONE]", "id": "[ID]", "email": "[EMAIL]",
               "address": "[ADDRESS]"}


def _field_kind(label: str) -> str:
    label = label.lower()
    for kind, pattern in _LABEL_KIND:
        if re.search(pattern, label):
            return kind
    return "id"


def deidentify(text: str) -> tuple[str, dict[str, int]]:
    """The text with identifiers replaced, and how many of each kind were removed."""
    removed: dict[str, int] = {}

    def field(m: re.Match) -> str:
        if m.group("value").startswith("[") and m.group("value").endswith("]"):
            return m.group(0)
        kind = _field_kind(m.group("label"))
        removed[kind] = removed.get(kind, 0) + 1
        return m.group("label") + PLACEHOLDER[kind]

    text = _FIELD.sub(field, text)
    for kind, pattern in _RULES:
        text, n = pattern.subn(PLACEHOLDER[kind], text)
        if n:
            removed[kind] = removed.get(kind, 0) + n
    return text, removed
