import { useCallback, useEffect, useRef, useState, type ChangeEvent, type DragEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, ApiError, type Patient } from "../api";
import { useAuth } from "../auth";
import { useCaseDraft } from "../caseDraft";
import { useI18n } from "../i18n";
import CameraDialog from "../components/CameraDialog";
import { SkeletonCard } from "../components/Skeleton";
import ImageChecks, { type ChecksState } from "../components/ImageChecks";
import PatientSummary from "../components/PatientSummary";
import { BlockedIcon, CameraIcon, CheckIcon, FileIcon, UploadIcon, WarningIcon, InfoIcon } from "../components/Icons";

const MAX_MB = 10;
const MAX_REPORT = 20000;
const IMAGE_TYPES = ["image/png", "image/jpeg"];

type Phase = { kind: "edit" } | { kind: "loading" } | { kind: "error"; message: string };

// Phones and tablets open their own camera app from a file input; elsewhere a camera dialog is used.
const coarsePointer = () => typeof window !== "undefined" && window.matchMedia?.("(pointer: coarse)").matches;
const hasCameraApi = () => typeof navigator !== "undefined" && !!navigator.mediaDevices?.getUserMedia;

export default function NewCasePage() {
  const navigate = useNavigate();
  const { t } = useI18n();
  const { draft, setFile, setReport, setSameExam, clear } = useCaseDraft();
  const [phase, setPhase] = useState<Phase>({ kind: "edit" });
  const [fileError, setFileError] = useState<string | null>(null);
  const [reportError, setReportError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [checks, setChecks] = useState<ChecksState | null>(null);
  const [cameraOpen, setCameraOpen] = useState(false);
  // Phase 2: a verified doctor may file the examination under a linked (synthetic) patient.
  const { can } = useAuth();
  const canUsePatients = can("patients:invite");
  const [patients, setPatients] = useState<Patient[]>([]);
  const [searchParams] = useSearchParams();
  const [patientId, setPatientId] = useState<number | null>(() => {
    const asked = Number(searchParams.get("patient"));
    return Number.isInteger(asked) && asked > 0 ? asked : null;
  });
  useEffect(() => {
    if (!canUsePatients) return;
    api
      .patients()
      .then((list) => setPatients(list.filter((p) => p.access)))
      .catch(() => setPatients([]));
  }, [canUsePatients]);
  const closeCamera = useCallback(() => setCameraOpen(false), []);
  // Aborted when the page goes away: stops waiting for a background analysis (the case is still saved).
  const leaving = useRef(new AbortController());
  useEffect(() => {
    const controller = new AbortController();
    leaving.current = controller;
    return () => controller.abort();
  }, []);
  const imageInput = useRef<HTMLInputElement>(null);
  const cameraInput = useRef<HTMLInputElement>(null);
  const textInput = useRef<HTMLInputElement>(null);

  const chooseImage = useCallback(
    (file: File | undefined | null) => {
      if (!file) return;
      if (!IMAGE_TYPES.includes(file.type) || file.size === 0) {
        setFileError(t("new.wrongFile"));
        return;
      }
      if (file.size > MAX_MB * 1024 * 1024) {
        setFileError(t("new.tooLarge", { max: MAX_MB }));
        return;
      }
      setFileError(null);
      setFile(file);
    },
    [setFile, t],
  );

  // Run the image checks whenever the image changes. Analysis waits for them.
  const runChecks = useCallback((file: File) => {
    let live = true;
    setChecks({ kind: "running" });
    api
      .validateImage(file)
      .then((result) => live && setChecks({ kind: "done", result }))
      .catch((e) => live && setChecks({ kind: "error", message: e instanceof ApiError ? e.message : String(e) }));
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    if (!draft.file) {
      setChecks(null);
      return;
    }
    return runChecks(draft.file);
  }, [draft.file, runChecks]);

  // Paste an image from the clipboard anywhere on this page.
  useEffect(() => {
    const onPaste = (e: ClipboardEvent) => {
      const item = [...(e.clipboardData?.files ?? [])].find((f) => f.type.startsWith("image/"));
      if (item) {
        e.preventDefault();
        chooseImage(new File([item], item.name || `pasted-${Date.now()}.png`, { type: item.type }));
      }
    };
    window.addEventListener("paste", onPaste);
    return () => window.removeEventListener("paste", onPaste);
  }, [chooseImage]);

  async function chooseText(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (!(file.type === "text/plain" || file.name.toLowerCase().endsWith(".txt"))) {
      setReportError(t("new.txtOnly"));
      return;
    }
    const text = await file.text();
    if (text.length > MAX_REPORT) {
      setReportError(t("new.reportTooLong", { max: MAX_REPORT.toLocaleString() }));
      return;
    }
    setReportError(null);
    setReport(text);
  }

  function drop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    chooseImage(e.dataTransfer.files[0]);
  }

  function openCamera() {
    if (coarsePointer() || !hasCameraApi()) cameraInput.current?.click();
    else setCameraOpen(true);
  }

  const checksDone = checks?.kind === "done";
  const checksOk = checks?.kind === "done" && checks.result.ok;
  // The organ check and the removal of identifiers are automatic: nothing to tick before analysing.
  const canAnalyse = !!draft.file && checksOk;
  const blocker = !draft.file
    ? t("new.needImage")
    : !checksDone
      ? t("new.needChecks")
      : !checksOk
        ? t("new.needFix")
        : null;

  async function analyse() {
    if (!draft.file || !canAnalyse) return;
    setPhase({ kind: "loading" });
    try {
      // The server answers at once and analyses in the background: this waits for it (the skeleton
      // below stays up), and stops waiting if the doctor leaves the page.
      const created = await api.createCase(draft.file, draft.report, draft.sameExam, patientId, leaving.current.signal);
      // The case is saved: the next New case starts empty. "Try again" and "Add a report" on Case
      // review refill the form from the saved case.
      clear();
      navigate(`/cases/${created.id}`);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      if (err instanceof ApiError && (err.status === 415 || err.status === 422)) {
        setFileError(err.status === 415 ? t("new.wrongFile") : err.message);
        setPhase({ kind: "edit" });
      } else {
        setPhase({ kind: "error", message: err instanceof ApiError ? err.message : t("common.error") });
      }
    }
  }

  if (phase.kind !== "edit") {
    return (
      <div className="page">
        <h1>{t("case.title")}</h1>
        {phase.kind === "loading" ? (
          <section className="card state-card" role="status" aria-live="polite">
            <p className="state-title">
              <span className="spinner" aria-hidden="true" />{" "}
              {draft.report.trim() ? t("new.analysingBoth") : t("new.analysing")}
            </p>
            <p className="muted">{t("new.noResultYet")}</p>
          </section>
        ) : null}
        {phase.kind === "loading" ? (
          <div className="case-grid skeleton-preview" aria-hidden="true">
            <SkeletonCard lines={3} media />
            <SkeletonCard lines={6} />
          </div>
        ) : (
          <section className="card state-card" role="alert">
            <p className="state-title">{t("new.failed")}</p>
            <p className="muted">{t("new.stillHere")}</p>
            <p className="muted small">{phase.message}</p>
            <div className="row">
              <button type="button" className="btn primary" onClick={analyse}>
                {t("new.tryAgain")}
              </button>
              <button type="button" className="btn" onClick={() => setPhase({ kind: "edit" })}>
                {t("new.back")}
              </button>
            </div>
          </section>
        )}
      </div>
    );
  }

  const hasReport = draft.report.trim().length > 0;
  const fromCamera = draft.file?.name.startsWith("camera-");
  return (
    <div className="page">
      <h1>{t("new.title")}</h1>
      <p className="lead">{t("new.lead")}</p>

      <div className="new-case-grid">
        <section className="card input-card" aria-labelledby="image-step">
          <h2 className="step" id="image-step">
            <span className="step-num">1</span> · {t("new.step1")}
          </h2>
          <div
            className={`dropzone${dragging ? " dragging" : ""}${draft.preview ? " filled" : ""}`}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={drop}
            onClick={() => imageInput.current?.click()}
            onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), imageInput.current?.click())}
            role="button"
            tabIndex={0}
            aria-label={
              draft.file ? `${t("new.selected")}: ${draft.file.name}. ${t("new.change")}` : t("new.dropLabel")
            }
          >
            {draft.preview ? (
              <>
                <img src={draft.preview} alt={t("new.selected")} decoding="async" />
                <span className="small">
                  <bdi>{draft.file?.name}</bdi> · {t("new.change")}
                </span>
              </>
            ) : (
              <>
                <span className="drop-icon">
                  <UploadIcon size={22} />
                </span>
                <strong>{t("new.drop")}</strong>
                <span className="muted small">{t("new.dropHint")}</span>
              </>
            )}
          </div>
          <input
            ref={imageInput}
            type="file"
            accept=".jpg,.jpeg,.png,image/png,image/jpeg"
            hidden
            data-testid="image-input"
            onChange={(e) => {
              chooseImage(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          <input
            ref={cameraInput}
            type="file"
            accept="image/*"
            capture="environment"
            hidden
            data-testid="camera-input"
            onChange={(e) => {
              chooseImage(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          <div className="row upload-actions">
            <button type="button" className="btn small" onClick={() => imageInput.current?.click()}>
              <FileIcon /> {t("new.choose")}
            </button>
            <button type="button" className="btn small" onClick={openCamera}>
              <CameraIcon /> {t("new.camera")}
            </button>
            {draft.file && (
              <button type="button" className="btn small ghost" onClick={() => setFile(null)}>
                {t("new.remove")}
              </button>
            )}
          </div>
          <p className="muted small hint-line">{t("new.pasteHint")}</p>
          {fromCamera && <p className="muted small hint-line">{t("new.cameraNote")}</p>}
          {fileError && (
            <div className="file-error" role="alert">
              <BlockedIcon />
              <div>
                <strong>{fileError}</strong>
                <p className="muted small">{t("new.nothingAnalysed")}</p>
              </div>
            </div>
          )}
          {draft.file && checks && <ImageChecks state={checks} onRetry={() => draft.file && runChecks(draft.file)} />}
        </section>

        <section className="card input-card" aria-labelledby="report-step">
          <h2 className="step" id="report-step">
            <span className="step-num">2</span> · {t("new.step2")} <span className="optional">{t("new.optional")}</span>
          </h2>
          <label className="muted small" htmlFor="report-text">
            {t("new.reportLabel")}
          </label>
          <textarea
            id="report-text"
            dir="ltr"
            lang="en"
            value={draft.report}
            onChange={(e) => setReport(e.target.value)}
            rows={8}
            maxLength={MAX_REPORT}
            placeholder={"FINDINGS: …\nIMPRESSION: …"}
          />
          <div className="row">
            <button type="button" className="btn small" onClick={() => textInput.current?.click()}>
              {t("new.uploadTxt")}
            </button>
            <input
              ref={textInput}
              type="file"
              accept=".txt,text/plain"
              hidden
              data-testid="text-input"
              onChange={chooseText}
            />
            {hasReport && (
              <button type="button" className="btn small ghost" onClick={() => setReport("")}>
                {t("new.clear")}
              </button>
            )}
          </div>
          {reportError && (
            <div className="file-error" role="alert">
              <BlockedIcon />
              <strong>{reportError}</strong>
            </div>
          )}
        </section>
      </div>

      {patientId !== null && patients.some((p) => p.id === patientId) && (
        // The patient's whole status (imaging, reports, labs, medicines, procedures) right under the
        // report, so the doctor reads the new examination against everything before it.
        <section className="card patient-summary-card" aria-labelledby="patient-summary-title">
          <div className="section-head">
            <h2 id="patient-summary-title">{t("rec.forNewCase")}</h2>
            <Link to={`/patients/${patientId}`} className="small">
              {t("rec.openRecord")}
            </Link>
          </div>
          <PatientSummary patientId={patientId} compact />
        </section>
      )}

      <section className="card action-card">
        <ul className="auto-list" aria-label={t("auto.title")}>
          <li>
            <CheckIcon /> <span>{t("auto.organ")}</span>
          </li>
          <li>
            <CheckIcon /> <span>{t("auto.deid")}</span>
          </li>
          <li className="warn">
            <WarningIcon /> <span>{t("auto.burnedIn")}</span>
          </li>
          <li className="info">
            <InfoIcon />{" "}
            <span>{hasReport ? (draft.sameExam ? t("auto.sameExam") : t("auto.separate")) : t("auto.noReport")}</span>
            {hasReport && (
              <button type="button" className="link-btn small" onClick={() => setSameExam(!draft.sameExam)}>
                {draft.sameExam ? t("auto.notSame") : t("auto.isSame")}
              </button>
            )}
          </li>
        </ul>
        {patients.length > 0 && (
          <label className="stack small">
            {t("new.patient")}
            <select
              value={patientId ?? ""}
              onChange={(e) => setPatientId(e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">{t("new.noPatient")}</option>
              {patients.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.public_ref} · {p.display_name}
                </option>
              ))}
            </select>
          </label>
        )}
        <div className="action-row">
          <button type="button" className="btn primary" disabled={!canAnalyse} onClick={analyse}>
            {t("new.analyse")}
          </button>
          {blocker && <span className="muted small">{blocker}</span>}
          <span className="muted small">{t("new.saved")}</span>
        </div>
      </section>

      {cameraOpen && (
        <CameraDialog
          onClose={closeCamera}
          onCapture={(file) => {
            setCameraOpen(false);
            chooseImage(file);
          }}
        />
      )}
    </div>
  );
}
