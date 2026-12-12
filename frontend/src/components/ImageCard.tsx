import { Link } from "react-router-dom";
import { Skeleton } from "./Skeleton";
import type { CaseImage } from "../api";
import { useI18n } from "../i18n";
import { InfoNote } from "./FlagBox";
import { imageLabel } from "./text";
import ZoomableImage from "./ZoomableImage";

interface Props {
  image: CaseImage;
  src: string | null;
  onAnotherImage?: () => void;
}

/** The image result comes first, then the image itself (zoomable), then the model details. */
export default function ImageCard({ image, src, onAnotherImage }: Props) {
  const { t } = useI18n();
  const ok = image.status === "ok";
  return (
    <section className="card case-card" aria-labelledby="image-title">
      <h2 className="card-title" id="image-title">
        {t("image.title")}
      </h2>
      <div className="card-section result-section">
        <div className="section-label">{t("image.resultLabel")}</div>
        <p className="result-line" id="field-image" tabIndex={-1}>
          {ok ? t("image.classified", { label: imageLabel(t, image.label) }) : t("image.rejected")}
        </p>
        {ok && <InfoNote>{t("image.assumes")}</InfoNote>}
        {!ok && onAnotherImage && (
          <button type="button" className="btn" onClick={onAnotherImage}>
            {t("image.another")}
          </button>
        )}
      </div>
      <figure className="scan">
        {src ? (
          <ZoomableImage src={src} alt={t("image.alt")} />
        ) : (
          <div className="scan-frame" role="status" aria-busy="true">
            <Skeleton />
            <span className="sr-only">{t("image.loading")}</span>
          </div>
        )}
        <figcaption>
          {ok ? t("image.bmode") : t("image.plain")} · <bdi>{image.input_name ?? ""}</bdi>
        </figcaption>
      </figure>
      {ok && (
        <div className="card-section">
          <details className="details">
            <summary>{t("image.details")}</summary>
            <p>
              {t("image.model", { details: "" })}
              <bdi>{image.model_details}</bdi>
            </p>
            <p>
              <Link to="/about">{t("image.aboutLink")}</Link>
            </p>
          </details>
        </div>
      )}
    </section>
  );
}
