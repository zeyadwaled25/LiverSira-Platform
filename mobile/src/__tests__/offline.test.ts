import { ApiError } from "../lib/api";
import { loadOrSaved, MAX_AGE_DAYS, offlineCache } from "../lib/offline";

// The phone's files, in memory.
jest.mock("expo-file-system", () => {
  const files = new Map<string, string>();
  const dirs = new Set<string>();
  const path = (parent: { uri: string } | string, name: string) =>
    `${typeof parent === "string" ? parent : parent.uri}/${name}`;
  class Directory {
    uri: string;
    constructor(parent: { uri: string } | string, name: string) {
      this.uri = path(parent, name);
    }
    get exists() {
      return dirs.has(this.uri);
    }
    create() {
      dirs.add(this.uri);
    }
    delete() {
      dirs.delete(this.uri);
      [...files.keys()].filter((k) => k.startsWith(this.uri + "/")).forEach((k) => files.delete(k));
    }
  }
  class File {
    uri: string;
    constructor(parent: { uri: string } | string, name: string) {
      this.uri = path(parent, name);
    }
    get exists() {
      return files.has(this.uri);
    }
    async text() {
      return files.get(this.uri)!;
    }
    async write(content: string) {
      files.set(this.uri, content);
    }
  }
  return { Directory, File, Paths: { document: "file:///docs", cache: "file:///cache" } };
});

beforeEach(() => offlineCache.clear());

test("a screen's answer is saved, and shown with its time when the server cannot be reached", async () => {
  const live = await loadOrSaved("dashboard", async () => ({ cases: 8 }));
  expect(live).toEqual({ data: { cases: 8 }, savedAt: null });
  await new Promise((r) => setTimeout(r, 0)); // The save is not awaited by the screen.

  const offline = await loadOrSaved("dashboard", () => Promise.reject(new ApiError(0, "no connection")));
  expect(offline.data).toEqual({ cases: 8 });
  expect(offline.savedAt).toMatch(/^\d{4}-\d\d-\d\dT/);

  // The Space asleep or restarting counts as unreachable too.
  const waking = await loadOrSaved("dashboard", () => Promise.reject(new ApiError(503, "waking")));
  expect(waking.data).toEqual({ cases: 8 });
});

test("other errors are not hidden by a saved copy, and nothing saved means the error shows", async () => {
  await offlineCache.write("cases", [1, 2]);
  await expect(loadOrSaved("cases", () => Promise.reject(new ApiError(401, "signed out")))).rejects.toThrow("signed out");
  await expect(loadOrSaved("never", () => Promise.reject(new ApiError(0, "offline")))).rejects.toThrow("offline");
});

test("signing out deletes the saved screens", async () => {
  await offlineCache.write("care", { doctors: ["Sara"] });
  expect(await offlineCache.read("care")).not.toBeNull();
  await offlineCache.clear();
  expect(await offlineCache.read("care")).toBeNull();
});

test("a copy older than a week is not shown, and is deleted", async () => {
  const day = 24 * 60 * 60 * 1000;
  await offlineCache.write("dashboard", { cases: 3 }, new Date(Date.now() - (MAX_AGE_DAYS + 1) * day));
  expect(await offlineCache.read("dashboard")).toBeNull();
  await offlineCache.write("dashboard", { cases: 3 }, new Date(Date.now() - day));
  expect((await offlineCache.read("dashboard"))?.data).toEqual({ cases: 3 });
  // A copy dated in the future (a changed clock, or an edited file) is not trusted either.
  await offlineCache.write("dashboard", { cases: 3 }, new Date(Date.now() + day));
  expect(await offlineCache.read("dashboard")).toBeNull();
});
