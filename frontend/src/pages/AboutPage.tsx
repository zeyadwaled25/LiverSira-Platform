import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type ModelInfo } from "../api";
import { useI18n, type Lang } from "../i18n";
import { InfoNote } from "../components/FlagBox";
import { BlockedIcon, CheckIcon, FlagIcon, WarningIcon } from "../components/Icons";

// The model card in the words of the MVP-1 design, in both languages.
const CONTENT: Record<
  Lang,
  {
    title: string;
    lead: string;
    imageModel: string;
    does: string;
    doesItems: string[];
    doesNot: string;
    doesNotItems: string[];
    results: string;
    columns: [string, string, string];
    rows: [string, string, string][];
    dataset: string;
    limitsTitle: string;
    limits: [string, string][];
    reader: string;
    readerText: string;
    readerItems: string[];
    versions: string;
    versionRows: [string, string][];
  }
> = {
  en: {
    title: "About the model",
    lead: "Two research models read each case: one for the image, one for the report. Neither gives a diagnosis. This page says what each was trained on, how it did on research data, and where it fails.",
    imageModel: "Image model",
    does: "What it does",
    doesItems: [
      "Sorts one B-mode image of a liver lesion into HCC-like or hemangioma-like.",
      "Rejects clear CEUS and Doppler images with a colour check.",
    ],
    doesNot: "What it does not do",
    doesNotItems: [
      "It does not find lesions. It assumes one is there.",
      "It cannot say a liver is normal, and knows no lesion types besides these two.",
    ],
    results: "Results on research data · test set, 257 images from 74 patients",
    columns: ["Measure", "Result", "95% interval"],
    rows: [
      ["HCC images labelled HCC-like", "96.1% (122 of 127)", "90.8% – 100%"],
      ["Hemangioma images labelled hemangioma-like", "98.5% (128 of 130)", "96.9% – 100%"],
      ["Patients sorted correctly", "74 of 74", "small test set; lower bound about 91–93%"],
    ],
    dataset:
      "One dataset (SMC-LUD, Samsung Medical Center, Korea), one split, no external test. Not yet tested on Egyptian patients or scanners.",
    limitsTitle: "Known limits — read before you rely on a result",
    limits: [
      [
        "It may be reading the source, not the lesion.",
        "All HCC images came from one source and all hemangioma images from another. The image corners alone separate the two classes (AUC 0.973).",
      ],
      [
        "Its attention is not on the lesion.",
        "Heat maps fall mostly on the edge of the scan fan, at chance level inside the lesion box. That is why no heat map is shown.",
      ],
      ["Its scores sit near 0 or 1.", "They do not show how sure a doctor should be, so no score is shown."],
      [
        "Image shape still matters.",
        "Changing only the shape of the image flipped 11.3% of results; the target was under 10%.",
      ],
      ["The two classes were confirmed differently:", "HCC by pathology, hemangioma by imaging."],
      ["No “uncertain” output yet.", "The uncertain result is a planned behaviour, not a model output."],
    ],
    reader: "Report reader",
    readerText:
      "Reads an English radiology report and fills two fields: whether a lesion is mentioned, and how many. Each value shows the sentence it came from. The report is processed inside the system and is not sent to outside AI services.",
    readerItems: [
      "It was built on generated CT report text (AbdomenAtlas 3.0 Mini, 9,262 reports), not on real ultrasound reports.",
      "“Multiple lesions” with no number gives no count.",
      "Telling “not mentioned” apart from “the report says no lesion” is required before release and is not finished yet.",
    ],
    versions: "Versions",
    versionRows: [
      ["Image model", "CV C2 · ensemble of 3 seeds · v1 preprocessing (224 square) · image threshold 0.362"],
      ["Report reader", "NLP release 1.0.0 · pipeline 1.2.0 · parser v1.2.0"],
      ["Data", "SMC-LUD, 5,385 B-mode images · non-commercial research use"],
    ],
  },
  ar: {
    title: "عن النموذج",
    lead: "يقرأ كل حالة نموذجان بحثيان: واحد للصورة وواحد للتقرير. لا يعطي أيٌّ منهما تشخيصًا. توضح هذه الصفحة على أي بيانات تدرّب كل نموذج، وكيف كان أداؤه على البيانات البحثية، وأين يخطئ.",
    imageModel: "نموذج الصورة",
    does: "ماذا يفعل",
    doesItems: [
      "يصنّف صورة B-mode واحدة لآفة في الكبد إلى: تشبه HCC أو تشبه الورم الوعائي (hemangioma).",
      "يرفض صور CEUS و Doppler الواضحة عن طريق فحص الألوان.",
    ],
    doesNot: "ما لا يفعله",
    doesNotItems: [
      "لا يكتشف الآفات، بل يفترض وجود آفة.",
      "لا يستطيع أن يقول إن الكبد سليم، ولا يعرف أنواع آفات غير هذين النوعين.",
    ],
    results: "النتائج على البيانات البحثية · مجموعة الاختبار: 257 صورة من 74 مريضًا",
    columns: ["المقياس", "النتيجة", "فترة الثقة 95%"],
    rows: [
      ["صور HCC التي صُنّفت «تشبه HCC»", "96.1% (122 من 127)", "90.8% – 100%"],
      ["صور الورم الوعائي التي صُنّفت «تشبه الورم الوعائي»", "98.5% (128 من 130)", "96.9% – 100%"],
      ["المرضى الذين صُنّفوا صحيحًا", "74 من 74", "مجموعة اختبار صغيرة؛ الحد الأدنى نحو 91–93%"],
    ],
    dataset:
      "مجموعة بيانات واحدة (SMC-LUD، مركز سامسونج الطبي، كوريا)، وتقسيم واحد، ودون اختبار خارجي. لم يُختبر بعد على مرضى أو أجهزة مصرية.",
    limitsTitle: "الحدود المعروفة — اقرأها قبل أن تعتمد على أي نتيجة",
    limits: [
      [
        "قد يقرأ مصدر الصورة لا الآفة.",
        "كل صور HCC جاءت من مصدر واحد وكل صور الورم الوعائي من مصدر آخر. زوايا الصورة وحدها تكفي للتفريق بين الفئتين (AUC 0.973).",
      ],
      [
        "انتباهه ليس على الآفة.",
        "خرائط الحرارة تقع غالبًا على حافة مروحة المسح، وداخل مربع الآفة لا تزيد عن الصدفة. لهذا لا تُعرض خريطة حرارة.",
      ],
      ["درجاته قريبة من 0 أو 1.", "لا توضح مدى الثقة التي يجب أن يضعها الطبيب، لذلك لا تُعرض أي درجة."],
      ["شكل الصورة ما زال مؤثرًا.", "تغيير شكل الصورة فقط قلب 11.3% من النتائج، والهدف كان أقل من 10%."],
      ["تم تأكيد الفئتين بطريقتين مختلفتين:", "HCC بالباثولوجي، والورم الوعائي بالتصوير."],
      ["لا توجد نتيجة «غير مؤكد» بعد.", "النتيجة غير المؤكدة سلوك مخطط له، وليست من مخرجات النموذج."],
    ],
    reader: "قارئ التقارير",
    readerText:
      "يقرأ تقرير أشعة باللغة الإنجليزية ويملأ حقلين: هل ذُكرت آفة، وكم عددها. كل قيمة تُظهر الجملة التي أُخذت منها. يُعالَج التقرير داخل النظام ولا يُرسل إلى أي خدمات ذكاء اصطناعي خارجية.",
    readerItems: [
      "بُني على نصوص تقارير أشعة مقطعية مولَّدة (AbdomenAtlas 3.0 Mini، 9,262 تقريرًا)، وليس على تقارير ألتراساوند حقيقية.",
      "عبارة «multiple lesions» بدون رقم لا تعطي عددًا.",
      "التفريق بين «لم يُذكر» و«يذكر التقرير عدم وجود آفة» مطلوب قبل الإصدار ولم يكتمل بعد.",
    ],
    versions: "الإصدارات",
    versionRows: [
      ["نموذج الصورة", "CV C2 · ensemble of 3 seeds · v1 preprocessing (224 square) · image threshold 0.362"],
      ["قارئ التقارير", "NLP release 1.0.0 · pipeline 1.2.0 · parser v1.2.0"],
      ["البيانات", "SMC-LUD, 5,385 B-mode images · non-commercial research use"],
    ],
  },
};

function ServerStatus() {
  const { t } = useI18n();
  const [models, setModels] = useState<ModelInfo[] | null>(null);
  useEffect(() => {
    api
      .models()
      .then(setModels)
      .catch(() => setModels([]));
  }, []);
  if (!models || models.length === 0) return null;
  return (
    <section className="card">
      <h2>{t("about.server")}</h2>
      <ul className="status-list">
        {models.map((m) => (
          <li key={m.name}>
            <bdi>{m.task}</bdi>
            <span className="tag">
              {m.available ? (m.loaded ? t("about.loaded") : t("about.ready")) : t("about.unavailable")}
            </span>
          </li>
        ))}
      </ul>
      {models.some((m) => !m.available) && <InfoNote>{t("about.skipped")}</InfoNote>}
    </section>
  );
}

/** The model versions as the server reads them from the AI package's frozen files (audit F-08). */
function useServerVersions(rows: [string, string][]): [string, string][] {
  const [models, setModels] = useState<ModelInfo[] | null>(null);
  useEffect(() => {
    api
      .models()
      .then(setModels)
      .catch(() => setModels([]));
  }, []);
  const label = (kind: "cv" | "nlp") => models?.find((m) => m.kind === kind)?.version_label;
  const [image, report, ...rest] = rows;
  return [[image[0], label("cv") ?? image[1]], [report[0], label("nlp") ?? report[1]], ...rest];
}

export default function AboutPage() {
  const navigate = useNavigate();
  const { t, lang } = useI18n();
  const c = CONTENT[lang];
  const versionRows = useServerVersions(c.versionRows);
  // The headline numbers, from the results table: [measure, result].
  const tiles = c.rows.map(([measure, result]) => ({ measure, value: result.split(" ")[0], detail: result }));
  return (
    <div className="page about">
      <header className="about-hero">
        <h1>{c.title}</h1>
        <p className="lead">{c.lead}</p>
      </header>

      <section className="stat-grid three" aria-label={c.results}>
        {tiles.map((tile) => (
          <div key={tile.measure} className="card stat static">
            <span className="stat-value" dir="ltr">
              {tile.value}
            </span>
            <span className="stat-label">{tile.measure}</span>
            <span className="muted small" dir="auto">
              <bdi>{tile.detail}</bdi>
            </span>
          </div>
        ))}
      </section>

      <div className="about-grid">
        <section className="card">
          <h2>{c.imageModel}</h2>
          <h3>{c.does}</h3>
          <ul className="icon-list ok">
            {c.doesItems.map((item) => (
              <li key={item}>
                <CheckIcon /> <span>{item}</span>
              </li>
            ))}
          </ul>
          <h3>{c.doesNot}</h3>
          <ul className="icon-list no">
            {c.doesNotItems.map((item) => (
              <li key={item}>
                <BlockedIcon /> <span>{item}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="card">
          <h2>{c.reader}</h2>
          <p>{c.readerText}</p>
          <ul className="icon-list warn">
            {c.readerItems.map((item) => (
              <li key={item}>
                <FlagIcon /> <span>{item}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="card about-card">
        <h2>{c.results}</h2>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                {c.columns.map((col) => (
                  <th key={col}>{col}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {c.rows.map(([m, r, ci]) => (
                <tr key={m}>
                  <td>{m}</td>
                  <td className="num">
                    <bdi>{r}</bdi>
                  </td>
                  <td className="num">
                    <bdi>{ci}</bdi>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <InfoNote>{c.dataset}</InfoNote>
      </section>

      <section className="about-card">
        <h2 className="section-title">{c.limitsTitle}</h2>
        <div className="limit-grid">
          {c.limits.map(([title, text]) => (
            <div key={title} className="card limit">
              <WarningIcon />
              <div>
                <strong>{title}</strong>
                <p className="muted small">{text}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      <div className="about-grid">
        <section className="card">
          <h2>{c.versions}</h2>
          <dl className="versions">
            {versionRows.map(([k, v]) => (
              <div key={k} className="version-row">
                <dt>{k}</dt>
                <dd dir="ltr">{v}</dd>
              </div>
            ))}
          </dl>
        </section>
        <ServerStatus />
      </div>

      <button type="button" className="btn" onClick={() => navigate(-1)}>
        {t("about.back")}
      </button>
    </div>
  );
}
