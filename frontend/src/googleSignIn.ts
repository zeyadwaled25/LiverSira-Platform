// Google sign-in in the browser. The server runs the whole OAuth flow (backend identity/google.py):
// this page only starts it with a PKCE challenge and, back on /auth/google, trades the one-time ticket
// and the verifier for a token. The verifier never leaves this browser until that last request.
import { apiElsewhere, googleStartUrl } from "./api";

const KEY = "liversira.google";
const MAX_AGE_MS = 15 * 60 * 1000;

export interface PendingGoogle {
  verifier: string;
  remember: boolean;
  role: "DOCTOR" | "PATIENT";
  /** The sign-in page's mode, to go back to it on an error. */
  mode: "login" | "signup";
  /** Where the user was going before signing in. */
  from?: string;
  at: number;
}

function base64url(bytes: Uint8Array): string {
  let text = "";
  bytes.forEach((b) => (text += String.fromCharCode(b)));
  return btoa(text).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

/** The PKCE S256 challenge of a verifier (RFC 7636): base64url of its SHA-256. */
export async function challengeOf(verifier: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier));
  return base64url(new Uint8Array(digest));
}

export async function pkcePair(): Promise<{ verifier: string; challenge: string }> {
  const verifier = base64url(crypto.getRandomValues(new Uint8Array(32)));
  return { verifier, challenge: await challengeOf(verifier) };
}

/** Leave for Google. Inside a frame (the Hugging Face Space page) Google refuses to show, so the
 * sign-in opens in a new tab and finishes there. */
export async function startGoogleSignIn(pending: Omit<PendingGoogle, "verifier" | "at">): Promise<void> {
  const { verifier, challenge } = await pkcePair();
  const saved: PendingGoogle = { ...pending, verifier, at: Date.now() };
  // localStorage, not sessionStorage: the new tab opened from a frame must read it too.
  localStorage.setItem(KEY, JSON.stringify(saved));
  const returnTo = apiElsewhere ? `${window.location.origin}/auth/google` : "/auth/google";
  const url = googleStartUrl({ role: pending.role, remember: pending.remember, returnTo, challenge });
  let framed = false;
  try {
    framed = window.self !== window.top;
  } catch {
    framed = true;
  }
  if (framed) window.open(url, "_blank", "noopener");
  else window.location.assign(url);
}

/** The sign-in this browser started, once: it is forgotten as it is read. */
export function takePendingGoogle(): PendingGoogle | null {
  const raw = localStorage.getItem(KEY);
  localStorage.removeItem(KEY);
  if (!raw) return null;
  try {
    const pending = JSON.parse(raw) as PendingGoogle;
    return Date.now() - pending.at < MAX_AGE_MS ? pending : null;
  } catch {
    return null;
  }
}

/** The answer in the address after `#`: `ticket`, or `error` (and `role` for "wrong_role"). */
export function readGoogleAnswer(hash: string): { ticket?: string; error?: string; role?: string } {
  const params = new URLSearchParams(hash.replace(/^#/, ""));
  return {
    ticket: params.get("ticket") ?? undefined,
    error: params.get("error") ?? undefined,
    role: params.get("role") ?? undefined,
  };
}
