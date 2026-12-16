import fonts from "./fonts.css?raw";
import styles from "./styles.css?raw";

// Item 14: only the faces the app shows, each limited to its characters, in .woff2.
const faces = fonts.split("@font-face").slice(1);
const field = (face: string, name: string) => face.match(new RegExp(`${name}:\\s*([^;]+);`))?.[1].trim();

test("every face has a unicode-range and only a .woff2 file", () => {
  expect(faces.length).toBe(10);
  for (const face of faces) {
    expect(field(face, "unicode-range")).toBeTruthy();
    expect(field(face, "font-display")).toBe("swap");
    expect(face).not.toMatch(/\.woff\)/);
  }
});

test("Inter: Latin and Latin Extended only; Plex Arabic: Arabic and Latin in the four weights", () => {
  const files = faces.map((f) => f.match(/files\/([^)]+)\.woff2/)![1]).sort();
  expect(files).toEqual(
    [
      "inter-latin-ext-wght-normal",
      "inter-latin-wght-normal",
      ...[400, 500, 600, 700].flatMap((w) => [
        `ibm-plex-sans-arabic-arabic-${w}-normal`,
        `ibm-plex-sans-arabic-latin-${w}-normal`,
      ]),
    ].sort(),
  );
});

test("styles.css asks only for weights the fonts have", () => {
  const weights = new Set([...styles.matchAll(/font-weight:\s*(\d+)/g)].map((m) => Number(m[1])));
  for (const w of weights) expect([400, 500, 600, 700]).toContain(w);
});
