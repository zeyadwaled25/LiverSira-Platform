// @vitest-environment node
// Node only (it runs a real build): outside tsconfig.json, whose types are the browser's.
import { mkdtempSync, readdirSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { build } from "vite";
import { afterAll, describe, expect, it } from "vitest";
import { assetBase, assetUrls } from "./assetBase";

const CDN = "https://cdn.example.com/liversira";
const ROOT = __dirname;
const outDirs: string[] = [];

async function buildWith(value: string | undefined) {
  const outDir = mkdtempSync(join(tmpdir(), "liversira-build-"));
  outDirs.push(outDir);
  const before = process.env.ASSET_BASE_URL;
  if (value === undefined) delete process.env.ASSET_BASE_URL;
  else process.env.ASSET_BASE_URL = value;
  try {
    await build({ root: ROOT, logLevel: "silent", build: { outDir, emptyOutDir: true } });
  } finally {
    if (before === undefined) delete process.env.ASSET_BASE_URL;
    else process.env.ASSET_BASE_URL = before;
  }
  const assets = join(outDir, "assets");
  const read = (name: string) => readFileSync(join(assets, name), "utf8");
  const files = readdirSync(assets);
  return {
    html: readFileSync(join(outDir, "index.html"), "utf8"),
    css: files
      .filter((f) => f.endsWith(".css"))
      .map(read)
      .join("\n"),
    js: files
      .filter((f) => f.endsWith(".js"))
      .map(read)
      .join("\n"),
  };
}

afterAll(() => outDirs.forEach((dir) => rmSync(dir, { recursive: true, force: true })));

describe("ASSET_BASE_URL", () => {
  it("is optional and checked", () => {
    expect(assetBase(undefined)).toBeUndefined();
    expect(assetBase("  ")).toBeUndefined();
    expect(assetBase(`${CDN}/`)).toBe(CDN);
    expect(() => assetBase("cdn.example.com")).toThrow(/not a URL/);
    expect(() => assetBase("ftp://cdn.example.com")).toThrow(/http/);
    expect(() => assetBase(`${CDN}?v=1`)).toThrow(/query/);
    expect(assetUrls(undefined)).toBeUndefined();
  });

  it("moves only the built assets: never index.html's own files, an API call or a case image", () => {
    const url = assetUrls(CDN)!;
    const at = (type: "asset" | "public", filename: string) =>
      url(filename, { type, hostId: "", hostType: "js", ssr: false });
    expect(at("asset", "assets/index-abc.js")).toBe(`${CDN}/assets/index-abc.js`);
    expect(at("public", "favicon.svg")).toBeUndefined();
    expect(at("asset", "api/cases/1/image")).toBeUndefined();
  });

  it("unset: the build loads everything from the app, as before", async () => {
    const { html, css, js } = await buildWith(undefined);
    expect(html).toMatch(/src="\/assets\/index-[\w-]+\.js"/);
    expect(html).toMatch(/href="\/assets\/index-[\w-]+\.css"/);
    expect(css).toMatch(/url\(\/assets\/inter-[\w-]+\.woff2\)/);
    expect(html + css + js).not.toContain("cdn.example.com");
  }, 60_000);

  it("set: scripts, styles and fonts load from it; the favicon and the API stay on the app", async () => {
    const { html, css, js } = await buildWith(`${CDN}/`);
    expect(html).toMatch(new RegExp(`src="${CDN}/assets/index-[\\w-]+\\.js"`));
    expect(html).toMatch(new RegExp(`href="${CDN}/assets/index-[\\w-]+\\.css"`));
    expect(html).toContain('href="/favicon.svg"');
    expect(css).toMatch(new RegExp(`url\\(${CDN}/assets/inter-[\\w-]+\\.woff2\\)`));
    expect(css).not.toMatch(/url\(\/assets\//);
    // The app's code holds no CDN address: API calls and case images keep the app's own origin.
    expect(js).not.toContain("cdn.example.com");
  }, 60_000);
});
