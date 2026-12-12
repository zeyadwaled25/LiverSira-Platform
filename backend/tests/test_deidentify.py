"""The report de-identification rules: what they remove, in English and Arabic, and what they must keep."""

import pytest

from liversira_api.deidentify import deidentify


@pytest.mark.parametrize("text, secret, kind", [
    ("Patient Name: Ahmed Mohamed Ali", "Ahmed", "name"),
    ("Name: Sara Hassan", "Sara", "name"),
    ("MRN: 123456", "123456", "id"),
    ("DOB: 12/03/1965", "1965", "date"),
    ("Exam on 2024-05-01.", "2024-05-01", "date"),
    ("Seen on 5 March 2024.", "March", "date"),
    ("Seen on March 5th, 2024.", "March", "date"),
    ("National ID 29801011234567 on file.", "29801011234567", "id"),
    ("Call +20 100 123 4567 today.", "4567", "phone"),
    ("Mobile 01012345678.", "01012345678", "phone"),
    ("Reach her at a.b@example.com.", "example.com", "email"),
    ("Mr. John Smith was scanned.", "Smith", "name"),
    ("Referred by Dr. Hassan Fathy.", "Fathy", "name"),
    ("Address: 12 Tahrir St, Cairo", "Tahrir", "address"),
    ("الاسم: أحمد محمد علي", "أحمد", "name"),
    ("اسم المريض: منى عادل", "منى", "name"),
    ("الرقم القومي: ٢٩٨٠١٠١١٢٣٤٥٦٧", "٢٩٨٠١٠١١٢٣٤٥٦٧", "id"),
    ("رقم الملف: 55123", "55123", "id"),
    ("تاريخ الميلاد: ١٢/٠٣/١٩٦٥", "١٩٦٥", "date"),
    ("تاريخ الفحص ٥ مارس ٢٠٢٤", "مارس", "date"),
    ("تم الفحص يوم 12-03-2024", "2024", "date"),
    ("التليفون: 01012345678", "01012345678", "phone"),
    ("للتواصل ٠١٠١٢٣٤٥٦٧٨ مساءً", "٠١٠١٢٣٤٥٦٧٨", "phone"),
    ("محول من: د. حسن إبراهيم", "حسن", "name"),
    ("حضرت السيدة منى عادل للفحص", "منى", "name"),
])
def test_identifiers_are_removed(text, secret, kind):
    out, removed = deidentify(text)
    assert secret not in out, out
    assert removed.get(kind, 0) >= 1, removed


MEDICAL = [
    "A single 2.8 cm hypoechoic lesion is seen in segment VI.",
    "Lesion measures 2.3 x 1.8 x 1.6 cm in segment VII (S7).",
    "Multiple hyperechoic lesions, the largest 16 mm, LI-RADS 5.",
    "AFP 450 ng/mL, platelets 150000 /uL, INR 1.2, bilirubin 1.8 mg/dL, Child-Pugh B.",
    "Portal vein is patent (12 mm). No ascites. Spleen 13.5 cm.",
    "Follow-up in 3 months; HCV treated in 2019; compared with the study of 2021.",
    "IMPRESSION: Focal liver lesion, likely HCC. Recommend triphasic CT.",
    "الكبد متضخم مع آفة واحدة قطرها ٢٫٨ سم في الفص الأيمن (القطعة السابعة).",
    "لا توجد استسقاء. الوريد البابي سليم ١٢ مم. المتابعة بعد ٣ شهور.",
    "Patient: 55-year-old male with cirrhosis.",
]


@pytest.mark.parametrize("text", MEDICAL)
def test_medical_content_is_kept_unchanged(text):
    out, removed = deidentify(text)
    assert out == text and removed == {}


def test_a_whole_report_keeps_its_findings():
    report = ("Patient Name: Zakaria Fathy\nMRN: 99812345\nDOB: 12/03/1965\n"
              "FINDINGS: Liver is coarse. A single 2.8 cm hypoechoic lesion is seen in segment VI.\n"
              "IMPRESSION: Focal liver lesion in segment VI.")
    out, removed = deidentify(report)
    assert out.splitlines()[3:] == report.splitlines()[3:]
    assert removed == {"name": 1, "id": 1, "date": 1}


def test_known_limit_a_bare_name_in_free_text_is_not_recognised():
    # Documented in deidentify.py: no label and no title, no detection. Kept here so the limit is visible.
    out, _ = deidentify("Ahmed Ali presented with abdominal pain.")
    assert "Ahmed Ali" in out


def test_running_twice_changes_nothing_more():
    once, _ = deidentify("Name: Sara Hassan\nDOB: 1/2/1970")
    twice, removed = deidentify(once)
    assert twice == once and removed == {}
