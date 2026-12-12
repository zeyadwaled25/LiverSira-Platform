// Copies the web app's words and API types into the mobile app, so both apps say the same thing in
// English and Arabic and read the same API shapes. Run it after changing frontend/src/strings.ts or
// frontend/src/apiTypes.ts: `npm run sync-shared`. `npm run sync-shared -- --check` fails when a copy
// is out of date (CI runs it).
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const web = join(here, "..", "..", "frontend", "src");
const shared = join(here, "..", "src", "shared");
const FILES = ["strings.ts", "apiTypes.ts"];
const HEADER = "// Copied from frontend/src by mobile/scripts/sync-shared.mjs. Do not edit: change the web file and run\n// `npm run sync-shared`.\n\n";

const check = process.argv.includes("--check");
let stale = [];
for (const name of FILES) {
  const wanted = HEADER + readFileSync(join(web, name), "utf8");
  const target = join(shared, name);
  let current = null;
  try {
    current = readFileSync(target, "utf8");
  } catch {}
  if (current === wanted) continue;
  if (check) stale.push(name);
  else writeFileSync(target, wanted);
}
if (stale.length) {
  console.error(`Out of date: ${stale.join(", ")}. Run \`npm run sync-shared\` in mobile/.`);
  process.exit(1);
}
