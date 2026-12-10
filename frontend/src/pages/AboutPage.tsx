import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, type ModelInfo } from "../api";
import { InfoNote } from "../components/FlagBox";

const RESULTS = [
  ["HCC images labelled HCC-like", "96.1% (122 of 127)", "90.8% – 100%"],
  ["Hemangioma images labelled hemangioma-like", "98.5% (128 of 130)", "96.9% – 100%"],
  ["Patients sorted correctly", "74 of 74", "small test set; lower bound about 91–93%"],
];

const LIMITS: [string, string][] = [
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
];

function ServerStatus() {
  const [models, setModels] = useState<ModelInfo[] | null>(null);
  useEffect(() => {
    api
      .models()
      .then(setModels)
      .catch(() => setModels([]));
  }, []);
  if (!models || models.length === 0) return null;
  return (
    <section className="card about-card">
      <h2>On this server</h2>
      <ul className="status-list">
        {models.map((m) => (
          <li key={m.name}>
            <span>{m.task}</span>
            <span className="tag">
              {m.available ? (m.loaded ? "Loaded" : "Ready, loads on first use") : "Not available"}
            </span>
          </li>
        ))}
      </ul>
      {models.some((m) => !m.available) && (
        <InfoNote>A model that is not available is skipped: its part of a case says it was not analysed.</InfoNote>
      )}
    </section>
  );
}

export default function AboutPage() {
  const navigate = useNavigate();
  return (
    <div className="page narrow">
      <h1>About the model</h1>
      <p className="lead">
        Two research models read each case: one for the image, one for the report. Neither gives a diagnosis. This page
        says what each was trained on, how it did on research data, and where it fails.
      </p>

      <section className="card about-card">
        <h2>Image model</h2>
        <div className="two-col">
          <div>
            <h3>What it does</h3>
            <ul>
              <li>Sorts one B-mode image of a liver lesion into HCC-like or hemangioma-like.</li>
              <li>Rejects clear CEUS and Doppler images with a colour check.</li>
            </ul>
          </div>
          <div>
            <h3>What it does not do</h3>
            <ul>
              <li>It does not find lesions. It assumes one is there.</li>
              <li>It cannot say a liver is normal, and knows no lesion types besides these two.</li>
            </ul>
          </div>
        </div>

        <h3>Results on research data · test set, 257 images from 74 patients</h3>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Measure</th>
                <th>Result</th>
                <th>95% interval</th>
              </tr>
            </thead>
            <tbody>
              {RESULTS.map(([m, r, ci]) => (
                <tr key={m}>
                  <td>{m}</td>
                  <td>{r}</td>
                  <td>{ci}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <InfoNote>
          One dataset (SMC-LUD, Samsung Medical Center, Korea), one split, no external test. Not yet tested on Egyptian
          patients or scanners.
        </InfoNote>

        <h3>Known limits — read before you rely on a result</h3>
        <ul className="limits">
          {LIMITS.map(([title, text]) => (
            <li key={title}>
              <strong>{title}</strong> {text}
            </li>
          ))}
        </ul>
      </section>

      <section className="card about-card">
        <h2>Report reader</h2>
        <p>
          Reads an English radiology report and fills two fields: whether a lesion is mentioned, and how many. Each
          value shows the sentence it came from. The report is processed inside the system and is not sent to outside AI
          services.
        </p>
        <ul>
          <li>
            It was built on generated CT report text (AbdomenAtlas 3.0 Mini, 9,262 reports), not on real ultrasound
            reports.
          </li>
          <li>“Multiple lesions” with no number gives no count.</li>
          <li>
            Telling “not mentioned” apart from “the report says no lesion” is required before release and is not
            finished yet.
          </li>
        </ul>
      </section>

      <section className="card about-card">
        <h2>Versions</h2>
        <dl className="versions">
          <dt>Image model</dt>
          <dd>CV C2 · ensemble of 3 seeds · v1 preprocessing (224 square) · image threshold 0.362</dd>
          <dt>Report reader</dt>
          <dd>pipeline 1.2.0 · parser v1.2.0</dd>
          <dt>Data</dt>
          <dd>SMC-LUD, 5,385 B-mode images · non-commercial research use</dd>
        </dl>
      </section>

      <ServerStatus />

      <button type="button" className="btn" onClick={() => navigate(-1)}>
        Back
      </button>
    </div>
  );
}
