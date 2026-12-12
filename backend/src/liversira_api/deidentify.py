"""Remove what identifies a patient from report text, automatically, before it is analysed or stored.

What this covers, and what it does not:

- **Report text** (this module): labelled fields in English and Arabic (``Name:``, ``MRN:``, ``DOB:``,
  ``الاسم:``, ``الرقم القومي:``, ``تاريخ الميلاد:``...), dates (numeric, and with English or Arabic
  month names, in Western or Arabic-Indic digits), numbers of 7 or more digits (national IDs, record
  numbers), phone numbers (international and Egyptian mobiles), e-mail addresses and names after a
  title (``Mr.``, ``Dr.``, ``السيد``, ``د.``) become a placeholder such as ``[NAME]``.
  Measurements (``2.3 x 1.8 cm``, ``٢٫٨ سم``), segments, scores (``LI-RADS 5``), lab values and years
  on their own are left alone, so the report reader reads the same findings.
  **Not covered:** a name written in free text with no label and no title (``Ahmed Ali presented
  with...``) is not recognised.
- **Image metadata** (EXIF, PNG text chunks): removed by ``storage.strip_metadata``.
- **Text burned into the image pixels** (a name or ID printed on the scan): NOT removed and NOT
  checked. Nothing here reads the pixels as text, so an image is never "safe" because this ran.

It is a rule-based filter, versioned as ``DEIDENTIFY_VERSION`` and recorded with each case: it lowers
the risk of storing identifiers, it does not prove that none is left (decision N-12).
"""

import re

DEIDENTIFY_VERSION = "deid_rules_v2"

_EN_LABELS = (r"patient(?:'s)?\s+name|name|full\s+name|mrn|medical\s+record(?:\s+(?:no\.?|number))?|"
              r"record\s+(?:no\.?|number)|hospital\s+(?:no\.?|number)|file\s+(?:no\.?|number)|national\s+id|"
              r"id(?:\s+(?:no\.?|number))?|ssn|dob|d\.o\.b\.?|date\s+of\s+birth|birth\s*date|phone|"
              r"tel(?:ephone)?|mobile|address|accession(?:\s+(?:no\.?|number))?|referring\s+(?:physician|doctor)|"
              r"ref(?:erred)?\s+by")
_AR_LABELS = (r"الاسم(?:\s+بالكامل)?|اسم\s+المريض(?:ة)?|اسم\s+المريض|الرقم\s+القومي|رقم\s+البطاقة|"
              r"رقم\s+الملف|رقم\s+المريض|الرقم\s+الطبي|رقم\s+السجل(?:\s+الطبي)?|رقم\s+التسجيل|"
              r"تاريخ\s+الميلاد|العنوان|التليفون|الهاتف|رقم\s+الهاتف|رقم\s+التليفون|الموبايل|المحمول|"
              r"الطبيب\s+المعالج|الطبيب\s+المحول|محول\s+من|تحويل\s+من")
_LABEL_KIND = [("name", r"name|referring|ref|اسم|الاسم|الطبيب|محول|تحويل"),
               ("date", r"dob|d\.o\.b|birth|الميلاد"),
               ("phone", r"phone|tel|mobile|الهاتف|التليفون|الموبايل|المحمول"),
               ("address", r"address|العنوان")]

_EN_MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_AR_MONTHS = r"(?:يناير|فبراير|مارس|أبريل|ابريل|إبريل|مايو|يونيو|يونيه|يوليو|يوليه|أغسطس|اغسطس|سبتمبر|أكتوبر|اكتوبر|نوفمبر|ديسمبر)"
_D = r"[0-9٠-٩]"  # Western and Arabic-Indic digits
_AR_WORD = r"[ء-ي]+"

# Order matters: whole labelled fields first, then the free-text patterns.
_RULES: list[tuple[str, re.Pattern]] = [
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("date", re.compile(rf"(?<!{_D}){_D}{{4}}[-/.]{_D}{{1,2}}[-/.]{_D}{{1,2}}(?!{_D})|"
                        rf"(?<!{_D}){_D}{{1,2}}[-/.]{_D}{{1,2}}[-/.]{_D}{{2,4}}(?!{_D})")),
    ("date", re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+{_EN_MONTHS},?\s+\d{{4}}\b|"
                        rf"\b{_EN_MONTHS}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}\b", re.IGNORECASE)),
    ("date", re.compile(rf"(?<!{_D}){_D}{{1,2}}\s+{_AR_MONTHS}\s+{_D}{{4}}(?!{_D})")),
    ("phone", re.compile(rf"(?<![\w.])\+{_D}[{_D[1:-1]}\s-]{{7,}}{_D}(?!{_D})")),
    # Egyptian mobiles (010, 011, 012, 015), in either digit set, with or without +20/0020.
    ("phone", re.compile(rf"(?<!{_D})(?:(?:00|\+)?[2٢][0٠])?[0٠]?[1١][0125٠١٢٥][\s-]?{_D}{{4}}[\s-]?{_D}{{4}}(?!{_D})")),
    ("id", re.compile(rf"(?<!{_D}){_D}{{7,}}(?!{_D})")),
    ("name", re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Mx|Dr)\.?\s+[A-Z][a-zA-Z'-]+(?:\s+[A-Z][a-zA-Z'-]+){0,2}")),
    ("name", re.compile(rf"(?:(?<=\s)|^)(?:السيد(?:ة)?|الأستاذ(?:ة)?|الاستاذ(?:ة)?|الدكتور(?:ة)?|دكتور(?:ة)?|د\.|أ\.)"
                        rf"\s*{_AR_WORD}(?:\s+{_AR_WORD}){{0,2}}", re.MULTILINE)),
]
_FIELD = re.compile(rf"(?im)^(?P<label>[ \t]*(?:{_EN_LABELS}|{_AR_LABELS})[ \t]*[:#：][ \t]*)(?P<value>\S.*?)[ \t]*$")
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
        value = m.group("value")
        if value in PLACEHOLDER.values():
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
