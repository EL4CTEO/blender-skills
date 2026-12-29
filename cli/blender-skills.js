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
const ALL = ["claude", "agents", "opencode", "gemini", "copilot", "cursor"];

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
  const home = os.homedir();
  const env = process.env;
  const user = {
    claude: [env.CLAUDE_CONFIG_DIR || path.join(home, ".claude"), "skills"],
    agents: [home, ".agents", "skills"],
    codex: [home, ".agents", "skills"],
    opencode: [env.XDG_CONFIG_HOME || path.join(home, ".config"), "opencode", "skills"],
    gemini: [home, ".gemini", "skills"],
    copilot: [home, ".copilot", "skills"],
    cursor: [home, ".cursor", "skills"],
  };
  const proj = {
    claude: [".claude", "skills"],
    agents: [".agents", "skills"],
    codex: [".agents", "skills"],
    opencode: [".opencode", "skills"],
    gemini: [".gemini", "skills"],
    copilot: [".github", "skills"],
    cursor: [".cursor", "skills"],
  };
  return project ? path.join(project, ...proj[agent]) : path.join(...user[agent]);
}

function parse(argv) {
  const o = { cmd: "install", agents: [], project: "", skills: [] };
  const need = (i, flag) => {
    if (!argv[i + 1]?.trim() || argv[i + 1].startsWith("-")) throw new Error(`${flag} needs a value`);
    return argv[i + 1];
  };
  const csv = (i, flag) => {
    const values = need(i, flag).split(",").map((value) => value.trim()).filter(Boolean);
    if (!values.length) throw new Error(`${flag} needs a value`);
    return values;
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (["install", "uninstall", "list"].includes(a) && i === 0) o.cmd = a;
    else if (a === "--agent") o.agents.push(...csv(i++, a));
    else if (a === "--project") o.project = path.resolve(need(i++, a));
    else if (a === "--skills") o.skills.push(...csv(i++, a));
    else if (a === "--uninstall") o.cmd = "uninstall";
    else if (a === "-h" || a === "--help") o.cmd = "help";
    else if (a === "-v" || a === "--version") o.cmd = "version";
    else throw new Error(`unknown argument "${a}"`);
  }
  const supported = [...ALL, "codex", "all", "auto"];
  for (const agent of o.agents) {
    if (!supported.includes(agent)) throw new Error(`unknown agent "${agent}" (${supported.join(", ")})`);
  }
  if (!o.agents.length) o.agents = ["claude", "agents"];
  if (o.agents.includes("all")) o.agents = ALL;
  return o;
}

function available() {
  return fs
    .readdirSync(SKILLS, { withFileTypes: true })
    .filter((d) => d.isDirectory() && fs.existsSync(path.join(SKILLS, d.name, "SKILL.md")))
    .map((d) => d.name)
    .sort();
}

// A skills folder linked to this checkout must not be replaced or removed: it is the source.
// The file ID also matches when the checkout is reached through a subst drive or a share.
function isSource(dir) {
  if (!fs.existsSync(dir)) return false;
  if (fs.realpathSync(dir) === fs.realpathSync(SKILLS)) return true;
  const [a, b] = [dir, SKILLS].map((d) => fs.statSync(d, { bigint: true }));
  return a.ino !== 0n && a.ino === b.ino && a.dev === b.dev;
}

function installSkill(name, dst) {
  const to = path.join(dst, name);
  const staging = fs.mkdtempSync(path.join(dst, ".blender-skills-"));
  const next = path.join(staging, "new");
  const previous = path.join(staging, "previous");
  let keepPrevious = false;
  try {
    fs.cpSync(path.join(SKILLS, name), next, {
      recursive: true,
      filter: (src) => !/(^|[\\/])__pycache__([\\/]|$)|\.pyc$/.test(src),
    });
    try {
      fs.renameSync(to, previous);
      keepPrevious = true;
    } catch (error) {
      if (error.code !== "ENOENT") throw error;
    }
    try {
      fs.renameSync(next, to);
    } catch (error) {
      if (keepPrevious) {
        try {
          fs.renameSync(previous, to);
        } catch (restoreError) {
          throw new Error(`${error.message}; previous skill kept at ${previous}: ${restoreError.message}`);
        }
        keepPrevious = false;
      }
      throw error;
    }
    keepPrevious = false;
  } finally {
    if (!keepPrevious) fs.rmSync(staging, { recursive: true, force: true });
  }
}

function main(argv) {
  const o = parse(argv);
  if (o.cmd === "help") return console.log(HELP);
  if (o.cmd === "version") return console.log(require("../package.json").version);
  const skills = available();
  if (o.cmd === "list") return console.log(skills.join("\n"));
  const mapping = path.join(SKILLS, "blender-core", "scripts", "skill_aliases.txt");
  const aliases = new Map(fs.readFileSync(mapping, "utf8").trim().split(/\r?\n/).map(line => line.split(/\s+/)));
  if (o.cmd === "uninstall") {
    // Removing a legacy copy must never remove the broader, newly installed skill.
    for (const name of aliases.keys()) if (/^blender-[a-z0-9-]+$/.test(name)) skills.push(name);
  } else {
    o.skills = o.skills.map(name => aliases.get(name) || name);
  }
  for (const s of o.skills) if (!skills.includes(s)) throw new Error(`no skill "${s}"; run blender-skills list`);
  const chosen = o.skills.length ? skills.filter((s) => o.skills.includes(s)) : skills;
  const seen = new Set();
  const agents = o.agents.includes("auto")
    ? [...new Set(o.agents.filter((a) => a !== "auto").concat(detectAgents(o.project)))]
    : o.agents;
  for (const agent of agents) {
    const dst = targetDir(agent, o.project);
    if (seen.has(dst)) continue; // codex and agents share a folder
    seen.add(dst);
    if (isSource(dst)) {
      console.warn(`${dst} is this checkout's own skills folder. Left unchanged (${agent})`);
      continue;
    }
    if (o.cmd === "install") fs.mkdirSync(dst, { recursive: true });
    let count = 0;
    for (const [old, current] of aliases) {
      if (o.cmd === "install" && chosen.includes(current) && /^blender-[a-z0-9-]+$/.test(old)
          && fs.existsSync(path.join(dst, old, "SKILL.md"))) {
        console.warn(`${old} is now in ${current}. Review the old copy before removing it with uninstall --skills ${old}.`);
      }
    }
    for (const name of chosen) {
      const to = path.join(dst, name);
      if (o.cmd === "uninstall") {
        try {
          fs.rmSync(to, { recursive: true });
          count++;
        } catch (error) {
          if (error.code !== "ENOENT") throw error;
        }
      } else {
        installSkill(name, dst);
        count++;
      }
    }
    console.log(`${o.cmd === "install" ? "installed" : "removed"} ${count} skills -> ${dst} (${agent})`);
  }
}

try {
  main(process.argv.slice(2));
} catch (e) {
  console.error(`blender-skills: ${e.message}`);
  process.exit(1);
}
