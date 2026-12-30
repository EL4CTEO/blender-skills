"use strict";
const { test } = require("node:test");
const assert = require("node:assert");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

const BIN = path.join(__dirname, "blender-skills.js");
const run = (...args) => spawnSync(process.execPath, [BIN, ...args], { encoding: "utf8" });
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), "bs-test-"));

test("installs every skill into a project, for every agent", () => {
  const dir = tmp();
  const r = run("--project", dir, "--agent", "all");
  assert.strictEqual(r.status, 0, r.stderr);
  for (const d of [".claude", ".agents", ".opencode", ".gemini", ".github", ".cursor"]) {
    assert.ok(fs.existsSync(path.join(dir, d, "skills", "blender-core", "SKILL.md")), d);
    assert.ok(fs.existsSync(path.join(dir, d, "skills", "blender-core", "scripts", "_bpyx.py")), d);
  }
  fs.rmSync(dir, { recursive: true, force: true });
});

test("--skills installs only those, and uninstall removes them", () => {
  const dir = tmp();
  assert.strictEqual(run("--project", dir, "--agent", "claude", "--skills", "blender-core,blender-asset-qa").status, 0);
  const skills = path.join(dir, ".claude", "skills");
  assert.deepStrictEqual(fs.readdirSync(skills).sort(), ["blender-asset-qa", "blender-core"]);
  assert.strictEqual(run("uninstall", "--project", dir, "--agent", "claude", "--skills", "blender-core").status, 0);
  assert.deepStrictEqual(fs.readdirSync(skills), ["blender-asset-qa"]);
  fs.rmSync(dir, { recursive: true, force: true });
});

test("former skill names install once and removing an old copy preserves its replacement", (t) => {
  const dir = tmp();
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const args = ["--project", dir, "--agent", "claude", "--skills"];
  const root = path.join(dir, ".claude", "skills");
  const old = path.join(root, "blender-texturing");
  fs.mkdirSync(old, { recursive: true });
  fs.writeFileSync(path.join(old, "SKILL.md"), "custom content");
  const result = run(...args, "blender-texturing,blender-pbr-materials,blender-interchange-qa,blender-time-of-day,blender-workflow-recipes");
  assert.strictEqual(result.status, 0, result.stderr);
  assert.match(result.stderr, /blender-texturing/);
  assert.match(result.stdout, /installed 4 skills/);
  assert.strictEqual(fs.readFileSync(path.join(old, "SKILL.md"), "utf8"), "custom content");
  assert.strictEqual(run("uninstall", ...args, "blender-texturing").status, 0);
  assert.ok(!fs.existsSync(old));
  for (const [name, file] of [["pbr-materials", "decal"], ["pbr-materials", "smart_material"],
    ["export-pipelines", "check_export"], ["weather-fx", "scene_mood"], ["core", "run_in_blender"]]) {
    assert.ok(fs.existsSync(path.join(root, "blender-" + name, "scripts", file + ".py")));
  }
});

test("a reinstall replaces a stale skill folder", () => {
  const dir = tmp();
  run("--project", dir, "--agent", "claude", "--skills", "blender-core");
  const stale = path.join(dir, ".claude", "skills", "blender-core", "stale.txt");
  fs.writeFileSync(stale, "old");
  run("--project", dir, "--agent", "claude", "--skills", "blender-core");
  assert.ok(!fs.existsSync(stale));
  fs.rmSync(dir, { recursive: true, force: true });
});

test("list, version and bad input", () => {
  assert.ok(run("list").stdout.split("\n").includes("blender-core"));
  assert.match(run("--version").stdout, /^\d+\.\d+\.\d+/);
  assert.notStrictEqual(run("--agent", "nope", "--project", tmp()).status, 0);
  assert.notStrictEqual(run("--skills", "nope").status, 0);
  assert.notStrictEqual(run("--bogus").status, 0);
});

test("invalid installer selections leave the project untouched", (t) => {
  const dir = tmp();
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  for (const flags of [["--agent", "claude,nope"], ["--agent", "all,nope"], ["--skills", ","]]) {
    const result = run("--project", dir, ...flags);
    assert.notStrictEqual(result.status, 0);
    assert.deepStrictEqual(fs.readdirSync(dir), []);
  }
  const uninstall = run("uninstall", "--project", dir, "--agent", "codex");
  assert.strictEqual(uninstall.status, 0, uninstall.stderr);
  assert.match(uninstall.stdout, /removed 0 skills/);
  assert.deepStrictEqual(fs.readdirSync(dir), []);
});

test("a failed promotion restores the previous installed copy", (t) => {
  const dir = tmp();
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const args = ["--project", dir, "--agent", "claude", "--skills", "blender-core"];
  assert.strictEqual(run(...args).status, 0);
  const installed = path.join(dir, ".claude", "skills");
  const previous = path.join(installed, "blender-core", "previous.txt");
  fs.writeFileSync(previous, "original contents");
  const inject = path.join(dir, "fail-promotion.cjs");
  fs.writeFileSync(inject, `
    const fs = require('node:fs');
    const path = require('node:path');
    const rename = fs.renameSync;
    fs.renameSync = (src, dst) => {
      if (path.basename(src) === 'new') throw new Error('test promotion failure');
      rename(src, dst);
    };
  `);
  const result = spawnSync(process.execPath, ["--require", inject, BIN, ...args], { encoding: "utf8" });
  assert.notStrictEqual(result.status, 0);
  assert.match(result.stderr, /test promotion failure/);
  assert.deepStrictEqual(fs.readdirSync(installed), ["blender-core"]);
  assert.strictEqual(fs.readFileSync(previous, "utf8"), "original contents");
});

test("PowerShell preserves an installed skill when a source file is locked", { skip: process.platform !== "win32" }, (t) => {
  const dir = tmp();
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const checkout = path.join(dir, "checkout");
  for (const folder of ["install", "skills/blender-core"]) {
    fs.cpSync(path.join(__dirname, "..", folder), path.join(checkout, folder), { recursive: true });
  }
  const project = path.join(dir, "project [copy]");
  const root = path.join(project, ".agents", "skills");
  const marker = path.join(root, "blender-core", "previous.txt");
  const result = spawnSync("powershell.exe", ["-NoProfile", "-NonInteractive", "-Command", `
    $ErrorActionPreference = "Stop"
    $options = @{ Project = $env:BAS_TEST_PROJECT; Agent = "codex"; Skills = "blender-core" }
    ./install/install.ps1 @options
    Set-Content -LiteralPath (Join-Path $env:BAS_TEST_PROJECT ".agents/skills/blender-core/previous.txt") -Value "original contents"
    $file = Get-Item -LiteralPath "skills/blender-core/scripts/run_in_blender.py"
    $lock = $file.Open("Open", "Read", "None")
    try {
      ./install/install.ps1 @options
      throw "Expected a sharing violation"
    } catch [System.IO.IOException] {
      Write-Output "copy failed"
    } finally {
      $lock.Dispose()
    }
  `], { cwd: checkout, env: { ...process.env, BAS_TEST_PROJECT: project }, encoding: "utf8" });
  assert.strictEqual(result.status, 0, result.stderr);
  assert.match(result.stdout, /copy failed/);
  assert.deepStrictEqual(fs.readdirSync(root), ["blender-core"]);
  assert.ok(fs.existsSync(path.join(root, "blender-core", "scripts", "run_in_blender.py")));
  assert.strictEqual(fs.readFileSync(marker, "utf8").trim(), "original contents");
});

test("--agent auto detects OpenCode and installs only the matching target", () => {
  const dir = tmp();
  fs.mkdirSync(path.join(dir, ".opencode"), { recursive: true });
  const r = spawnSync(process.execPath, [
    BIN, "install", "--project", dir, "--agent", "auto", "--skills", "blender-core",
  ], {
    encoding: "utf8",
    env: { ...process.env, OPENCODE_SESSION_ID: "test-session" },
  });
  assert.strictEqual(r.status, 0, r.stderr);
  assert.ok(fs.existsSync(path.join(dir, ".opencode", "skills", "blender-core", "SKILL.md")));
  assert.ok(!fs.existsSync(path.join(dir, ".claude", "skills", "blender-core", "SKILL.md")));
  assert.ok(!fs.existsSync(path.join(dir, ".agents", "skills", "blender-core", "SKILL.md")));
  fs.rmSync(dir, { recursive: true, force: true });
});

test("user installs follow CLAUDE_CONFIG_DIR and XDG_CONFIG_HOME", (t) => {
  const home = tmp();
  t.after(() => fs.rmSync(home, { recursive: true, force: true }));
  const env = {
    ...process.env, HOME: home, USERPROFILE: home,
    CLAUDE_CONFIG_DIR: path.join(home, "claude-work"), XDG_CONFIG_HOME: path.join(home, "xdg"),
  };
  const args = ["--agent", "claude,opencode", "--skills", "blender-core"];
  const r = spawnSync(process.execPath, [BIN, "install", ...args], { encoding: "utf8", env });
  assert.strictEqual(r.status, 0, r.stderr);
  const installed = [path.join(home, "claude-work", "skills"), path.join(home, "xdg", "opencode", "skills")];
  for (const dir of installed) assert.ok(fs.existsSync(path.join(dir, "blender-core", "SKILL.md")), dir);
  assert.ok(!fs.existsSync(path.join(home, ".claude")));
  assert.ok(!fs.existsSync(path.join(home, ".config")));
  assert.strictEqual(spawnSync(process.execPath, [BIN, "uninstall", ...args], { env }).status, 0);
  for (const dir of installed) assert.deepStrictEqual(fs.readdirSync(dir), []);
});

test("comma lists trim whitespace and repeated --skills accumulates", () => {
  const dir = tmp();
  const r = run("--project", dir, "--agent", "claude, agents", "--skills", "blender-core,", "--skills", " blender-asset-qa");
  assert.strictEqual(r.status, 0, r.stderr);
  for (const agent of [".claude", ".agents"]) {
    assert.deepStrictEqual(fs.readdirSync(path.join(dir, agent, "skills")).sort(), ["blender-asset-qa", "blender-core"]);
  }
  fs.rmSync(dir, { recursive: true, force: true });
});

test("a skills folder linked to the checkout keeps the source skills", (t) => {
  const dir = tmp();
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  const checkout = path.join(dir, "checkout");
  for (const part of ["cli", "install", "skills", "package.json"]) {
    fs.cpSync(path.join(__dirname, "..", part), path.join(checkout, part), { recursive: true });
  }
  const project = path.join(dir, "project");
  fs.mkdirSync(path.join(project, ".claude"), { recursive: true });
  fs.symlinkSync(path.join(checkout, "skills"), path.join(project, ".claude", "skills"), "junction");
  const cli = [process.execPath, path.join(checkout, "cli", "blender-skills.js")];
  const commands = [[...cli, "install"], [...cli, "uninstall"]];
  if (process.platform === "win32") {
    const ps = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path.join(checkout, "install", "install.ps1")];
    commands.push(ps, [...ps, "-Link"], [...ps, "-Uninstall"]);
  } else {
    const shell = ["bash", path.join(checkout, "install", "install.sh")];
    commands.push(shell, [...shell, "--copy"], [...shell, "--uninstall"]);
  }
  const names = () => fs.readdirSync(path.join(checkout, "skills")).sort();
  const before = names();
  for (const [bin, ...args] of commands) {
    const dash = args.includes("-File") ? "-" : "--";
    const r = spawnSync(bin, [...args, `${dash}project`, project, `${dash}agent`, "claude,agents", `${dash}skills`, "blender-core"], { encoding: "utf8" });
    assert.strictEqual(r.status, 0, r.stderr);
    // PowerShell prints warnings on stdout and wraps them, even inside a word.
    assert.match((r.stdout + r.stderr).replace(/\s+/g, ""), /ownskillsfolder/);
    assert.deepStrictEqual(names(), before);
    assert.ok(fs.lstatSync(path.join(checkout, "skills", "blender-core")).isDirectory());
    assert.ok(fs.existsSync(path.join(checkout, "skills", "blender-core", "SKILL.md")));
    // Other agents in the same command are still handled.
    assert.strictEqual(fs.existsSync(path.join(project, ".agents", "skills", "blender-core")), !/uninstall/i.test(args.join()));
  }
});

test("project installs work with HOME unset", () => {
  const dir = tmp();
  const env = { ...process.env };
  delete env.HOME;
  const r = spawnSync(process.execPath, [BIN, "install", "--project", dir, "--agent", "claude", "--skills", "blender-core"], {
    encoding: "utf8",
    env,
  });
  assert.strictEqual(r.status, 0, r.stderr);
  assert.ok(fs.existsSync(path.join(dir, ".claude", "skills", "blender-core", "SKILL.md")));
  fs.rmSync(dir, { recursive: true, force: true });
});
