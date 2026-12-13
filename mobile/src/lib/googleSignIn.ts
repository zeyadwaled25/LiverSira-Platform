// Google sign-in for the phone app. The server runs the whole OAuth flow (backend identity/google.py):
// the app opens /api/auth/google/start in the system browser with a PKCE challenge, the browser comes
// back to the app's own link (liversira://auth) with a one-time ticket, and the app trades the ticket
// and its verifier for a token. Another app that catches the link cannot use the ticket without the
// verifier, which never leaves this phone until that last request.
//
// On Android the link can arrive twice: as the browser session's result and as a deep link that opens
// the /auth screen. Whichever comes first is used; the other finds its ticket already taken.
// The web version (/app, added to an iPhone's home screen) leaves for Google and comes back to /app/auth.
import * as Crypto from "expo-crypto";
import * as Linking from "expo-linking";
import * as WebBrowser from "expo-web-browser";
import { Platform } from "react-native";
import { api, ApiError, googleStartUrl, type TokenResponse } from "./api";
import { storage } from "./storage";

const KEY = "liversira.google";
const MAX_AGE_MS = 15 * 60 * 1000;
const taken = new Set<string>();

export type GoogleRole = "DOCTOR" | "PATIENT";

interface Pending {
  verifier: string;
  remember: boolean;
  role: GoogleRole;
  at: number;
}

/** What a finished sign-in gives: a token, a reason it failed (`error`, with `role` for wrong_role),
 * or nothing to do (cancelled, or the other arrival of the same link). */
export type GoogleResult =
  | { kind: "signed-in"; response: TokenResponse; remember: boolean }
  | { kind: "error"; error: string; role?: string }
  | { kind: "none" };

function base64url(base64: string): string {
  return base64.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function bytesToBase64(bytes: Uint8Array): string {
  let text = "";
  bytes.forEach((b) => (text += String.fromCharCode(b)));
  return btoa(text);
}

export async function challengeOf(verifier: string): Promise<string> {
  const digest = await Crypto.digestStringAsync(Crypto.CryptoDigestAlgorithm.SHA256, verifier, {
    encoding: Crypto.CryptoEncoding.BASE64,
  });
  return base64url(digest);
}

export async function pkcePair(): Promise<{ verifier: string; challenge: string }> {
  const verifier = base64url(bytesToBase64(Crypto.getRandomBytes(32)));
  return { verifier, challenge: await challengeOf(verifier) };
}

/** Where Google sends the user back: the app's link, or /app/auth on the web version's own server. */
export function returnUrl(): string {
  if (Platform.OS === "web" && typeof window !== "undefined") {
    const base = window.location.pathname.startsWith("/app") ? "/app" : "";
    return `${window.location.origin}${base}/auth`;
  }
  try {
    return Linking.createURL("auth"); // liversira://auth in the app, exp://…/--/auth in Expo Go
  } catch {
    return "liversira://auth";
  }
}

/** The ticket or error in a link the sign-in came back with (query or `#` part). */
export function readAnswer(url: string): { ticket?: string; error?: string; role?: string } {
  const out: Record<string, string> = {};
  const parts = [url.split("#")[1] ?? "", (url.split("#")[0].split("?")[1] ?? "")];
  for (const part of parts) {
    for (const pair of part.split("&")) {
      const [k, v] = pair.split("=");
      if (k && v !== undefined && !(k in out)) out[decodeURIComponent(k)] = decodeURIComponent(v.replace(/\+/g, " "));
    }
  }
  return { ticket: out.ticket, error: out.error, role: out.role };
}

async function takePending(): Promise<Pending | null> {
  const raw = await storage.get(KEY);
  await storage.remove(KEY);
  if (!raw) return null;
  try {
    const pending = JSON.parse(raw) as Pending;
    return Date.now() - pending.at < MAX_AGE_MS ? pending : null;
  } catch {
    return null;
  }
}

/** Finish a sign-in from the link it came back with. Safe to call twice with the same link. */
export async function completeGoogle(answer: { ticket?: string; error?: string; role?: string }): Promise<GoogleResult> {
  if (!answer.ticket) {
    if (!answer.error) return { kind: "none" };
    await storage.remove(KEY);
    return { kind: "error", error: answer.error, role: answer.role };
  }
  if (taken.has(answer.ticket)) return { kind: "none" };
  taken.add(answer.ticket);
  const pending = await takePending();
  if (!pending) return { kind: "error", error: "expired" };
  try {
    const response = await api.googleExchange(answer.ticket, pending.verifier);
    return { kind: "signed-in", response, remember: pending.remember };
  } catch (e) {
    if (e instanceof ApiError && e.status === 0) return { kind: "error", error: "offline" };
    if (e instanceof ApiError && e.status === 403) return { kind: "error", error: "suspended" };
    return { kind: "error", error: "expired" };
  }
}

/** Sign in or up with Google from the screen of account type `role`. On the web version the page
 * leaves for Google (and /app/auth finishes it), so this returns "none" there. */
export async function signInWithGoogle(role: GoogleRole, remember: boolean): Promise<GoogleResult> {
  const { verifier, challenge } = await pkcePair();
  await storage.set(KEY, JSON.stringify({ verifier, remember, role, at: Date.now() } satisfies Pending));
  const back = returnUrl();
  const url = googleStartUrl({ role, remember, returnTo: back, challenge });
  if (Platform.OS === "web") {
    window.location.assign(url);
    return { kind: "none" };
  }
  const result = await WebBrowser.openAuthSessionAsync(url, back);
  if (result.type !== "success") return { kind: "none" }; // closed or cancelled: nothing to say
  return completeGoogle(readAnswer(result.url));
}
