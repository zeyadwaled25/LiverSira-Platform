import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type CaseBrief, type ImagingComparison } from "../api";
import { useI18n } from "../i18n";
import { InfoIcon } from "./Icons";
import { Skeleton, SkeletonCard } from "./Skeleton";
import ZoomableImage from "./ZoomableImage";
import { imagingValue } from "./recordText";

/** Two examinations of one patient side by side: the images and what was recorded for each. */
export default function ImagingCompare({ patientId }: { patientId: number }) {
  const { t, dateTime } = useI18n();
  const [pick, setPick] = useState<{ previous?: number; current?: number }>({});
  const [data, setData] = useState<ImagingComparison | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let live = true;
    setFailed(false);
    api
      .compareImaging(patientId, pick.previous, pick.current)
      .then((d) => live && setData(d))
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, [patientId, pick.previous, pick.current]);

  if (failed) return <p className="muted small">{t("common.error")}</p>;
  if (!data) return <SkeletonCard media />;
  if (data.examinations.length < 2 || !data.previous || !data.current) {
    return <p className="muted">{t("rec.compareNeedTwo")}</p>;
  }

  const option = (b: CaseBrief) => (
    <option key={b.id} value={b.id}>
      {dateTime(b.created_at)} · {b.image_name}
    </option>
  );
  return (
    <div className="compare">
      <p className="muted small compare-lead">
        <InfoIcon size={15} /> {t("rec.compareLead")}
      </p>
      <div className="compare-pickers">
        <label className="stack small">
          {t("rec.previous")}
          <select
            value={data.previous.id}
            onChange={(e) => setPick({ previous: Number(e.target.value), current: data.current!.id })}
          >
            {data.examinations.map(option)}
          </select>
        </label>
        <label className="stack small">
          {t("rec.current")}
          <select
            value={data.current.id}
            onChange={(e) => setPick({ previous: data.previous!.id, current: Number(e.target.value) })}
          >
            {data.examinations.map(option)}
          </select>
        </label>
      </div>
      <div className="compare-images">
        <ExamImage brief={data.previous} label={t("rec.previous")} />
        <ExamImage brief={data.current} label={t("rec.current")} />
      </div>
      <div className="table-wrap">
        <table className="data-table compare-table">
          <thead>
            <tr>
              <th scope="col">
                <span className="sr-only">{t("rec.compareTitle")}</span>
              </th>
              <th scope="col">{t("rec.previous")}</th>
              <th scope="col">{t("rec.current")}</th>
              <th scope="col">{t("rec.change")}</th>
            </tr>
          </thead>
          <tbody>
            {data.rows.map((r) => (
              <tr key={r.field} className={r.changed ? "changed" : undefined}>
                <th scope="row">{t(`rec.field.${r.field}`)}</th>
                <td>{imagingValue(t, r.field, r.previous)}</td>
                <td>{imagingValue(t, r.field, r.current)}</td>
                <td>
                  <span className={`tag${r.changed ? " flag" : ""}`}>{r.changed ? t("rec.changed") : t("rec.same")}</span>
                </td>
              </tr>
            ))}
            <tr>
              <th scope="row">{t("rec.doctorReading")}</th>
              <td>{data.previous.interpretation ?? <span className="muted">{t("rec.notReviewed")}</span>}</td>
              <td>{data.current.interpretation ?? <span className="muted">{t("rec.notReviewed")}</span>}</td>
              <td />
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ExamImage({ brief, label }: { brief: CaseBrief; label: string }) {
  const { t, dateTime } = useI18n();
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    let url: string | null = null;
    let live = true;
    setSrc(null);
    api
      .caseImage(brief.id)
      .then((blob) => {
        if (!live) return;
        url = URL.createObjectURL(blob);
        setSrc(url);
      })
      .catch(() => {});
    return () => {
      live = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [brief.id]);
  return (
    <figure className="compare-figure">
      <figcaption>
        <strong>{label}</strong> · {dateTime(brief.created_at)}
        {!brief.filed_by_me && brief.doctor_name && (
          <span className="muted small"> · {t("case.filedByShort", { name: brief.doctor_name })}</span>
        )}
      </figcaption>
      <div className="scan-frame compare-frame">
        {src ? <ZoomableImage src={src} alt={`${label}: ${brief.image_name}`} /> : <Skeleton />}
      </div>
      <Link to={`/cases/${brief.id}`} className="small">
        {t("rec.openCase")}
      </Link>
    </figure>
  );
}
