// Add a content hash to the stylesheet and script links in docs/index.html, so a browser or
// GitHub Pages' cache never pairs a new page with an old style.css or app.js after a deploy.
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";

const docs = new URL("../docs/", import.meta.url);
const hash = (f) => createHash("sha256").update(readFileSync(new URL(f, docs))).digest("hex").slice(0, 10);
const page = new URL("index.html", docs);
let html = readFileSync(page, "utf8");
for (const f of ["assets/style.css", "assets/app.js"]) {
  const re = new RegExp(f.replace(".", "\\.") + "(\\?v=[0-9a-f]+)?", "g");
  if (!re.test(html)) throw new Error(`${f} not linked in index.html`);
  html = html.replace(re, `${f}?v=${hash(f)}`);
}
writeFileSync(page, html);
console.log("stamped index.html");
