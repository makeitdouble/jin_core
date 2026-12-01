const fs = require("node:fs");
const {spawnSync} = require("node:child_process");

const virtualEnvironmentPython = process.platform === "win32"
  ? ".venv/Scripts/python.exe"
  : ".venv/bin/python";
const python = fs.existsSync(virtualEnvironmentPython)
  ? virtualEnvironmentPython
  : "python";

const result = spawnSync(python, ["-m", "tests.run_unittest"], {
  stdio: "inherit",
});

if (result.error) {
  console.error(`Could not start ${python}: ${result.error.message}`);
  process.exit(1);
}

process.exit(result.status ?? 1);
