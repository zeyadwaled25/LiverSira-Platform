// Offline mode, kept small on purpose: the account, the dashboard's counts and the first page of lists
// (History, My care, My reports) are saved on the phone and shown, marked with the time they were saved,
// when the server cannot be reached (no connection, or the Space still waking up). Case details, images,
// report text and patient records are never saved: they need the server. Nothing is sent offline.
//
// Security:
// - Only answers of the signed-in account's own requests are saved, under keys fixed in the code (no
//   user input in a file name), and read back with JSON.parse: data, never code. Screens render it as text.
// - The files are in the app's private cache folder (expo-file-system): other apps cannot read it, and
//   it is not copied to iCloud or Google backups. A copy older than MAX_AGE_DAYS is ignored and deleted.
// - Everything is deleted on sign-out, on the next sign-in, and at start-up when no sign-in was remembered.
import { Directory, File as FsFile, Paths } from "expo-file-system";
import { Platform } from "react-native";
import { ApiError } from "./api";

export interface Saved<T> {
  data: T;
  /** ISO time the answer was saved. */
  savedAt: string;
}

const web = Platform.OS === "web";
const WEB_PREFIX = "liversira.offline.";

/** Older copies are not shown: a week-old list is more misleading than none. */
export const MAX_AGE_DAYS = 7;
const MAX_AGE_MS = MAX_AGE_DAYS * 24 * 60 * 60 * 1000;

const folder = () => new Directory(Paths.cache, "offline");
const fileFor = (key: string) => new FsFile(folder(), `${encodeURIComponent(key)}.json`);

export const offlineCache = {
  async read<T>(key: string, now = new Date()): Promise<Saved<T> | null> {
    try {
      let raw: string | null = null;
      if (web) raw = typeof localStorage === "undefined" ? null : localStorage.getItem(WEB_PREFIX + key);
      else if (fileFor(key).exists) raw = await fileFor(key).text();
      if (!raw) return null;
      const saved = JSON.parse(raw) as Partial<Saved<T>>;
      const age = now.getTime() - Date.parse(saved.savedAt ?? "");
      if (!("data" in saved) || !(age >= 0 && age <= MAX_AGE_MS)) {
        await offlineCache.remove(key); // Too old, from the future, or not ours: gone.
        return null;
      }
      return saved as Saved<T>;
    } catch {
      return null; // A damaged or missing copy is the same as none.
    }
  },

  async remove(key: string): Promise<void> {
    try {
      if (web) localStorage.removeItem(WEB_PREFIX + key);
      else if (fileFor(key).exists) fileFor(key).delete();
    } catch {
      // Already gone.
    }
  },

  async write<T>(key: string, data: T, now = new Date()): Promise<void> {
    const saved: Saved<T> = { data, savedAt: now.toISOString() };
    try {
      if (web) {
        localStorage.setItem(WEB_PREFIX + key, JSON.stringify(saved));
        return;
      }
      const dir = folder();
      if (!dir.exists) dir.create({ intermediates: true, idempotent: true });
      await fileFor(key).write(JSON.stringify(saved));
    } catch {
      // A full disk only costs the offline copy; the screen already has its data.
    }
  },

  async clear(): Promise<void> {
    try {
      if (web) {
        if (typeof localStorage === "undefined") return;
        Object.keys(localStorage)
          .filter((k) => k.startsWith(WEB_PREFIX))
          .forEach((k) => localStorage.removeItem(k));
        return;
      }
      const dir = folder();
      if (dir.exists) dir.delete();
    } catch {
      // Nothing saved, or already gone.
    }
  },
};

/** True when the server could not be reached: no connection, or the Space is asleep or restarting. */
export function isUnreachable(error: unknown): boolean {
  return error instanceof ApiError && [0, 502, 503, 504].includes(error.status);
}

/**
 * Loads from the server and saves the answer; when the server cannot be reached, returns the saved
 * answer with its time instead. Any other error (401, 404, a refused request) is thrown as before.
 */
export async function loadOrSaved<T>(key: string, load: () => Promise<T>): Promise<{ data: T; savedAt: string | null }> {
  try {
    const data = await load();
    void offlineCache.write(key, data);
    return { data, savedAt: null };
  } catch (error) {
    if (isUnreachable(error)) {
      const saved = await offlineCache.read<T>(key);
      if (saved) return { data: saved.data, savedAt: saved.savedAt };
    }
    throw error;
  }
}
