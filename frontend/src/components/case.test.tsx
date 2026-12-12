import type { ReactElement } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import type { Case, CaseFlag, ImageResult, ReportResult } from "../api";
import FlagBanner from "./FlagBanner";
import ImageCard from "./ImageCard";
import ReportCard from "./ReportCard";
import ReportText from "./ReportText";
import ZoomableImage from "./ZoomableImage";
import { I18nProvider, type Lang } from "../i18n";

// The design's test cases (C1-C6), as the API returns them.
const C1 =
  "FINDINGS: Liver is coarse in echotexture with a nodular outline. A single 2.8 cm hypoechoic lesion is seen in segment VI. No ascites.\nIMPRESSION: Focal liver lesion in segment VI.";
const QUOTE = "A single 2.8 cm hypoechoic lesion";
const Q_START = C1.indexOf(QUOTE);

type OkReport = Extract<NonNullable<Case["report"]>, { status: "ok" }>;

function makeCase(overrides: Partial<Case> = {}): Case {
  return {
    id: 1,
    created_at: "2026-12-10T20:00:00Z",
    same_exam: true,
    compared: true,
    image: {
      status: "ok",
      label: "HCC-like",
      message: "The research model classified this image as HCC-like.",
      note: "This model assumes a lesion is present. It does not detect lesions or confirm a normal liver.",
      model_details: "CV C2 · ensemble of 3 seeds · v1 preprocessing",
      input_name: "c1.png",
      result: { status: "ok", decision: "HCC", p_hcc: 0.9, threshold: 0.362 } as ImageResult,
    },
    report: {
      status: "ok",
      text: C1,
      fields_shown: true,
      lesion_mentioned: {
        state: "inferred",
        value: "Yes",
        quote: null,
        source: "P1",
        detail: "Inferred from the whole report — read the report text",
      },
      lesion_count: {
        state: "value",
        value: "1",
        label: "1",
        quote: { text: QUOTE, start: Q_START, end: Q_START + QUOTE.length },
      },
      pipeline_flags: [],
      model_details: "Report reader",
      result: {} as ReportResult,
    },
    flags: [],
    notes: {},
    ...overrides,
  };
}

const okReport = () => makeCase().report as OkReport;

const countFlag: CaseFlag = {
  code: "unquantified_count_from_c3",
  field: "lesion_count",
  field_name: "Number of lesions",
  message:
    "The report describes lesions without a number (for example “multiple”). No count is shown — read the report text.",
  pipeline_code: "unquantified_count_from_c3",
};

const renderIn = (ui: ReactElement, lang: Lang = "en") =>
  render(
    <I18nProvider lang={lang}>
      <MemoryRouter>{ui}</MemoryRouter>
    </I18nProvider>,
  );

test("report text: headings in bold, evidence highlighted, bad spans skipped", () => {
  const { container } = render(
    <ReportText
      text={C1}
      highlights={[
        { start: Q_START, end: Q_START + QUOTE.length },
        { start: 5, end: 999 },
      ]}
    />,
  );
  expect(screen.getByText(QUOTE).tagName).toBe("MARK");
  expect([...container.querySelectorAll("strong")].map((s) => s.textContent)).toEqual(["FINDINGS:", "IMPRESSION:"]);
  expect(container.textContent).toBe(C1);
});

test("C1: no flags, confirmed examination, count quoted from the report", () => {
  const data = makeCase();
  renderIn(<FlagBanner data={data} />);
  expect(screen.getByRole("status")).toHaveTextContent(
    "No review flags for this case. Image and report were added as the same examination (not verified by the system).",
  );
  const { container } = renderIn(<ReportCard data={data} onAddReport={() => {}} />);
  expect(screen.getByText("Inferred from the whole report — read the report text")).toBeInTheDocument();
  expect(container.querySelector(".quote")).toHaveTextContent(
    "From report: “A single 2.8 cm hypoechoic lesion” · highlighted above",
  );
});

test("C1: the image result names the class and shows no score", () => {
  const { container } = renderIn(<ImageCard image={makeCase().image} src={null} onAnotherImage={() => {}} />);
  expect(screen.getByText(/classified this image as/)).toHaveTextContent("HCC-like.");
  expect(container.textContent).not.toMatch(/%|0\.9/);
  expect(screen.getByText("About the model: training data, results and known limits")).toBeInTheDocument();
});

test("C2: one field flag names the field and links to it", () => {
  const data = makeCase({
    flags: [countFlag],
    report: {
      ...okReport(),
      lesion_count: { state: "not_stated", value: null, quote: null, label: "Not stated in the report" },
    },
  });
  const reveal = vi.fn();
  renderIn(<FlagBanner data={data} onReveal={reveal} />);
  expect(screen.getByRole("status")).toHaveTextContent("1 review flag: Number of lesions");
  fireEvent.click(screen.getByText("Go to field"));
  expect(reveal).toHaveBeenCalledWith("lesion_count");
  const { container } = renderIn(<ReportCard data={data} onAddReport={() => {}} />);
  expect(screen.getByText("Not stated in the report")).toBeInTheDocument();
  expect(container.querySelector(".flag-code")).toHaveTextContent("Pipeline flag: unquantified_count_from_c3");
});

test("C4: the image-report mismatch flag is spelled out", () => {
  const message =
    "The report states there is no lesion, but the image was analysed as a lesion image. Review both; neither source is preferred.";
  const data = makeCase({
    flags: [
      {
        code: "report_no_lesion_image_lesion",
        field: "lesion_mentioned",
        field_name: "Lesion mentioned",
        message,
        pipeline_code: null,
      },
    ],
  });
  renderIn(<FlagBanner data={data} />);
  expect(screen.getByRole("status")).toHaveTextContent(`Review flag: ${message}`);
});

test("C5: a Doppler image is not analysed, and a missing report can be added", () => {
  const onAnother = vi.fn();
  const onAdd = vi.fn();
  const data = makeCase({
    compared: false,
    report: null,
    image: {
      ...makeCase().image,
      status: "rejected",
      label: null,
      note: null,
      message: "Not analysed: this looks like a CEUS or Doppler image. The model accepts B-mode images only.",
    },
  });
  renderIn(<ImageCard image={data.image} src={null} onAnotherImage={onAnother} />);
  fireEvent.click(screen.getByText("Upload another image"));
  expect(onAnother).toHaveBeenCalled();
  expect(screen.queryByText(/HCC-like/)).not.toBeInTheDocument();
  renderIn(<ReportCard data={data} onAddReport={onAdd} />);
  expect(screen.getByText("No report was added. Only the image result is shown.")).toBeInTheDocument();
  fireEvent.click(screen.getByText("Add a report"));
  expect(onAdd).toHaveBeenCalled();
});

test("C6: not mentioned shows the note and no count", () => {
  const data = makeCase({
    notes: { lesion_mentioned: "The image was analysed as a lesion image; the report does not mention a lesion." },
    report: {
      ...okReport(),
      lesion_mentioned: {
        state: "not_mentioned",
        value: "Not mentioned in the report",
        quote: null,
        source: "report",
        detail: "The report does not say whether a lesion is present. This is not the same as “no lesion”.",
      },
      lesion_count: null,
    },
  });
  renderIn(<ReportCard data={data} onAddReport={() => {}} />);
  expect(screen.getByText("Not mentioned in the report")).toBeInTheDocument();
  expect(screen.getByText(/does not mention a lesion/)).toBeInTheDocument();
  expect(screen.queryByText("Number of lesions")).not.toBeInTheDocument();
});

test("an unavailable report reader keeps the text and says it was not analysed", () => {
  const data = makeCase({ report: { status: "unavailable", text: C1, detail: "The report reader is not available." } });
  renderIn(<ReportCard data={data} onAddReport={() => {}} />);
  expect(screen.getByText(/report reader is not available on this server/)).toBeInTheDocument();
  expect(screen.queryByText("Lesion mentioned")).not.toBeInTheDocument();
});

test("the image result comes before the image", () => {
  const { container } = renderIn(<ImageCard image={makeCase().image} src="blob:x" onAnotherImage={() => {}} />);
  const result = container.querySelector(".result-line")!;
  const image = container.querySelector(".zoom-frame")!;
  expect(result.compareDocumentPosition(image) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
});

test("zoom controls zoom in, out and back to fit", () => {
  renderIn(<ZoomableImage src="blob:x" alt="scan" />);
  expect(screen.getByText("100%")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Zoom out" })).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Zoom in" }));
  expect(screen.getByText("150%")).toBeInTheDocument();
  fireEvent.keyDown(screen.getByRole("img", { name: /scan/ }), { key: "+" });
  expect(screen.getByText("225%")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Fit image" }));
  expect(screen.getByText("100%")).toBeInTheDocument();
  expect(screen.getByText(/Scroll or pinch to zoom/)).toBeInTheDocument();
});

test("Arabic: right-to-left page, translated fields, report text kept left-to-right", () => {
  const data = makeCase({ flags: [countFlag] });
  const { container } = renderIn(<ReportCard data={data} onAddReport={() => {}} />, "ar");
  expect(document.documentElement.dir).toBe("rtl");
  expect(document.documentElement.lang).toBe("ar");
  expect(screen.getByText("عدد الآفات")).toBeInTheDocument();
  expect(screen.getByText("مستنتج من التقرير كاملًا — اقرأ نص التقرير")).toBeInTheDocument();
  expect(container.querySelector(".report-text")).toHaveAttribute("dir", "ltr");
  renderIn(<FlagBanner data={data} />, "ar");
  expect(screen.getByRole("status")).toHaveTextContent("تنبيه مراجعة واحد: عدد الآفات");
});
