// English and Arabic. The Arabic is written for Arabic-speaking doctors, not word-for-word:
// medical terms the clinic uses in English (HCC, B-mode, Doppler, CEUS) stay in Latin letters.
// The page direction follows the language; report text, file names and codes stay left-to-right.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export type Lang = "en" | "ar";
const LANG_KEY = "liversira.lang";

const en = {
  "app.badge": "Research prototype",
  "nav.new": "New case",
  "nav.history": "History",
  "nav.about": "About the model",
  "nav.main": "Main",
  "auth.signOut": "Sign out",
  "lang.switch": "العربية",
  "lang.switchLabel": "Show the site in Arabic",
  "disclaimer.strong": "Research model — not a diagnosis.",
  "disclaimer.rest": "Do not use it to confirm or rule out HCC.",
  "common.loading": "Loading…",
  "common.error": "Something went wrong.",

  // auth
  "auth.intro":
    "A research tool that reads one liver ultrasound image and, if you have it, the radiology report from the same examination. It shows what each model found, where in the report it came from, and what to check.",
  "auth.point1": "Image: HCC-like or hemangioma-like, for a lesion already found",
  "auth.point2": "Report: whether a lesion is mentioned, and how many",
  "auth.point3": "Review flags for anything to check, and the models' known limits",
  "auth.signIn": "Sign in",
  "auth.createAccount": "Create an account",
  "auth.create": "Create account",
  "auth.wait": "Please wait…",
  "auth.name": "Full name",
  "auth.email": "E-mail",
  "auth.password": "Password",
  "auth.passwordHint": "At least 8 characters, with a letter and a digit.",
  "auth.weak": "Use at least 8 characters, with a letter and a digit.",
  "auth.haveAccount": "Already have an account?",
  "auth.newHere": "New here?",
  "auth.wrong": "Wrong e-mail or password.",
  "auth.exists": "An account with this e-mail already exists. Sign in instead.",
  "auth.badEmail": "Enter a valid e-mail address, for example name@example.com.",

  // new case
  "new.title": "New case",
  "new.lead":
    "Add one B-mode ultrasound image and, if you have it, the radiology report from the same examination. Do not include names or patient IDs.",
  "new.step1": "Ultrasound image",
  "new.step2": "Radiology report",
  "new.optional": "(optional)",
  "new.drop": "Drop an image here",
  "new.dropHint": "JPG or PNG · B-mode only (not CEUS or Doppler)",
  "new.choose": "Choose file",
  "new.camera": "Take a photo",
  "new.pasteHint": "You can also paste an image (Ctrl+V).",
  "new.cameraNote":
    "Use the saved image file when you can. A photo of a screen or printout loses detail, and the checks below may warn about it.",
  "new.change": "Change image",
  "new.remove": "Remove",
  "new.selected": "Selected image",
  "new.dropLabel": "Drop an image or choose a file",
  "new.reportLabel": "Paste the report text, or upload a .txt file",
  "new.uploadTxt": "Upload .txt file",
  "new.clear": "Clear",
  "new.txtOnly": "Upload a .txt file, or paste the report text.",
  "new.reportTooLong": "The report is longer than {max} characters.",
  "new.tooLarge": "This file is larger than {max} MB. Upload a smaller JPG or PNG image.",
  "new.wrongFile": "This file could not be used. Upload a JPG or PNG image.",
  "new.nothingAnalysed": "Nothing is analysed.",
  "new.sameExam": "Are this image and this report from the same examination?",
  "new.sameExamHint": "Tick only if you are sure. Without it, the two results are shown separately with no comparison.",
  "new.analyse": "Analyse",
  "new.needImage": "Add an image first.",
  "new.needChecks": "Wait for the image checks to finish.",
  "new.needFix": "This image cannot be analysed. Choose another one.",
  "new.needLiver": "Confirm that the image shows the liver.",
  "new.saved": "The case is saved to your history. You can delete it at any time.",
  "new.analysing": "Analysing image…",
  "new.analysingBoth": "Analysing image and report…",
  "new.noResultYet": "No result is shown until the analysis completes.",
  "new.failed": "The analysis did not complete, so no result is shown.",
  "new.stillHere": "Your image and report are still here.",
  "new.tryAgain": "Try again",
  "new.back": "Back to the case",

  // camera
  "camera.title": "Take a photo",
  "camera.capture": "Capture",
  "camera.cancel": "Cancel",
  "camera.denied": "The camera could not be opened. Allow camera access, or choose a file instead.",
  "camera.starting": "Opening the camera…",

  // image checks
  "checks.title": "Image checks",
  "checks.running": "Checking the image before analysis…",
  "checks.done": "Checks finished.",
  "checks.failed": "The image checks could not run.",
  "checks.retry": "Run the checks again",
  "checks.heuristic": "Heuristic",
  "checks.heuristicHint": "An estimate from simple image measures, not a model. It can be wrong.",
  "checks.pending": "Checking…",
  "checks.status.pass": "Passed",
  "checks.status.warn": "Check",
  "checks.status.fail": "Not accepted",
  "checks.status.manual": "Your confirmation",
  "check.file": "File type",
  "check.resolution": "Image size",
  "check.colour": "Image type (B-mode)",
  "check.sharpness": "Sharpness",
  "check.exposure": "Brightness and contrast",
  "check.layout": "Ultrasound frame",
  "check.liver": "Organ shown",
  "check.file.pass": "{format} image, {width} × {height} pixels.",
  "check.file.fail": "This file could not be used. Upload a JPG or PNG image.",
  "check.resolution.pass": "Large enough for the model.",
  "check.resolution.warn": "The image is small; detail may be lost.",
  "check.resolution.fail":
    "The image is too small. Use the original file from the scanner, at least 128 pixels on each side.",
  "check.colour.pass": "Grey-scale, as a B-mode image is. No Doppler colour found.",
  "check.colour.fail":
    "Colour found in the image: this looks like a Doppler or CEUS image. The model accepts B-mode (grey-scale) images only.",
  "check.sharpness.pass": "No strong blur found.",
  "check.sharpness.warn": "The image looks blurred or smoothed. Use the original saved image if you can.",
  "check.sharpness.fail":
    "The image is too blurred for the model. Upload the original saved frame, not a photo of the screen or a resized copy.",
  "check.exposure.pass": "Brightness and contrast look usable.",
  "check.exposure.warn": "The image is very dark, very bright or has little contrast.",
  "check.layout.pass": "Looks like an ultrasound frame. This check cannot tell ultrasound from CT or MRI for certain.",
  "check.layout.warn":
    "The frame looks zoomed or cropped (no scan background in the corners), or shows two images side by side. Upload the whole single B-mode frame if you can. It may also not be ultrasound.",
  "check.layout.fail":
    "This does not look like a B-mode ultrasound frame: it has large smooth or white areas, as a photo, document, screenshot or X-ray has. Upload the scan itself.",
  "check.liver.manual": "No model here checks which organ is shown.",
  "check.liver.confirm": "I confirm this image shows the liver",

  // case review
  "case.title": "Case review",
  "case.saved": "Saved case · {date}",
  "case.close": "Close case",
  "case.delete": "Delete case",
  "case.deleteConfirm": "Delete this case, its image and report?",
  "case.deleteYes": "Delete",
  "case.keep": "Keep",
  "case.loading": "Loading the case…",
  "case.backToHistory": "Back to history",
  "case.loadError": "Could not load the case.",
  "case.footNote": "Deleting this case removes its image and report from your history.",
  "case.parts": "Case parts",
  "case.tabImage": "Image",
  "case.tabReport": "Report",
  "banner.none": "No review flags for this case.",
  "banner.confirmed": "Image and report were confirmed as the same examination.",
  "banner.flag": "Review flag:",
  "banner.count": "{n} review flags:",
  "banner.one": "1 review flag:",
  "banner.goTo": "Go to field",
  "banner.separateStrong": "Image and report results are shown separately.",
  "banner.separate": "They were not confirmed as the same examination, so they are not compared.",

  // image card
  "image.title": "Image",
  "image.resultLabel": "Image result · research model",
  "image.classified": "The research model classified this image as {label}.",
  "image.label.HCC-like": "HCC-like",
  "image.label.hemangioma-like": "hemangioma-like",
  "image.rejected": "Not analysed: this looks like a CEUS or Doppler image. The model accepts B-mode images only.",
  "image.assumes": "This model assumes a lesion is present. It does not detect lesions or confirm a normal liver.",
  "image.another": "Upload another image",
  "image.details": "Details",
  "image.model": "Model: {details}",
  "image.aboutLink": "About the model: training data, results and known limits",
  "image.bmode": "B-mode image",
  "image.plain": "Image",
  "image.alt": "The ultrasound image of this case",
  "image.loading": "Loading image…",
  "zoom.in": "Zoom in",
  "zoom.out": "Zoom out",
  "zoom.reset": "Fit image",
  "zoom.hint": "Scroll or pinch to zoom · drag to move · double-click to zoom in",
  "zoom.region": "Ultrasound image. Use + and − to zoom and the arrow keys to move.",

  // report card
  "report.title": "Report",
  "report.none": "No report was added. Only the image result is shown.",
  "report.add": "Add a report",
  "report.original": "Original report text",
  "report.fields": "Report fields · extracted",
  "report.unavailable": "The report reader is not available on this server, so the report was not analysed.",
  "report.fromReport": "From report:",
  "report.highlighted": "highlighted above",
  "report.pipelineFlag": "Pipeline flag: {code}",
  "field.lesion_mentioned": "Lesion mentioned",
  "field.lesion_count": "Number of lesions",
  "field.report": "Report",
  "field.image": "Image",
  "mention.yes": "Yes",
  "mention.no": "No",
  "mention.inferred": "Inferred from the whole report — read the report text",
  "mention.stated_absent": "The report states there is no lesion",
  "mention.unclear": "Unclear in the report",
  "mention.unclear.detail": "The wording does not say clearly whether a lesion is present. Read the report text.",
  "mention.not_mentioned": "Not mentioned in the report",
  "mention.not_mentioned.detail":
    "The report does not say whether a lesion is present. This is not the same as “no lesion”.",
  "count.not_stated": "Not stated in the report",
  "count.not_shown": "Not shown",
  "count.estimated.detail": "No sentence states the number; the report model estimated it. Read the report text.",
  "note.lesion_mentioned": "The image was analysed as a lesion image; the report does not mention a lesion.",
  "flag.report_no_lesion_image_lesion":
    "The report states there is no lesion, but the image was analysed as a lesion image. Review both; neither source is preferred.",
  "flag.presence_count_conflict": "The extracted fields do not agree with each other. Read the report text.",
  "flag.count_abstained": "The count could not be read from the report. Read the report text.",
  "flag.unquantified_count_from_c3":
    "The report describes lesions without a number (for example “multiple”). No count is shown — read the report text.",
  "flag.empty_liver_text": "The report has no liver findings to read. Report fields are not shown.",
  "flag.truncated_input":
    "The report is longer than the model can read. Only the first part was used — read the full text.",

  // history
  "history.title": "History",
  "history.lead": "Your saved cases, newest first. Open one to review it again, or delete it.",
  "history.search": "Search by image file name…",
  "history.filter": "Review flags",
  "history.all": "All cases",
  "history.flagged": "With review flags",
  "history.clear": "No review flags",
  "history.noMatch": "No cases match.",
  "history.empty": "No cases yet.",
  "history.start": "Start a new case",
  "history.loadError": "Could not load the history.",
  "history.image": "Image: {label}",
  "history.imageRejected": "Image not analysed (CEUS or Doppler)",
  "history.noReport": "No report",
  "history.reportUnavailable": "Report not analysed",
  "history.reportSame": "Report · same examination",
  "history.reportSeparate": "Report · not compared",
  "history.flags": "{n} review flags",
  "history.oneFlag": "1 review flag",
  "history.noFlags": "No review flags",
  "history.previous": "Previous",
  "history.next": "Next",
  "history.range": "{from}–{to} of {total}",

  // about
  "about.back": "Back",
  "about.server": "On this server",
  "about.loaded": "Loaded",
  "about.ready": "Ready, loads on first use",
  "about.unavailable": "Not available",
  "about.skipped": "A model that is not available is skipped: its part of a case says it was not analysed.",
  "new.deidentified": "The image and report are synthetic or de-identified: no names, IDs or dates of a real patient.",
  "new.needDeidentified": "Confirm that the data has no patient identifiers.",
  "history.expires": "Deleted automatically on {date}",
  "nav.account": "Account",
  "account.title": "Your account",
  "account.lead": "Your data on this research server: download it, or delete the account with everything in it.",
  "account.name": "Name",
  "account.email": "E-mail",
  "account.since": "Member since",
  "account.exportTitle": "Download your data",
  "account.exportText": "A zip file with your account, every case (review, report, inference records and image) and your old predictions.",
  "account.export": "Download (.zip)",
  "account.deleteTitle": "Delete the account",
  "account.deleteText": "Deletes the account and all its cases, images, reports and records. This cannot be undone.",
  "account.password": "Type your password to confirm",
  "account.delete": "Delete my account",
  "account.wrongPassword": "Wrong password.",
  "account.role": "Role",
  "account.signOutAll": "Sign out on every device",
  "account.signOutAllText": "Ends every session of this account at once, on this and other devices.",
  "role.DOCTOR": "Doctor",
  "role.COORDINATOR": "Coordinator",
  "role.PATIENT": "Patient",
  "role.SYSTEM_ADMIN": "System administrator",
} as const;

export type Key = keyof typeof en;

const ar: Record<Key, string> = {
  "app.badge": "نموذج بحثي أولي",
  "nav.new": "حالة جديدة",
  "nav.history": "السجل",
  "nav.about": "عن النموذج",
  "nav.main": "القائمة الرئيسية",
  "auth.signOut": "تسجيل الخروج",
  "lang.switch": "English",
  "lang.switchLabel": "Show the site in English",
  "disclaimer.strong": "نموذج بحثي — ليس تشخيصًا.",
  "disclaimer.rest": "لا تستخدمه لتأكيد أو استبعاد سرطان الكبد (HCC).",
  "common.loading": "جارٍ التحميل…",
  "common.error": "حدث خطأ ما.",

  "auth.intro":
    "أداة بحثية تقرأ صورة ألتراساوند واحدة للكبد، ومعها تقرير الأشعة من نفس الفحص إن وُجد. تعرض ما وجده كل نموذج، ومن أين في التقرير جاءت كل معلومة، وما الذي يحتاج إلى مراجعة.",
  "auth.point1": "الصورة: يشبه HCC أو يشبه الورم الوعائي (hemangioma)، لآفة معروف وجودها",
  "auth.point2": "التقرير: هل ذُكرت آفة، وكم عددها",
  "auth.point3": "تنبيهات مراجعة لكل ما يحتاج إلى فحص، وحدود النماذج المعروفة",
  "auth.signIn": "تسجيل الدخول",
  "auth.createAccount": "إنشاء حساب",
  "auth.create": "إنشاء الحساب",
  "auth.wait": "لحظة من فضلك…",
  "auth.name": "الاسم بالكامل",
  "auth.email": "البريد الإلكتروني",
  "auth.password": "كلمة المرور",
  "auth.passwordHint": "8 أحرف على الأقل، منها حرف ورقم.",
  "auth.weak": "استخدم 8 أحرف على الأقل، منها حرف ورقم.",
  "auth.haveAccount": "لديك حساب بالفعل؟",
  "auth.newHere": "مستخدم جديد؟",
  "auth.wrong": "البريد الإلكتروني أو كلمة المرور غير صحيحة.",
  "auth.exists": "يوجد حساب بهذا البريد الإلكتروني بالفعل. سجّل الدخول بدلًا من ذلك.",
  "auth.badEmail": "أدخل بريدًا إلكترونيًا صحيحًا، مثل name@example.com.",

  "new.title": "حالة جديدة",
  "new.lead":
    "أضف صورة ألتراساوند واحدة من نوع B-mode، ومعها تقرير الأشعة من نفس الفحص إن وُجد. لا تُدخل أسماء المرضى أو أرقامهم التعريفية.",
  "new.step1": "صورة الألتراساوند",
  "new.step2": "تقرير الأشعة",
  "new.optional": "(اختياري)",
  "new.drop": "اسحب الصورة وأفلتها هنا",
  "new.dropHint": "JPG أو PNG · صور B-mode فقط (وليس CEUS أو Doppler)",
  "new.choose": "اختيار ملف",
  "new.camera": "التقاط صورة",
  "new.pasteHint": "يمكنك أيضًا لصق صورة (Ctrl+V).",
  "new.cameraNote":
    "استخدم ملف الصورة المحفوظ من الجهاز كلما أمكن. تصوير الشاشة أو الورق يُفقد الصورة تفاصيل، وقد تُظهر الفحوص أدناه تنبيهًا بذلك.",
  "new.change": "تغيير الصورة",
  "new.remove": "إزالة",
  "new.selected": "الصورة المختارة",
  "new.dropLabel": "اسحب صورة وأفلتها أو اختر ملفًا",
  "new.reportLabel": "الصق نص التقرير، أو ارفع ملف ⁦.txt⁩",
  "new.uploadTxt": "رفع ملف ⁦.txt⁩",
  "new.clear": "مسح",
  "new.txtOnly": "ارفع ملف ⁦.txt⁩، أو الصق نص التقرير.",
  "new.reportTooLong": "التقرير أطول من {max} حرف.",
  "new.tooLarge": "حجم الملف أكبر من {max} ميجابايت. ارفع صورة JPG أو PNG أصغر.",
  "new.wrongFile": "تعذّر استخدام هذا الملف. ارفع صورة JPG أو PNG.",
  "new.nothingAnalysed": "لم يُحلَّل أي شيء.",
  "new.sameExam": "هل هذه الصورة وهذا التقرير من نفس الفحص؟",
  "new.sameExamHint": "اختر هذا فقط إن كنت متأكدًا. بدونه تُعرض النتيجتان منفصلتين دون مقارنة بينهما.",
  "new.analyse": "حلّل",
  "new.needImage": "أضف صورة أولًا.",
  "new.needChecks": "انتظر حتى تنتهي فحوص الصورة.",
  "new.needFix": "لا يمكن تحليل هذه الصورة. اختر صورة أخرى.",
  "new.needLiver": "أكّد أن الصورة تُظهر الكبد.",
  "new.saved": "تُحفظ الحالة في سجلك، ويمكنك حذفها في أي وقت.",
  "new.analysing": "جارٍ تحليل الصورة…",
  "new.analysingBoth": "جارٍ تحليل الصورة والتقرير…",
  "new.noResultYet": "لن تظهر أي نتيجة قبل اكتمال التحليل.",
  "new.failed": "لم يكتمل التحليل، لذلك لا تظهر أي نتيجة.",
  "new.stillHere": "صورتك وتقريرك ما زالا هنا.",
  "new.tryAgain": "حاول مرة أخرى",
  "new.back": "العودة إلى الحالة",

  "camera.title": "التقاط صورة",
  "camera.capture": "التقاط",
  "camera.cancel": "إلغاء",
  "camera.denied": "تعذّر فتح الكاميرا. اسمح بالوصول إلى الكاميرا، أو اختر ملفًا بدلًا من ذلك.",
  "camera.starting": "جارٍ فتح الكاميرا…",

  "checks.title": "فحوص الصورة",
  "checks.running": "جارٍ فحص الصورة قبل التحليل…",
  "checks.done": "انتهت الفحوص.",
  "checks.failed": "تعذّر تشغيل فحوص الصورة.",
  "checks.retry": "أعد تشغيل الفحوص",
  "checks.heuristic": "تقديري",
  "checks.heuristicHint": "تقدير من قياسات بسيطة للصورة، وليس نموذجًا. قد يخطئ.",
  "checks.pending": "جارٍ الفحص…",
  "checks.status.pass": "سليم",
  "checks.status.warn": "يحتاج مراجعة",
  "checks.status.fail": "غير مقبول",
  "checks.status.manual": "يحتاج تأكيدك",
  "check.file": "نوع الملف",
  "check.resolution": "مقاس الصورة",
  "check.colour": "نوع الصورة (B-mode)",
  "check.sharpness": "الوضوح",
  "check.exposure": "الإضاءة والتباين",
  "check.layout": "إطار الألتراساوند",
  "check.liver": "العضو الظاهر",
  "check.file.pass": "صورة {format}، بمقاس {width} × {height} بكسل.",
  "check.file.fail": "تعذّر استخدام هذا الملف. ارفع صورة JPG أو PNG.",
  "check.resolution.pass": "المقاس كافٍ للنموذج.",
  "check.resolution.warn": "الصورة صغيرة، وقد تضيع بعض التفاصيل.",
  "check.resolution.fail": "الصورة صغيرة جدًا. استخدم الملف الأصلي من جهاز الأشعة، بمقاس 128 بكسل على الأقل لكل جانب.",
  "check.colour.pass": "الصورة رمادية كما في صور B-mode، ولا توجد ألوان Doppler.",
  "check.colour.fail": "توجد ألوان في الصورة، فهي تبدو صورة Doppler أو CEUS. النموذج يقبل صور B-mode الرمادية فقط.",
  "check.sharpness.pass": "لا يوجد تشويش واضح.",
  "check.sharpness.warn": "تبدو الصورة مشوشة أو غير حادة. استخدم الصورة الأصلية المحفوظة إن أمكن.",
  "check.sharpness.fail":
    "الصورة مشوشة جدًا ولا يمكن للنموذج تحليلها. ارفع الإطار الأصلي المحفوظ، وليس صورة للشاشة أو نسخة مصغّرة.",
  "check.exposure.pass": "الإضاءة والتباين مناسبان.",
  "check.exposure.warn": "الصورة شديدة الإظلام أو شديدة السطوع، أو تباينها ضعيف.",
  "check.layout.pass":
    "تبدو إطار ألتراساوند. هذا الفحص لا يستطيع التمييز بين الألتراساوند والأشعة المقطعية أو الرنين بشكل مؤكد.",
  "check.layout.warn":
    "يبدو الإطار مكبَّرًا أو مقصوصًا (لا توجد خلفية المسح في الأركان)، أو توجد صورتان متجاورتان. ارفع إطار B-mode كاملًا وواحدًا إن أمكن. وقد لا تكون الصورة ألتراساوند أصلًا.",
  "check.layout.fail":
    "لا تبدو هذه صورة ألتراساوند B-mode: فيها مساحات ملساء أو بيضاء كبيرة كما في الصور الفوتوغرافية أو المستندات أو لقطات الشاشة أو الأشعة السينية. ارفع صورة المسح نفسها.",
  "check.liver.manual": "لا يوجد هنا نموذج يتحقق من العضو الظاهر في الصورة.",
  "check.liver.confirm": "أؤكد أن هذه الصورة تُظهر الكبد",

  "case.title": "مراجعة الحالة",
  "case.saved": "حالة محفوظة · {date}",
  "case.close": "إغلاق الحالة",
  "case.delete": "حذف الحالة",
  "case.deleteConfirm": "حذف هذه الحالة بصورتها وتقريرها؟",
  "case.deleteYes": "حذف",
  "case.keep": "إبقاء",
  "case.loading": "جارٍ تحميل الحالة…",
  "case.backToHistory": "العودة إلى السجل",
  "case.loadError": "تعذّر تحميل الحالة.",
  "case.footNote": "حذف هذه الحالة يزيل صورتها وتقريرها من سجلك.",
  "case.parts": "أجزاء الحالة",
  "case.tabImage": "الصورة",
  "case.tabReport": "التقرير",
  "banner.none": "لا توجد تنبيهات مراجعة لهذه الحالة.",
  "banner.confirmed": "تم التأكيد على أن الصورة والتقرير من نفس الفحص.",
  "banner.flag": "تنبيه مراجعة:",
  "banner.count": "{n} تنبيهات مراجعة:",
  "banner.one": "تنبيه مراجعة واحد:",
  "banner.goTo": "انتقل إلى الحقل",
  "banner.separateStrong": "تُعرض نتيجتا الصورة والتقرير منفصلتين.",
  "banner.separate": "لم يتم التأكيد على أنهما من نفس الفحص، لذلك لا تتم المقارنة بينهما.",

  "image.title": "الصورة",
  "image.resultLabel": "نتيجة الصورة · نموذج بحثي",
  "image.classified": "صنّف النموذج البحثي هذه الصورة على أنها {label}.",
  "image.label.HCC-like": "تشبه HCC",
  "image.label.hemangioma-like": "تشبه الورم الوعائي (hemangioma)",
  "image.rejected": "لم تُحلَّل: تبدو هذه صورة CEUS أو Doppler. النموذج يقبل صور B-mode فقط.",
  "image.assumes": "يفترض هذا النموذج وجود آفة. لا يكتشف الآفات ولا يؤكد أن الكبد سليم.",
  "image.another": "رفع صورة أخرى",
  "image.details": "التفاصيل",
  "image.model": "النموذج: {details}",
  "image.aboutLink": "عن النموذج: بيانات التدريب والنتائج والحدود المعروفة",
  "image.bmode": "صورة B-mode",
  "image.plain": "صورة",
  "image.alt": "صورة الألتراساوند لهذه الحالة",
  "image.loading": "جارٍ تحميل الصورة…",
  "zoom.in": "تكبير",
  "zoom.out": "تصغير",
  "zoom.reset": "ملاءمة الصورة",
  "zoom.hint": "مرّر العجلة أو بإصبعين للتكبير · اسحب للتحريك · انقر مرتين للتكبير",
  "zoom.region": "صورة الألتراساوند. استخدم + و − للتكبير والتصغير، والأسهم للتحريك.",

  "report.title": "التقرير",
  "report.none": "لم يُضف تقرير. تظهر نتيجة الصورة فقط.",
  "report.add": "إضافة تقرير",
  "report.original": "نص التقرير الأصلي",
  "report.fields": "حقول التقرير · مستخرجة",
  "report.unavailable": "قارئ التقارير غير متاح على هذا الخادم، لذلك لم يُحلَّل التقرير.",
  "report.fromReport": "من التقرير:",
  "report.highlighted": "مظلّل في النص أعلاه",
  "report.pipelineFlag": "تنبيه من النظام: {code}",
  "field.lesion_mentioned": "ذكر الآفة",
  "field.lesion_count": "عدد الآفات",
  "field.report": "التقرير",
  "field.image": "الصورة",
  "mention.yes": "نعم",
  "mention.no": "لا",
  "mention.inferred": "مستنتج من التقرير كاملًا — اقرأ نص التقرير",
  "mention.stated_absent": "يذكر التقرير عدم وجود آفة",
  "mention.unclear": "غير واضح في التقرير",
  "mention.unclear.detail": "الصياغة لا تحدد بوضوح هل توجد آفة أم لا. اقرأ نص التقرير.",
  "mention.not_mentioned": "لم يُذكر في التقرير",
  "mention.not_mentioned.detail": "لا يحدد التقرير هل توجد آفة أم لا. وهذا ليس مثل «لا توجد آفة».",
  "count.not_stated": "غير مذكور في التقرير",
  "count.not_shown": "لا يُعرض",
  "count.estimated.detail": "لا توجد جملة تذكر العدد، وقدّره نموذج التقرير. اقرأ نص التقرير.",
  "note.lesion_mentioned": "حُلّلت الصورة على أنها تحتوي على آفة، والتقرير لا يذكر أي آفة.",
  "flag.report_no_lesion_image_lesion":
    "يذكر التقرير عدم وجود آفة، لكن الصورة حُلّلت على أنها تحتوي على آفة. راجع الاثنين، ولا يُفضَّل أيٌّ منهما على الآخر.",
  "flag.presence_count_conflict": "الحقول المستخرجة لا تتفق مع بعضها. اقرأ نص التقرير.",
  "flag.count_abstained": "تعذّرت قراءة العدد من التقرير. اقرأ نص التقرير.",
  "flag.unquantified_count_from_c3": "يصف التقرير آفات دون ذكر عددها (مثل «multiple»). لا يُعرض عدد — اقرأ نص التقرير.",
  "flag.empty_liver_text": "لا يحتوي التقرير على نتائج خاصة بالكبد. لا تُعرض حقول التقرير.",
  "flag.truncated_input": "التقرير أطول مما يستطيع النموذج قراءته، فاستُخدم الجزء الأول فقط — اقرأ النص كاملًا.",

  "history.title": "السجل",
  "history.lead": "حالاتك المحفوظة، الأحدث أولًا. افتح أي حالة لمراجعتها مرة أخرى أو لحذفها.",
  "history.search": "ابحث باسم ملف الصورة…",
  "history.filter": "تنبيهات المراجعة",
  "history.all": "كل الحالات",
  "history.flagged": "بها تنبيهات مراجعة",
  "history.clear": "بدون تنبيهات مراجعة",
  "history.noMatch": "لا توجد حالات مطابقة.",
  "history.empty": "لا توجد حالات بعد.",
  "history.start": "ابدأ حالة جديدة",
  "history.loadError": "تعذّر تحميل السجل.",
  "history.image": "الصورة: {label}",
  "history.imageRejected": "لم تُحلَّل الصورة (CEUS أو Doppler)",
  "history.noReport": "بدون تقرير",
  "history.reportUnavailable": "لم يُحلَّل التقرير",
  "history.reportSame": "تقرير · نفس الفحص",
  "history.reportSeparate": "تقرير · بدون مقارنة",
  "history.flags": "{n} تنبيهات مراجعة",
  "history.oneFlag": "تنبيه مراجعة واحد",
  "history.noFlags": "بدون تنبيهات",
  "history.previous": "السابق",
  "history.next": "التالي",
  "history.range": "⁦{from}–{to}⁩ من {total}",

  "about.back": "رجوع",
  "about.server": "على هذا الخادم",
  "about.loaded": "محمّل",
  "about.ready": "جاهز، يُحمَّل عند أول استخدام",
  "about.unavailable": "غير متاح",
  "about.skipped": "النموذج غير المتاح يتم تخطيه: يذكر الجزء الخاص به في الحالة أنه لم يُحلَّل.",
  "new.deidentified": "الصورة والتقرير مُصطنعان أو مُجهَّلا الهوية: لا أسماء ولا أرقام هوية ولا تواريخ لمريض حقيقي.",
  "new.needDeidentified": "أكّد أن البيانات لا تحتوي على أي بيانات تعريفية للمريض.",
  "history.expires": "تُحذف تلقائيًا في {date}",
  "nav.account": "الحساب",
  "account.title": "حسابك",
  "account.lead": "بياناتك على هذا الخادم البحثي: نزّلها، أو احذف الحساب بكل ما فيه.",
  "account.name": "الاسم",
  "account.email": "البريد الإلكتروني",
  "account.since": "عضو منذ",
  "account.exportTitle": "تنزيل بياناتك",
  "account.exportText": "ملف zip فيه حسابك وكل حالة (المراجعة والتقرير وسجلات الاستدلال والصورة) وتنبؤاتك القديمة.",
  "account.export": "تنزيل (.zip)",
  "account.deleteTitle": "حذف الحساب",
  "account.deleteText": "يحذف الحساب وكل حالاته وصوره وتقاريره وسجلاته. لا يمكن التراجع عن ذلك.",
  "account.password": "اكتب كلمة المرور للتأكيد",
  "account.delete": "احذف حسابي",
  "account.wrongPassword": "كلمة المرور غير صحيحة.",
  "account.role": "الدور",
  "account.signOutAll": "تسجيل الخروج من كل الأجهزة",
  "account.signOutAllText": "ينهي كل جلسات هذا الحساب فورًا، على هذا الجهاز وغيره.",
  "role.DOCTOR": "طبيب",
  "role.COORDINATOR": "منسّق",
  "role.PATIENT": "مريض",
  "role.SYSTEM_ADMIN": "مسؤول النظام",
};

const DICTS: Record<Lang, Record<Key, string>> = { en, ar };

export function translate(lang: Lang, key: Key, vars?: Record<string, string | number>): string {
  let text = DICTS[lang][key] ?? en[key];
  if (vars) for (const [k, v] of Object.entries(vars)) text = text.replaceAll(`{${k}}`, String(v));
  return text;
}

/** True when a key exists, for codes that come from the API (flags, checks). */
export function hasKey(key: string): key is Key {
  return key in en;
}

interface I18n {
  lang: Lang;
  dir: "ltr" | "rtl";
  setLang: (lang: Lang) => void;
  t: (key: Key, vars?: Record<string, string | number>) => string;
  dateTime: (iso: string) => string;
}

const I18nContext = createContext<I18n | null>(null);

function initialLang(): Lang {
  const saved = typeof localStorage !== "undefined" ? localStorage.getItem(LANG_KEY) : null;
  if (saved === "en" || saved === "ar") return saved;
  return typeof navigator !== "undefined" && navigator.language?.startsWith("ar") ? "ar" : "en";
}

export function I18nProvider({ children, lang: fixed }: { children: ReactNode; lang?: Lang }) {
  const [lang, setLangState] = useState<Lang>(() => fixed ?? initialLang());
  const dir = lang === "ar" ? "rtl" : "ltr";

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = dir;
  }, [lang, dir]);

  const setLang = useCallback((next: Lang) => {
    localStorage.setItem(LANG_KEY, next);
    setLangState(next);
  }, []);

  const value = useMemo<I18n>(
    () => ({
      lang,
      dir,
      setLang,
      t: (key, vars) => translate(lang, key, vars),
      dateTime: (iso) => {
        // The API stores UTC; SQLite drops the zone, so a bare timestamp is UTC.
        const value = /[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`;
        return new Date(value).toLocaleString(lang === "ar" ? "ar-EG-u-nu-latn" : "en", {
          dateStyle: "medium",
          timeStyle: "short",
        });
      },
    }),
    [lang, dir, setLang],
  );
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18n {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n outside I18nProvider");
  return ctx;
}
