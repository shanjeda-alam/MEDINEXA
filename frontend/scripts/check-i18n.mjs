// Fails when text on a page has no Bangla version, or is not passed through t().
//   npm run check:i18n
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { parse } = require("@babel/parser");
const traverse = require("@babel/traverse").default;

const root = path.resolve(import.meta.dirname, "../src");
const bn = JSON.parse(fs.readFileSync(path.join(root, "i18n/bn.json"), "utf8"));
const BENGALI = /[\u0980-\u09ff]/;
// Names and technical words that stay the same in both languages.
const SAME = new Set(["Medinexa", "AI", "Medinexa AI", "OpenStreetMap", "KB", "name@example.com", "you@example.com"]);
const TEXT_ATTRIBUTES = new Set(["placeholder", "title", "aria-label", "alt", "label", "intro", "hint", "note", "reasonLabel"]);
const TEXT_KEYS = new Set(["label", "title", "description", "detail", "cta", "alt", "link"]);
const problems = [];

function* sourceFiles(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const file = path.join(dir, entry.name);
    if (entry.isDirectory()) yield* sourceFiles(file);
    else if (file.endsWith(".js") && !file.includes(`${path.sep}i18n${path.sep}`)) yield file;
  }
}

let checked = 0;
for (const file of sourceFiles(root)) {
  const name = path.relative(root, file);
  if (name.startsWith("app/api") || name === "app/layout.js") continue;
  const legal = name === "app/privacy/page.js" || name === "app/terms/page.js"; // two full versions
  const ast = parse(fs.readFileSync(file, "utf8"), { sourceType: "module", plugins: ["jsx"] });
  const need = (text, node) => {
    checked += 1;
    const key = text.trim();
    if (!/[A-Za-z]/.test(key.replace(/\{\d\}/g, "")) || SAME.has(key)) return;
    if (!(key in bn)) problems.push(`${name}:${node.loc.start.line} no Bangla for: ${key}`);
  };
  traverse(ast, {
    CallExpression({ node }) {
      const callee = node.callee.name || "";
      if (!/^(t|te|set[A-Z]\w*(Error|Message|Msg|Success)|setError)$/.test(callee)) return;
      const visit = (arg) => {
        if (arg?.type === "StringLiteral" && arg.value) need(arg.value, arg);
        if (arg?.type === "LogicalExpression") { visit(arg.left); visit(arg.right); }
        if (arg?.type === "ConditionalExpression") { visit(arg.consequent); visit(arg.alternate); }
      };
      visit(node.arguments[0]);
    },
    NewExpression({ node }) {
      if (node.callee.name === "Error" && node.arguments[0]?.type === "StringLiteral") need(node.arguments[0].value, node);
    },
    ObjectProperty({ node }) {
      if (node.key.name === "steps" && node.value.type === "ArrayExpression") node.value.elements.forEach((e) => e.type === "StringLiteral" && need(e.value, e));
      if (TEXT_KEYS.has(node.key.name) && node.value.type === "StringLiteral" && name !== "components/LanguageSwitch.js" && !legal)
        need(node.value.value, node);
    },
    JSXText({ node, ...path_ }) {
      const text = node.value.trim();
      if (legal || !/[A-Za-z\u0980-\u09ff]{2}/.test(text) || SAME.has(text)) return;
      const inT = path_.parent?.openingElement?.name?.name === "T";
      if (!inT) problems.push(`${name}:${node.loc.start.line} text outside t(): ${text.slice(0, 60)}`);
    },
    JSXAttribute({ node }) {
      if (!TEXT_ATTRIBUTES.has(node.name.name) || node.value?.type !== "StringLiteral" || !node.value.value || legal) return;
      need(node.value.value, node); // components with label/title/intro translate it themselves
      if (["placeholder", "aria-label", "alt"].includes(node.name.name) && /[A-Za-z]/.test(node.value.value) && !SAME.has(node.value.value))
        problems.push(`${name}:${node.loc.start.line} attribute outside t(): ${node.value.value}`);
    },
  });
}
for (const [en, text] of Object.entries(bn)) {
  const slots = (value) => (value.match(/\{\d\}/g) || []).sort().join();
  if (slots(en) !== slots(text)) problems.push(`bn.json placeholders differ: ${en}`);
  if (!BENGALI.test(text)) problems.push(`bn.json has no Bangla text for: ${en}`);
}
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
console.log(`${checked} texts checked, ${Object.keys(bn).length} translations, no gaps.`);
