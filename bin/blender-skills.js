#!/usr/bin/env node
// Installs the Blender agent skills into your AI agent's skills folder.
//   npx @el4cteo/blender-skills [install|uninstall|list] [--agent claude|agents|codex|opencode|gemini|copilot|cursor|all|auto]...
//                               [--project DIR] [--skills a,b]
// Defaults: install, --agent claude --agent agents, user scope. "agents" = ~/.agents/skills, read by
// Codex, OpenCode, Gemini CLI, GitHub Copilot and Cursor. "auto" detects the agent/environment.
"use strict";
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const ROOT = path.resolve(__dirname, "..");
const SKILLS = path.join(ROOT, "skills");
const AGENTS = require(path.join(ROOT, "agents.json"));
const ALL = AGENTS.all;
const writeLine = (value) => fs.writeSync(1, `${value}\n`);

const HELP = `blender-skills: install the Blender agent skills

Usage:
  npx @el4cteo/blender-skills [install|uninstall|list] [options]

Options:
  --agent <name>   claude, agents, codex, opencode, gemini, copilot, cursor, all or auto (repeatable, or a,b)
                   default: claude and agents ("agents" is read by Codex, OpenCode, Gemini CLI, Copilot, Cursor)
                   auto detects OpenCode/Claude/Codex/Cursor/Gemini/Copilot from env/project dirs; falls back to agents
  --project <dir>  install into that project instead of your home folder
  --skills <a,b>   only these skills (default: all)
  -h, --help       this message
  -v, --version    the version`;

function detectAgents(project) {
  const root = project || process.cwd();
  const home = os.homedir();
  const env = process.env;
  const has = (p) => fs.existsSync(p);
  const agents = [];
  const add = (name) => { if (!agents.includes(name)) agents.push(name); };
  const xdgConfig = env.XDG_CONFIG_HOME || path.join(home, ".config");

  if (
    env.OPENCODE_SESSION_ID || env.OPENCODE || env.OPENCODE_CONFIG ||
    has(path.join(root, ".opencode")) ||
    has(path.join(root, "opencode.json")) || has(path.join(root, "opencode.jsonc")) ||
    has(path.join(root, ".opencode", "opencode.json")) || has(path.join(root, ".opencode", "opencode.jsonc")) ||
    has(path.join(xdgConfig, "opencode"))
  ) return ["opencode"];

  if (env.CLAUDECODE || env.CLAUDE_CODE || env.CLAUDE_CONFIG_DIR ||
      has(path.join(root, ".claude")) || has(path.join(root, "CLAUDE.md")) || has(path.join(home, ".claude"))) add("claude");

  if (env.CODEX_HOME || env.CODEX_SESSION_ID || env.CODEX_ENV ||
      has(path.join(root, ".codex")) || has(path.join(home, ".codex"))) add("codex");

  if (env.CURSOR_AGENT || env.CURSOR_SESSION_ID || env.CURSOR_HOME ||
      has(path.join(root, ".cursor")) || has(path.join(home, ".cursor"))) add("cursor");

  if (env.GEMINI_CLI || env.GEMINI_SESSION_ID || env.GEMINI_HOME ||
      has(path.join(root, ".gemini")) || has(path.join(home, ".gemini"))) add("gemini");

  if (env.COPILOT_HOME || env.GITHUB_COPILOT_SESSION || has(path.join(root, ".github", "skills")) || has(path.join(home, ".copilot"))) add("copilot");

  if (has(path.join(root, ".agents")) || has(path.join(home, ".agents"))) add("agents");

  return agents.length ? agents : ["agents"];
}

function targetDir(agent, project) {
  const spec = AGENTS.agents[agent];
  if (!spec) {
    throw new Error(`unknown agent "${agent}" (${[...Object.keys(AGENTS.agents), "all", "auto"].join(", ")})`);
  }
  return project
    ? path.join(project, ...spec.project.split("/"))
    : path.join(os.homedir(), ...spec.user.split("/"));
}

function parse(argv) {
  const o = { cmd: "install", agents: [], project: "", skills: [] };
  const need = (i, flag) => {
    if (i + 1 >= argv.length || argv[i + 1].startsWith("-")) throw new Error(`${flag} needs a value`);
    return argv[i + 1];
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (["install", "uninstall", "list"].includes(a) && i === 0) o.cmd = a;
    else if (a === "--agent") o.agents.push(...need(i++, a).split(",").filter(Boolean));
    else if (a === "--project") o.project = path.resolve(need(i++, a));
    else if (a === "--skills") o.skills.push(...need(i++, a).split(",").filter(Boolean));
    else if (a === "--uninstall") o.cmd = "uninstall";
    else if (a === "-h" || a === "--help") o.cmd = "help";
    else if (a === "-v" || a === "--version") o.cmd = "version";
    else throw new Error(`unknown argument "${a}"`);
  }
  if (!o.agents.length) o.agents = [...AGENTS.default];
  if (o.agents.includes("all")) o.agents = [...ALL];
  return o;
}

function available() {
  return fs
    .readdirSync(SKILLS, { withFileTypes: true })
    .filter((d) => d.isDirectory() && fs.existsSync(path.join(SKILLS, d.name, "SKILL.md")))
    .map((d) => d.name)
    .sort();
}

function existingPath(p) {
  try { return fs.lstatSync(p); } catch (e) { if (e.code === "ENOENT") return null; throw e; }
}

function copyFiles(root) {
  const files = [];
  function visit(dir, rel = "") {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      if (entry.name === ".blender-agent-skills-managed" || entry.name === "__pycache__" || entry.name.endsWith(".pyc")) continue;
      const childRel = path.join(rel, entry.name);
      const child = path.join(dir, entry.name);
      if (entry.isDirectory()) visit(child, childRel);
      else if (entry.isFile()) files.push(childRel);
      else throw new Error(`cannot verify legacy install containing special file: ${child}`);
    }
  }
  visit(root);
  return files.sort();
}

function isLegacyCopy(to, source) {
  try {
    const targetFiles = copyFiles(to);
    const sourceFiles = copyFiles(source);
    return targetFiles.length === sourceFiles.length && targetFiles.every((name, i) =>
      name === sourceFiles[i] && fs.readFileSync(path.join(to, name)).equals(fs.readFileSync(path.join(source, name))));
  } catch (e) {
    if (e.code === "ENOENT" || e.code === "ENOTDIR") return false;
    throw e;
  }
}

function isManagedTarget(to, source) {
  const stat = existingPath(to);
  if (!stat) return false;
  if (stat.isSymbolicLink()) {
    try { return fs.realpathSync(to) === fs.realpathSync(source); }
    catch (e) { if (e.code === "ENOENT") return false; throw e; }
  }
  const marker = path.join(to, ".blender-agent-skills-managed");
  return (fs.existsSync(marker) &&
    fs.readFileSync(marker, "utf8").trim() === "@el4cteo/blender-skills") || isLegacyCopy(to, source);
}

function main(argv) {
  const o = parse(argv);
  if (o.cmd === "help") return writeLine(HELP);
  if (o.cmd === "version") return writeLine(require("../package.json").version);
  const skills = available();
  if (o.cmd === "list") return writeLine(skills.join("\n"));
  for (const s of o.skills) if (!skills.includes(s)) throw new Error(`no skill "${s}"; run  blender-skills list`);
  if (o.skills.length && !o.skills.some((s) => skills.includes(s))) throw new Error("--skills must name at least one available skill");
  const chosen = o.skills.length ? skills.filter((s) => o.skills.includes(s)) : skills;
  const seen = new Set();
  const agents = o.agents.includes("auto")
    ? [...new Set(o.agents.filter((a) => a !== "auto").concat(detectAgents(o.project)))]
    : o.agents;
  const preflightTargets = new Set();
  for (const agent of agents) {
    const dst = targetDir(agent, o.project);
    if (preflightTargets.has(dst)) continue;
    preflightTargets.add(dst);
    for (const name of chosen) {
      const to = path.join(dst, name);
      if (existingPath(to) && !isManagedTarget(to, path.join(SKILLS, name))) {
        throw new Error(`refusing to replace unowned target: ${to}; move it or back it up first`);
      }
    }
  }
  for (const agent of agents) {
    const dst = targetDir(agent, o.project);
    if (seen.has(dst)) continue; // codex and agents share a folder
    seen.add(dst);
    // Recheck immediately before mutation in case the target changed after preflight.
    for (const name of chosen) {
      const to = path.join(dst, name);
      if (existingPath(to) && !isManagedTarget(to, path.join(SKILLS, name))) {
        throw new Error(`refusing to replace unowned target: ${to}; move it or back it up first`);
      }
    }
    if (o.cmd === "install") fs.mkdirSync(dst, { recursive: true });
    for (const name of chosen) {
      const to = path.join(dst, name);
      if (existingPath(to)) {
        fs.rmSync(to, { recursive: true, force: true });
      }
      if (o.cmd === "install") {
        fs.cpSync(path.join(SKILLS, name), to, {
          recursive: true,
          filter: (src) => !/(^|[\\/])__pycache__([\\/]|$)|\.pyc$/.test(src),
        });
        fs.writeFileSync(path.join(to, ".blender-agent-skills-managed"), "@el4cteo/blender-skills\n");
      }
    }
    console.log(`${o.cmd === "install" ? "installed" : "removed"} ${chosen.length} skills -> ${dst} (${agent})`);
  }
}

try {
  main(process.argv.slice(2));
} catch (e) {
  console.error(`blender-skills: ${e.message}`);
  process.exit(1);
}
