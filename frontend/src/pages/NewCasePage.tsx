import { useRef, useState, type ChangeEvent, type DragEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { useCaseDraft } from "../caseDraft";
import { BlockedIcon, UploadIcon } from "../components/Icons";

const MAX_MB = 10;
const MAX_REPORT = 20000;
const IMAGE_TYPES = ["image/png", "image/jpeg"];
export const WRONG_FILE = "This file could not be used. Upload a JPG or PNG image.";

type Phase = { kind: "edit" } | { kind: "loading" } | { kind: "error"; message: string };

export default function NewCasePage() {
  const navigate = useNavigate();
  const { draft, setFile, setReport, setSameExam } = useCaseDraft();
  const [phase, setPhase] = useState<Phase>({ kind: "edit" });
  const [fileError, setFileError] = useState<string | null>(null);
  const [reportError, setReportError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const imageInput = useRef<HTMLInputElement>(null);
  const textInput = useRef<HTMLInputElement>(null);

  function chooseImage(file: File | undefined) {
    if (!file) return;
    if (!IMAGE_TYPES.includes(file.type) || file.size === 0) {
      setFileError(WRONG_FILE);
      return;
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      setFileError(`This file is larger than ${MAX_MB} MB. Upload a smaller JPG or PNG image.`);
      return;
    }
    setFileError(null);
    setFile(file);
  }

  async function chooseText(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (!(file.type === "text/plain" || file.name.toLowerCase().endsWith(".txt"))) {
      setReportError("Upload a .txt file, or paste the report text.");
      return;
    }
    const text = await file.text();
    if (text.length > MAX_REPORT) {
      setReportError(`The report is longer than ${MAX_REPORT.toLocaleString()} characters.`);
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

  async function analyse() {
    if (!draft.file) return;
    setPhase({ kind: "loading" });
    try {
      const created = await api.createCase(draft.file, draft.report, draft.sameExam);
      navigate(`/cases/${created.id}`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 415) {
        setFileError(WRONG_FILE);
        setPhase({ kind: "edit" });
      } else {
        setPhase({ kind: "error", message: err instanceof ApiError ? err.message : "Something went wrong." });
      }
    }
  }

  if (phase.kind !== "edit") {
    return (
      <div className="page">
        <h1>Case review</h1>
        {phase.kind === "loading" ? (
          <section className="card state-card" role="status" aria-live="polite">
            <p className="state-title">
              <span className="spinner" aria-hidden="true" /> Analysing image{draft.report.trim() ? " and report" : ""}…
            </p>
            <p className="muted">No result is shown until the analysis completes.</p>
          </section>
        ) : (
          <section className="card state-card" role="alert">
            <p className="state-title">The analysis did not complete, so no result is shown.</p>
            <p className="muted">Your image and report are still here.</p>
            <p className="muted small">{phase.message}</p>
            <div className="row">
              <button type="button" className="btn primary" onClick={analyse}>
                Try again
              </button>
              <button type="button" className="btn" onClick={() => setPhase({ kind: "edit" })}>
                Back to the case
              </button>
            </div>
          </section>
        )}
      </div>
    );
  }

  const hasReport = draft.report.trim().length > 0;
  return (
    <div className="page">
      <h1>New case</h1>
      <p className="lead">
        Add one B-mode ultrasound image and, if you have it, the radiology report from the same examination. Do not
        include names or patient IDs.
      </p>

      <div className="new-case-grid">
        <section className="card input-card" aria-labelledby="image-step">
          <h2 className="step" id="image-step">
            <span className="step-num">1</span> · Ultrasound image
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
            aria-label={draft.file ? `Image ${draft.file.name}. Choose another file` : "Drop an image or choose a file"}
          >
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
            {draft.preview ? (
              <>
                <img src={draft.preview} alt="The selected ultrasound image" />
                <span className="muted small">{draft.file?.name} · click to change</span>
              </>
            ) : (
              <>
                <span className="drop-icon">
                  <UploadIcon size={20} />
                </span>
                <strong>Drop an image or choose a file</strong>
                <span className="muted small">JPG or PNG · B-mode only (not CEUS or Doppler)</span>
              </>
            )}
          </div>
          {fileError && (
            <div className="file-error" role="alert">
              <BlockedIcon />
              <div>
                <strong>{fileError}</strong>
                <p className="muted small">Nothing is analysed.</p>
              </div>
            </div>
          )}
        </section>

        <section className="card input-card" aria-labelledby="report-step">
          <h2 className="step" id="report-step">
            <span className="step-num">2</span> · Radiology report <span className="optional">(optional)</span>
          </h2>
          <label className="muted small" htmlFor="report-text">
            Paste the report text, or upload a .txt file
          </label>
          <textarea
            id="report-text"
            value={draft.report}
            onChange={(e) => setReport(e.target.value)}
            rows={8}
            maxLength={MAX_REPORT}
            placeholder={"FINDINGS: …\nIMPRESSION: …"}
          />
          <div className="row">
            <button type="button" className="btn small" onClick={() => textInput.current?.click()}>
              Upload .txt file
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
                Clear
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

      <section className="card action-card">
        <label className={`check${hasReport ? "" : " disabled"}`}>
          <input
            type="checkbox"
            checked={draft.sameExam && hasReport}
            disabled={!hasReport}
            onChange={(e) => setSameExam(e.target.checked)}
          />
          <span>
            <strong>Are this image and this report from the same examination?</strong>
            <span className="muted small">
              Tick only if you are sure. Without it, the two results are shown separately with no comparison.
            </span>
          </span>
        </label>
        <div className="action-row">
          <button type="button" className="btn primary" disabled={!draft.file} onClick={analyse}>
            Analyse
          </button>
          {!draft.file && <span className="muted small">Add an image first.</span>}
          <span className="muted small">The case is saved to your history. You can delete it at any time.</span>
        </div>
      </section>
    </div>
  );
}
