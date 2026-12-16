import { api, ApiError, POLL_MS, tokenStore } from "./api";

// POST /api/cases with Prefer: respond-async, then GET /api/cases/jobs/{id} until it ends.
function reply(status: number, body: unknown) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const job = (status: string, extra: object = {}) => ({
  id: "j1",
  status,
  case_id: null,
  error_status: null,
  error_detail: null,
  created_at: "2026-12-16T10:00:00Z",
  finished_at: null,
  ...extra,
});
const file = new File([new Uint8Array([137, 80, 78, 71])], "scan.png", { type: "image/png" });

beforeEach(() => {
  vi.useFakeTimers();
  tokenStore.set("token");
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  tokenStore.clear();
});

test("asks for background analysis and polls the job until the case is made", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(reply(202, job("pending")))
    .mockResolvedValueOnce(reply(200, job("pending")))
    .mockResolvedValueOnce(reply(200, job("done", { case_id: 42 })));
  vi.stubGlobal("fetch", fetch);
  const created = api.createCase(file, "FINDINGS: liver lesion.", true);
  await vi.runAllTimersAsync();
  await expect(created).resolves.toEqual({ id: 42 });
  const [url, init] = fetch.mock.calls[0];
  expect(url).toBe("/api/cases");
  expect(new Headers(init.headers).get("Prefer")).toBe("respond-async");
  expect(fetch.mock.calls[1][0]).toBe("/api/cases/jobs/j1");
  expect(fetch).toHaveBeenCalledTimes(3);
  expect(POLL_MS[0]).toBeLessThan(1000); // the first look comes quickly
});

test("a failed job is the error the upload would have had", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce(reply(202, job("pending")))
      .mockResolvedValueOnce(
        reply(200, job("failed", { error_status: 503, error_detail: "The image model is not available." })),
      ),
  );
  const created = api.createCase(file, "", false);
  const caught = created.catch((e) => e);
  await vi.runAllTimersAsync();
  const err = await caught;
  expect(err).toBeInstanceOf(ApiError);
  expect(err).toMatchObject({ status: 503, message: "The image model is not available." });
});

test("an older server that answers with the case itself still works", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(reply(201, { id: 9, image: {} })));
  await expect(api.createCase(file, "", false)).resolves.toMatchObject({ id: 9 });
});

test("leaving the page stops the polling", async () => {
  const fetch = vi.fn().mockImplementation(async () => reply(200, job("pending")));
  fetch.mockImplementationOnce(async () => reply(202, job("pending")));
  vi.stubGlobal("fetch", fetch);
  const controller = new AbortController();
  const created = api.createCase(file, "", false, null, controller.signal);
  const caught = created.catch((e) => e);
  await vi.advanceTimersByTimeAsync(POLL_MS[0] + POLL_MS[1] + 10);
  const before = fetch.mock.calls.length;
  controller.abort();
  await vi.advanceTimersByTimeAsync(60_000);
  expect((await caught).name).toBe("AbortError");
  expect(fetch.mock.calls.length).toBe(before);
});
