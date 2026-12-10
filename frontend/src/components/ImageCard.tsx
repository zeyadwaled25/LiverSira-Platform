import { Link } from "react-router-dom";
import type { CaseImage } from "../api";
import { InfoNote } from "./FlagBox";

interface Props {
  image: CaseImage;
  src: string | null;
  onAnotherImage: () => void;
}

export default function ImageCard({ image, src, onAnotherImage }: Props) {
  const ok = image.status === "ok";
  return (
    <section className="card case-card" aria-labelledby="image-title">
      <h2 className="card-title" id="image-title">
        Image
      </h2>
      <figure className="scan">
        <div className="scan-frame">
          {src ? (
            <img src={src} alt="The ultrasound image of this case" />
          ) : (
            <span className="scan-loading">Loading image…</span>
          )}
        </div>
        <figcaption>
          {ok ? "B-mode image" : "Image"} · {image.input_name ?? "uploaded image"}
        </figcaption>
      </figure>
      <div className="card-section">
        <div className="section-label">Image result · research model</div>
        <p className="result-line" id="field-image" tabIndex={-1}>
          {ok ? (
            <>
              The research model classified this image as <span className="nowrap">{image.label}.</span>
            </>
          ) : (
            image.message
          )}
        </p>
        {ok && image.note && <InfoNote>{image.note}</InfoNote>}
        {!ok && (
          <button type="button" className="btn" onClick={onAnotherImage}>
            Upload another image
          </button>
        )}
        {ok && (
          <details className="details">
            <summary>Details</summary>
            <p>Model: {image.model_details}</p>
            <p>
              <Link to="/about">About the model: training data, results and known limits</Link>
            </p>
          </details>
        )}
      </div>
    </section>
  );
}
