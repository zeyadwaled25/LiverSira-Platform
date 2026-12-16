import { render } from "@testing-library/react";
import { I18nProvider } from "../i18n";
import ZoomableImage from "./ZoomableImage";

// Item 10: the case image is decoded off the main thread, and shown as it was stored: the page never
// re-encodes it (it is the stored file, fetched as a blob, at its own address).
test("the case image decodes asynchronously and keeps the stored file's address", () => {
  const { container } = render(
    <I18nProvider>
      <ZoomableImage src="blob:http://localhost/case-image" alt="Case image" />
    </I18nProvider>,
  );
  const img = container.querySelector("img")!;
  expect(img).toHaveAttribute("decoding", "async");
  expect(img).toHaveAttribute("src", "blob:http://localhost/case-image");
});
