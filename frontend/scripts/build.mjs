import { mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const repoRoot = resolve(root, "..");
const fixturePath = resolve(repoRoot, "contracts/examples/data-packs.json");
const dataPacks = JSON.parse(await readFile(fixturePath, "utf8"));

await mkdir(resolve(root, "dist"), { recursive: true });
await writeFile(
  resolve(root, "dist/index.html"),
  `<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Freight Disruption Radar</title>
  </head>
  <body>
    <main id="root">Bootstrap build OK: ${dataPacks.length} data packs</main>
  </body>
</html>
`,
  "utf8",
);

console.log("frontend bootstrap build ok");

