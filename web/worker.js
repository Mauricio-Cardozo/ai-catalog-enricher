import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const EXTRA = {
  xlsx: ["openpyxl==3.1.5"],
};

let ready;
const installed = new Set();

async function start() {
  const py = await loadPyodide();
  await py.loadPackage(["pandas", "micropip"]);
  for (const file of ["enrich.py", "bridge.py"]) {
    const response = await fetch(file, { cache: "no-cache" });
    if (!response.ok) throw new Error(`Could not load ${file}`);
    py.FS.writeFile(file, await response.text());
  }
  py.runPython("import sys; sys.path.insert(0, '.'); import bridge");
  return py;
}

self.onmessage = async ({ data: { id, extension, bytes } }) => {
  let py;
  try {
    py = await (ready ??= start());
  } catch (error) {
    ready = undefined;
    return self.postMessage({ id, unavailable: true, detail: String(error.message ?? error) });
  }
  try {
    if (EXTRA[extension] && !installed.has(extension)) {
      await py.pyimport("micropip").install(EXTRA[extension]);
      installed.add(extension);
    }
    self.postMessage({ id, step: "Cleaning your file." });
    const path = `/tmp/input.${extension}`;
    py.FS.writeFile(path, new Uint8Array(bytes));
    try {
      self.postMessage({ id, result: JSON.parse(py.globals.get("bridge").process_json(path)) });
    } finally {
      py.FS.unlink(path);
    }
  } catch (error) {
    const message = String(error.message ?? error);
    const readable = message.match(/ValueError: (.+)\s*$/);
    self.postMessage({ id, error: readable ? readable[1] : "", detail: message });
  }
};
