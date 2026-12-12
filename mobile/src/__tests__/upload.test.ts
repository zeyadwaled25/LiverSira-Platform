import { convertFormDataAsync } from "expo/src/winter/fetch/convertFormData";
import { appendImage } from "../lib/api";

// A phone's picked image lives in a file: expo-file-system reads its bytes.
jest.mock("expo-file-system", () => ({
  Paths: { cache: "/cache" },
  File: class {
    uri: string;
    constructor(uri: string) {
      this.uri = uri;
    }
    async bytes() {
      return new Uint8Array([0xff, 0xd8, 0xff, 0xe0]);
    }
  },
}));

/** The parts as a phone's FormData keeps them (Expo's patch stores what append is given). */
function phoneForm() {
  const parts: [string, unknown][] = [];
  const form = { append: (name: string, value: unknown) => void parts.push([name, value]), entries: () => parts };
  return form as unknown as FormData;
}

test("the picked image is sent in a form Expo's fetch can encode", async () => {
  const form = phoneForm();
  await appendImage(form, { uri: "file:///cache/ImagePicker/a.jpeg", name: "1000154589.jpg", type: "image/jpeg" });
  form.append("same_exam", "false");
  const { body } = await convertFormDataAsync(form, "B");
  const text = Array.from(body, (b) => String.fromCharCode(b)).join("");
  expect(text).toContain('content-disposition: form-data; name="image"; filename="1000154589.jpg"');
  expect(text).toContain("content-type: image/jpeg");
  expect(text).toContain("\xff\xd8\xff\xe0");
  expect(text).toContain('name="same_exam"\r\n\r\nfalse');
});

test("React Native's own { uri } part is what Expo's fetch refuses (the bug on the phone)", async () => {
  const form = phoneForm();
  form.append("image", { uri: "file:///a.jpeg", name: "a.jpg", type: "image/jpeg" } as unknown as Blob);
  await expect(convertFormDataAsync(form, "B")).rejects.toThrow("Unsupported FormDataPart");
});
