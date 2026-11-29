import {readdir} from "node:fs/promises";
import {fileURLToPath} from "node:url";
import {resolve} from "node:path";
import {spawnSync} from "node:child_process";

const root = fileURLToPath(new URL("../", import.meta.url));
const paths = ["build-unified.mjs", "check-unified.mjs", "rehearse-unified.mjs", "rehearse-week15-workspace.mjs"].map(name => resolve(root, "scripts", name));
paths.push(resolve(root, "../scripts/week16_browser.mjs"));
async function walk(path) {for (const entry of await readdir(path, {withFileTypes: true})) {const target = resolve(path, entry.name); if (entry.isDirectory()) await walk(target); else if (/\.m?js$/.test(entry.name)) paths.push(target);}}
await walk(resolve(root, "src/app/unified"));
await walk(resolve(root, "src/features/shared-map"));
await walk(resolve(root, "src/features/unified-analytics"));
for (const name of ["shared-map-build.mjs", "check-analytics-shell.cjs", "check-analytics-live.cjs", "check-demo-shell.cjs"]) paths.push(resolve(root, "scripts", name));
for (const path of paths) {const result = spawnSync(process.execPath, ["--check", path], {encoding: "utf8"}); if (result.status !== 0) {process.stderr.write(result.stderr || `Syntax check failed: ${path}\n`); process.exit(1);}}
process.stdout.write(`Unified application syntax: ${paths.length} modules checked.\n`);
