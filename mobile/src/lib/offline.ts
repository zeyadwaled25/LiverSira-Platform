// Offline mode: the last answer of each screen is saved on the phone, and shown, marked with the time it
// was saved, when the server cannot be reached (no connection, or the Space still waking up). Nothing is
// sent offline: new cases, reviews and links need the server.
//
// Storage: one JSON file per screen in the app's private documents folder, with expo-file-system (already
// used for case images). The data is a cache of server answers, read and written whole, so a key-value
// file is enough; no database. It is deleted on sign-out, and at start-up when no sign-in was remembered.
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

const folder = () => new Directory(Paths.document, "offline");
const fileFor = (key: string) => new FsFile(folder(), `${encodeURIComponent(key)}.json`);

export const offlineCache = {
  async read<T>(key: string): Promise<Saved<T> | null> {
    try {
      if (web) {
        const raw = typeof localStorage === "undefined" ? null : localStorage.getItem(WEB_PREFIX + key);
        return raw ? (JSON.parse(raw) as Saved<T>) : null;
      }
      const file = fileFor(key);
      return file.exists ? (JSON.parse(await file.text()) as Saved<T>) : null;
    } catch {
      return null; // A damaged or missing copy is the same as none.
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
