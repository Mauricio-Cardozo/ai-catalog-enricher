const MAX_MB = 10;
const TYPES = ["xlsx", "csv", "tsv"];
const $ = (id) => document.getElementById(id);

let worker;
let job = 0;
let csvUrl;
let current;

const UNAVAILABLE = "The tool didn’t load. Check your connection and choose the file again.";

const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const extensionOf = (name) => name.split(".").pop().toLowerCase();

function status(text, kind = "") {
  $("status").textContent = text;
  $("status").className = kind;
  $("sheets").setAttribute("aria-busy", String(kind === "busy"));
  $("download").hidden = kind !== "";
  if (kind) $("notes").replaceChildren();
  if (kind) $("status").scrollIntoView({ block: "nearest" });
}

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function table(target, columns, rows, numbers, decorate) {
  const head = el("tr");
  head.append(
    el("th", "#", "n"),
    ...columns.map((name) => el("th", name)),
  );
  head.childNodes.forEach((th) => (th.scope = "col"));
  const thead = el("thead");
  thead.append(head);
  const tbody = el("tbody");
  rows.forEach((row, i) => {
    const tr = el("tr");
    tr.append(el("td", numbers[i], "n"), ...row.map((value) => el("td", value)));
    decorate(tr, i);
    tbody.append(tr);
  });
  target.replaceChildren(thead, tbody);
}

function show(result, name) {
  current = { result, name };
  render();
}

function render() {
  const { result, name } = current;
  const { raw, total } = result;
  const lang = document.querySelector("[name=lang]:checked").value;
  const view = result.views[lang];
  const removed = Object.keys(view.removed).length;

  // Name and description go first on screen; the CSV keeps the order of the file
  const pick = ({ columns, rows }) => {
    const first = [view.name, view.description].filter((c) => columns.includes(c));
    const order = [...first, ...columns.filter((c) => !first.includes(c))].map((c) => columns.indexOf(c));
    return [order.map((k) => columns[k]), rows.map((row) => order.map((k) => row[k]))];
  };

  table($("raw"), ...pick(raw), raw.row_numbers, (tr, i) => {
    tr.children[1].classList.add("wide");
    const repeats = view.removed[raw.row_numbers[i]];
    if (!repeats) return;
    tr.className = "removed";
    tr.children[1].append(el("br"), el("span", `Repeats row ${repeats}`, "note"));
  });

  table($("clean"), ...pick(view), view.row_numbers, (tr, i) => {
    const row = view.row_numbers[i];
    tr.children[1].classList.add("wide");
    tr.children[2].classList.add("wider");
    if (view.renamed.includes(row)) tr.children[1].classList.add("written");
    if (view.written.includes(row)) tr.children[2].classList.add("written");
  });

  status(
    `${plural(view.renamed.length, "name")} fixed, ${plural(view.written.length, "description")} written, ` +
      `${plural(removed, "duplicate")} removed.`,
  );
  const notes = [...view.warnings];
  if (total > raw.rows.length) {
    notes.push(`This demo reads the first ${raw.rows.length} of ${total} rows; the full tool has no limit`);
  }
  $("notes").replaceChildren(...notes.map((text) => el("li", `${text}.`)));
  $("raw-name").textContent = name;

  URL.revokeObjectURL(csvUrl);
  csvUrl = URL.createObjectURL(new Blob([view.csv], { type: "text/csv" }));
  $("download").hidden = !view.rows.length;
  $("download").href = csvUrl;
  $("clean-name").textContent = $("download").download = `${name.replace(/\.[^.]+$/, "")}_enriched.csv`;
}

function run(name, bytes) {
  const id = ++job;
  worker ??= new Worker("worker.js", { type: "module" });
  worker.onmessage = ({ data }) => {
    if (data.id !== job) return;
    if (data.step) return status(data.step, "busy");
    if (data.result) {
      show(data.result, name);
      return reveal();
    }
    console.error(data.detail);
    if (data.unavailable) return status(UNAVAILABLE, "error");
    status(
      data.error
        ? `${data.error}.`
        : `Couldn’t read ${name}. Check that it opens and has the column names in the first row.`,
      "error",
    );
  };
  worker.onerror = () => {
    worker = undefined;
    status(UNAVAILABLE, "error");
  };
  status("Loading the tool. The first file takes a few seconds longer.", "busy");
  worker.postMessage({ id, extension: extensionOf(name), bytes }, [bytes]);
}

async function open(file) {
  if (!file) return;
  if (!TYPES.includes(extensionOf(file.name))) {
    return status("Choose an XLSX, CSV or TSV file.", "error");
  }
  if (file.size > MAX_MB * 1024 * 1024) {
    return status(`This demo accepts files up to ${MAX_MB} MB.`, "error");
  }
  run(file.name, await file.arrayBuffer());
}

async function showSample() {
  job++;
  const response = await fetch("samples/messy_catalog.json");
  show(await response.json(), "messy_catalog.csv");
}

const reveal = () => $("result").scrollIntoView({ block: "start" });

$("file").addEventListener("change", (event) => {
  open(event.target.files[0]);
  event.target.value = "";
});
$("sample").addEventListener("click", async () => {
  await showSample();
  reveal();
});
$("lang").addEventListener("change", () => {
  if (current && $("sheets").getAttribute("aria-busy") !== "true") render();
});

let depth = 0;
const dragging = (on) => document.body.classList.toggle("dragging", on);
addEventListener("dragenter", () => dragging(++depth > 0));
addEventListener("dragleave", () => dragging(--depth > 0));
addEventListener("dragover", (event) => event.preventDefault());
addEventListener("drop", (event) => {
  event.preventDefault();
  depth = 0;
  dragging(false);
  open(event.dataTransfer.files[0]);
});

showSample();
