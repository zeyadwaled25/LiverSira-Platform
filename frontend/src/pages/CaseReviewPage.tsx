import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError, type Case, type CaseField, type ReviewState } from "../api";
import { useAuth } from "../auth";
import { useCaseDraft } from "../caseDraft";
import FlagBanner, { NotComparedNote } from "../components/FlagBanner";
import ImageCard from "../components/ImageCard";
import ReportCard from "../components/ReportCard";
import ReviewPanel from "../components/ReviewPanel";
import { hasKey, useI18n } from "../i18n";
import { InfoNote } from "../components/FlagBox";
import { Loading, SkeletonCard } from "../components/Skeleton";

type Tab = "image" | "report";

export default function CaseReviewPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { setFile, setReport, setSameExam, clear } = useCaseDraft();
  const { t, dateTime } = useI18n();
  const { user } = useAuth();
  const [data, setData] = useState<Case | null>(null);
  const [review, setReview] = useState<Promise<ReviewState> | undefined>(undefined);
  const [image, setImage] = useState<Blob | null>(null);
  const [src, setSrc] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("image");
  const [confirming, setConfirming] = useState(false);

  useEffect(() => {
    const caseId = Number(id);
    let url: string | null = null;
    let live = true;
    setData(null);
    setError(null);
    // The case, its image and its review state are asked for together, not one after another.
    const reviewState = api.review(caseId);
    reviewState.catch(() => {}); // the review panel shows this error, once it is on screen
    setReview(reviewState);
    api
      .getCase(caseId)
      .then((c) => live && setData(c))
      .catch((e) => live && setError(e instanceof ApiError ? e.message : t("case.loadError")));
    api
      .caseImage(caseId)
      .then((blob) => {
        if (!live) return;
        url = URL.createObjectURL(blob);
        setImage(blob);
        setSrc(url);
      })
      .catch(() => {});
    return () => {
      live = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps

  function closeCase() {
    clear();
    navigate("/new");
  }

  // Back to New case with this case's inputs, minus the part the user wants to replace.
  function reopen(keepImage: boolean) {
    if (!data) return;
    clear();
    if (keepImage && image) setFile(new File([image], data.image.input_name ?? "image", { type: image.type }));
    setReport(data.report?.text ?? "");
    setSameExam(data.same_exam);
    navigate("/new");
  }

  async function remove() {
    if (!data) return;
    await api.removeCase(data.id);
    navigate("/history");
  }

  function reveal(field: CaseField) {
    setTab(field === "image" ? "image" : "report");
  }

  if (error) {
    return (
      <div className="page">
        <h1>{t("case.title")}</h1>
        <section className="card state-card" role="alert">
          <p className="state-title">{error}</p>
          <Link to="/history" className="btn">
            {t("case.backToHistory")}
          </Link>
        </section>
      </div>
    );
  }
  if (!data) {
    return (
      <div className="page">
        <h1>{t("case.title")}</h1>
        <Loading label={t("case.loading")}>
          <div className="case-grid">
            <SkeletonCard lines={3} media />
            <SkeletonCard lines={6} />
          </div>
        </Loading>
      </div>
    );
  }

  // A linked patient's case another doctor filed: read only (the server refuses any change anyway).
  const mine = data.doctor_user_id === undefined || data.doctor_user_id === user?.id;
  return (
    <div className="page">
      <div className="page-head">
        <div>
          <div className="eyebrow">{t("case.saved", { date: dateTime(data.created_at) })}</div>
          <h1>{t("case.title")}</h1>
        </div>
        <div className="row">
          {!mine ? null : confirming ? (
            <>
              <span className="muted small">{t("case.deleteConfirm")}</span>
              <button type="button" className="btn small" onClick={remove}>
                {t("case.deleteYes")}
              </button>
              <button type="button" className="btn small ghost" onClick={() => setConfirming(false)}>
                {t("case.keep")}
              </button>
            </>
          ) : (
            <button type="button" className="btn ghost" onClick={() => setConfirming(true)}>
              {t("case.delete")}
            </button>
          )}
          <button type="button" className="btn" onClick={closeCase}>
            {t("case.close")}
          </button>
        </div>
      </div>

      <div className="case-top">
        {!mine && <InfoNote>{t("case.filedBy", { name: data.doctor_name ?? "" })}</InfoNote>}
        <InfoNote>{t("case.resultNote")}</InfoNote>
        <FlagBanner data={data} onReveal={reveal} />
        {data.report !== null && !data.same_exam && <NotComparedNote />}
        {data.same_exam && data.same_exam_basis && <InfoNote>{t("case.sameExamBasis")}</InfoNote>}
        <DeidentifiedNote data={data} />
      </div>

      <div className="case-tabs" role="tablist" aria-label={t("case.parts")}>
        {(["image", "report"] as const).map((part) => (
          <button
            key={part}
            role="tab"
            type="button"
            aria-selected={tab === part}
            className={tab === part ? "active" : ""}
            onClick={() => setTab(part)}
          >
            {part === "image" ? t("case.tabImage") : t("case.tabReport")}
          </button>
        ))}
      </div>

      <div className={`case-grid show-${tab}`}>
        <div className="case-col image-col">
          <ImageCard image={data.image} src={src} onAnotherImage={mine ? () => reopen(false) : undefined} />
        </div>
        <div className="case-col report-col">
          <ReportCard data={data} onAddReport={mine ? () => reopen(true) : undefined} />
        </div>
      </div>

      <ReviewPanel data={data} readOnly={!mine} load={review} />

      {mine && <p className="muted small foot-note">{t("case.footNote")}</p>}
    </div>
  );
}

/** What the server removed from the report automatically, so the doctor knows why "[NAME]" appears. */
function DeidentifiedNote({ data }: { data: Case }) {
  const { t } = useI18n();
  if (!data.deidentification) return null;
  const removed = Object.entries(data.deidentification.removed ?? {}).filter(([, n]) => n > 0);
  const parts = removed.map(([kind, n]) => {
    const key = `deid.${kind}`;
    return t("deid.item", { n, kind: hasKey(key) ? t(key) : kind });
  });
  return (
    <InfoNote>
      {removed.length > 0 && <>{t("deid.removed", { items: parts.join(t("deid.sep")) })} </>}
      {t("deid.burnedIn")}
    </InfoNote>
  );
}
