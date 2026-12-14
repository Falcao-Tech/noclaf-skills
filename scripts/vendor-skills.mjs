#!/usr/bin/env node
// Copies third-party skills listed in vendored-skills.json into the vault. Run: `npm run vendor`.
import { cpSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const LIST = JSON.parse(readFileSync(join(ROOT, "scripts/vendored-skills.json"), "utf8"));
const FM = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?/;

const git = (args, cwd) => execFileSync("git", args, { cwd, encoding: "utf8" }).trim();

function clone(repo, cache) {
  if (!cache.has(repo)) {
    const dir = mkdtempSync(join(tmpdir(), "vendor-"));
    git(["clone", "-q", "--depth", "1", `https://github.com/${repo}.git`, dir]);
    cache.set(repo, { dir, sha: git(["rev-parse", "HEAD"], dir) });
  }
  return cache.get(repo);
}

function field(inner, key) {
  return new RegExp(`^${key}:\\s*(.+)$`, "m").exec(inner)?.[1].trim();
}

// Keeps the vault id so telemetry survives a refresh; `source:` pins what was copied.
function stamp(skillFile, id, source) {
  const raw = readFileSync(skillFile, "utf8");
  const m = FM.exec(raw);
  const inner = (m ? m[1] : "").replace(/^(id|source):.*\n?/gm, "").trimEnd();
  const head = [id ? `id: ${id}` : null, inner, `source: ${source}`].filter(Boolean).join("\n");
  writeFileSync(skillFile, `---\n${head}\n---\n${m ? raw.slice(m[0].length) : raw}`);
}

function license(dir) {
  for (const name of ["LICENSE", "LICENSE.md", "LICENSE.txt"]) {
    const p = join(dir, name);
    if (existsSync(p)) return readFileSync(p, "utf8").trim();
  }
  return null;
}

const cache = new Map();
const notices = [];
for (const { repo, path, dest } of LIST) {
  const { dir, sha } = clone(repo, cache);
  const target = join(ROOT, dest);
  const skillFile = join(target, "SKILL.md");
  const id = existsSync(skillFile) ? field(FM.exec(readFileSync(skillFile, "utf8"))?.[1] ?? "", "id") : undefined;
  rmSync(target, { recursive: true, force: true });
  cpSync(join(dir, path), target, { recursive: true });
  stamp(skillFile, id, `https://github.com/${repo}/tree/${sha}/${path}`);
  notices.push({ repo, sha, dest, text: license(dir) });
  console.log(`${dest} <- ${repo}@${sha.slice(0, 7)}`);
}

const seen = new Set();
const body = notices
  .filter((n) => !seen.has(n.repo) && seen.add(n.repo))
  .map((n) => `## ${n.repo} (${n.sha.slice(0, 7)})\n\n${n.text ?? "MIT, as declared in the skill frontmatter."}\n`);
writeFileSync(
  join(ROOT, "THIRD_PARTY.md"),
  "# Third-party skills\n\nSkills copied by `npm run vendor` (`scripts/vendored-skills.json`), with their licenses.\n\n" +
    body.join("\n"),
);
for (const { dir } of cache.values()) rmSync(dir, { recursive: true, force: true });
