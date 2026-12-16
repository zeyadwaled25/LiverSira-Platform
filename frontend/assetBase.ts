import type { RenderBuiltAssetUrl } from "vite";

/**
 * ASSET_BASE_URL, read at build time: where the built files in `assets/` (hashed JS, CSS, fonts and UI
 * images) are served from, such as a CDN in front of this app. Unset: from the app itself, as before.
 *
 * Only those files: `index.html`, the files of `public/` (the favicon), every API call and every case
 * image keep this app's own address, so nothing behind sign-in and nothing about a patient goes through
 * the CDN.
 */
export function assetBase(value: string | undefined): string | undefined {
  const text = value?.trim();
  if (!text) return undefined;
  let url: URL;
  try {
    url = new URL(text);
  } catch {
    throw new Error(`ASSET_BASE_URL is not a URL: ${text}`);
  }
  if (url.protocol !== "https:" && url.protocol !== "http:") throw new Error("ASSET_BASE_URL must be an http(s) URL");
  if (url.search || url.hash || url.username || url.password)
    throw new Error("ASSET_BASE_URL takes no query, fragment or credentials");
  return url.href.replace(/\/+$/, "");
}

/** Vite's `experimental.renderBuiltUrl`: the CDN address of a built asset, the default for anything else. */
export function assetUrls(base: string | undefined): RenderBuiltAssetUrl | undefined {
  if (!base) return undefined;
  return (filename, { type }) =>
    type === "asset" && filename.startsWith("assets/") ? `${base}/${filename}` : undefined;
}
