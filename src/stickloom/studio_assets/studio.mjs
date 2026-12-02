import {authoringKit, creationPrompt, editPrompt} from "/authoring.mjs";
import {connectLibrary} from "/library.mjs";

const by = id => document.getElementById(id);
const state = {document:"", scene:0, project:null, job:null, timer:0, imageURL:"", awaiting:null,
  request:0, view:"scene", narration:false, rejected:null, entry:null, thumbnailURLs:[], opening:false, submitting:false};
const active = new Set(["queued", "rendering", "stopping"]);
const jobKey = "stickloom-studio-job";
const maximumImportBytes = 2_000_000;

function stored(key, value) {
  try {
    if (value === undefined) return localStorage.getItem(key);
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
    return true;
  } catch { return null; }
}

function showImporter(slot) {
  const target = by(slot);
  if (by("project-importer").parentElement !== target) target.prepend(by("project-importer"));
  by("new-import-option").hidden = slot !== "workspace-import" || !state.entry;
  by("import-as-new").checked = false;
  by("import-note").textContent = slot === "workspace-import" && state.entry ?
    "Open an updated JSON to save a new version of this project." : "JSON files stay on this device.";
}

function focusImporter() {
  by("project-importer").parentElement.hidden = false;
  by("browse-files").focus();
  by("project-importer").scrollIntoView({block:"nearest"});
}

function showImportError(error) {
  message(error.message);
  by("error-panel").scrollIntoView({block:"nearest"});
}

function extractPastedJSON(value) {
  const text = value.trim();
  if (!text) throw new Error("Paste the project JSON first.");
  const fences = Array.from(text.matchAll(/^[ \t]*(\x60{3,}|~{3,})[ \t]*([^\r\n]*)\r?\n([\s\S]*?)^[ \t]*\1[ \t]*\r?$/gm));
  const json = fences.filter(match => /^(json)?$/i.test(match[2].trim()));
  if (fences.length && json.length !== 1) throw new Error("Paste one JSON code block or the raw project JSON.");
  return json.length ? json[0][3].trim() : text;
}

async function importFiles(files) {
  try {
    if (files.length !== 1) throw new Error("Choose one project JSON file.");
    const [file] = files;
    if (!/\.json$/i.test(file.name)) throw new Error("Choose a project file ending in .json, or use Paste JSON.");
    if (file.size > maximumImportBytes) throw new Error("Choose a JSON file under 2 MB.");
    by("ai-edit").close();
    await loadDocument(() => file.text(), importTarget());
  } catch (error) { showImportError(error); }
}

function message(text = "") {
  if (!text) state.rejected = null;
  const issues = state.rejected?.issues;
  by("error").textContent = issues?.length
    ? "This project needs " + issues.length + " corrections. Open the repair prompt to see where to make each change."
    : text;
  by("error-panel").hidden = !text;
  by("repair").hidden = !state.rejected;
}

async function request(endpoint, body, signal) {
  const options = {signal};
  if (body !== undefined) Object.assign(options, {method:"POST",
    headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)});
  const response = await fetch(endpoint, options);
  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    const error = new Error(problem?.error || "Studio could not complete this request. Check the local Studio window.");
    error.issues = problem?.issues ?? [];
    error.status = response.status;
    throw error;
  }
  return response;
}
const data = async (...args) => (await request(...args)).json();

function payload() {
  return {document:state.document, orientation:by("orientation").value, resolution:by("resolution").value,
    narration:by("speak").checked, composition:by("composition").value, profile:by("profile").value,
    library_version:state.entry?.version};
}
const titleFile = title => title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "stickloom";
function choices(id, values) {
  by(id).replaceChildren(...values.map(value => new Option(value, value)));
}
function previewMessage(text) {
  by("empty").textContent = text;
  by("empty").hidden = !text;
}

function narrationControl() {
  by("speak").disabled = !state.narration;
  by("voice-note").textContent = state.narration ? "Generate speech locally from the scene transcript." :
    "Kokoro setup is optional. Run the Windows launcher with -Action Setup -WithKokoro, or start Studio with --models.";
}

const pages = {
  home: {title:"home-title", importer:"home-import"},
  "my-projects": {title:"library-title", importer:"library-import"},
  examples: {title:"examples-title", importer:"examples-import"},
  settings: {title:"settings-title", importer:"settings-import"},
};

function revealView(view, selectedPage = view) {
  for (const name of [...Object.keys(pages), "creation", "project"]) by(name).hidden = view !== name;
  for (const link of by("studio-nav").querySelectorAll("[data-page]")) {
    if (link.dataset.page === selectedPage) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  updateRenderReturn();
}

function updateRenderReturn() {
  by("return-to-render").hidden = !by("project").hidden || !state.project ||
    !state.job || !active.has(state.job.state);
}

function showPage(page, {updateAddress = true, focus = true} = {}) {
  ++state.request;
  message();
  by("loading").hidden = true;
  by("film").pause();
  state.opening = false;
  if (updateAddress && location.hash !== "#" + page) history.pushState(null, "", "#" + page);
  revealView(page);
  showImporter(pages[page].importer);
  updateJob();
  if (focus) {
    window.scrollTo(0, 0);
    by(pages[page].title).focus({preventScroll:true});
  }
  return workspace.refresh();
}

function showEditor() {
  revealView("project", state.entry ? "my-projects" : "");
  showImporter("workspace-import");
  by("title").focus();
}

function importTarget() {
  return {save:true, entry:by("project").hidden || by("import-as-new").checked ? null : state.entry};
}

async function loadDocument(getText, {save = false, entry = null, render = null} = {}) {
  message();
  if (state.submitting || state.job && active.has(state.job.state)) {
    throw new Error("Wait for the current render to finish or cancel it before opening another project.");
  }
  let text = "";
  const generation = ++state.request;
  by("loading").hidden = false;
  state.opening = true;
  updateJob();
  try {
    text = await getText();
    const project = await data("/api/inspect", {...payload(), document:text});
    if (generation !== state.request) return;
    if (save) {
      const result = await data("/api/library", {action:"save", document:text, id:entry?.id, version:entry?.version});
      if (generation !== state.request) return;
      entry = result.entry;
    }
    const changed = text !== state.document || entry?.id !== state.entry?.id;
    if (changed && state.job && !active.has(state.job.state)) {
      state.job = null;
      stored(jobKey, null);
      clearTimeout(state.timer);
    }
    state.entry = entry;
    by("restore-previous").hidden = !entry?.previous;
    by("add-project-copy").hidden = !!entry;
    state.document = text;
    state.project = project;
    state.scene = 0;
    by("position").value = 50;
    by("source").value = text;
    by("title").textContent = project.title;
    by("kind").textContent = project.engine === "2d" ? "2D / SVG project" : "3D / Blender project";
    by("svg-settings").hidden = project.engine !== "2d";
    by("blender-settings").hidden = project.engine !== "3d";
    const orientation = by("orientation");
    for (const option of orientation.options) option.disabled = !!project.orientations && !project.orientations.includes(option.value);
    if (project.orientations && !project.orientations.includes(orientation.value)) orientation.value = project.orientations[0];
    updatePreviewAspect();
    choices("composition", project.compositions || []);
    choices("profile", project.profiles || []);
    by("download-project").disabled = false;
    by("check").disabled = false;
    showEditor();
    storyboard();
    if (render?.available) showJob({id:render.id, title:render.title, state:"complete",
      detail:"Previously rendered.", captions:render.captions}, false);
    updateJob();
    await setView("scene").catch(error => {
      if (generation === state.request) message("Project opened. " + error.message);
    });
    return generation === state.request;
  } catch (error) {
    if (generation === state.request) {
      if (text && error.status === 422) state.rejected = {text, error:error.message, issues:error.issues};
      throw error;
    }
  } finally {
    if (generation === state.request) {
      by("loading").hidden = true;
      state.opening = false;
      updateJob();
    }
  }
}

const exampleSource = async id => (await request("/api/examples/" + id)).text();
const openExample = id => loadDocument(() => exampleSource(id));

function projectWithTitle(source, title) {
  const project = JSON.parse(source.replace(/^\uFEFF/, ""));
  project.title = title;
  return JSON.stringify(project, null, 2);
}

async function openLibraryProject(id, findRender) {
  const {entry, document} = await data("/api/library", {action:"open", id});
  return loadDocument(() => document, {entry, render:findRender(entry.version)});
}

async function restorePrevious() {
  const entry = state.entry;
  if (entry?.previous) {
    if (state.submitting || state.job && active.has(state.job.state)) {
      throw new Error("Wait for the current render to finish or cancel it before restoring a version.");
    }
    const result = await data("/api/library", {action:"restore", id:entry.id, version:entry.version});
    return loadDocument(() => result.document, {entry:result.entry});
  }
}

const workspace = connectLibrary({
  data,
  openProject:openLibraryProject,
  openExample,
  saveExample: example => loadDocument(async () =>
    projectWithTitle(await exampleSource(example.id), example.title.slice(0, 135) + " copy"), {save:true}),
  openSnapshot: render => loadDocument(async () =>
    (await request("/api/jobs/" + render.id + "/project")).text(), {render}),
  report:showImportError,
});

function updatePreviewAspect() {
  const film = by("film");
  const playbackRatio = state.view === "film" && film.videoWidth ? film.videoWidth / film.videoHeight : null;
  const portrait = playbackRatio === null ? state.project?.engine === "2d" && by("orientation").value === "vertical" :
    playbackRatio < 1;
  const ratio = playbackRatio ?? (portrait ? 9 / 16 : 16 / 9);
  const screen = by("screen");
  screen.classList.toggle("portrait", portrait);
  screen.style.setProperty("--media-ratio", ratio);
}

function showCreation() {
  ++state.request;
  message();
  by("loading").hidden = true;
  revealView("creation");
  by("film").pause();
  state.opening = false;
  updateJob();
  showImporter("creation-import");
  by("creation-title").focus();
}

let authoringContract;
function contract() {
  if (!authoringContract) {
    authoringContract = data("/api/authoring-contract").catch(error => {
      authoringContract = null;
      throw error;
    });
  }
  return authoringContract;
}

function settings(mode) {
  const read = id => by(id).value.trim();
  return {
    mode,
    engine: read("authoring-engine"), idea: read("idea"), genre: read("genre"),
    style: read("style"), audience: read("audience"), duration: read("duration"),
    orientation: read("brief-orientation"), narration: read("brief-narration"),
    language: read("language"), detail: read("detail")
  };
}

function updateFormatNote() {
  const notes = {
    "2d": "Preview illustrated scenes in Studio. Enable local narration when its assets are installed.",
    "3d": "Studio opens supported 3D projects. Visual preview and final rendering need Blender.",
    "montage": "An ordered montage uses separate JSON files and renders through the local command line."
  };
  by("format-note").textContent = notes[by("authoring-engine").value];
}

function download(text, filename, type) {
  const anchor = document.createElement("a");
  const url = URL.createObjectURL(new Blob([text], {type}));
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function copyPrompt(prompt, status, container) {
  status.textContent = "";
  container.querySelector(".copy-fallback")?.remove();
  try {
    if (!navigator.clipboard) throw new Error("Clipboard is unavailable.");
    await navigator.clipboard.writeText(prompt);
    status.textContent = "Prompt copied.";
  } catch {
    const textarea = document.createElement("textarea");
    textarea.className = "copy-fallback";
    textarea.setAttribute("aria-label", "AI prompt to copy");
    textarea.rows = 7;
    textarea.readOnly = true;
    textarea.value = prompt;
    container.append(textarea);
    textarea.focus();
    textarea.select();
    status.textContent = "Copy the selected prompt to your clipboard.";
  }
}

function sourceEngine(source) {
  try {
    const json = JSON.parse(source.replace(/^\uFEFF/, ""));
    if (json?.format === "stickloom_3d_v1") return "3d";
    if (json?.format === "stickloom_montage_v1") return "montage";
  } catch { /* Repair can also start from invalid JSON. */ }
  return "2d";
}

function showEdit(kind) {
  const dialog = by("ai-edit");
  dialog.dataset.kind = kind;
  const repair = kind === "repair";
  by("ai-edit-title").textContent = repair ? "Repair with AI" : "Revise with AI";
  by("ai-edit-summary").textContent = repair
    ? "Copy the reported errors into a repair prompt. Import the corrected project when it is ready."
    : "Describe a change, copy instructions for your AI, then import the updated JSON.";
  by("revision").hidden = repair;
  by("revision-field").hidden = repair;
  by("revision").value = "";
  by("copy-edit").textContent = repair ? "Copy AI repair prompt" : "Copy AI revision prompt";
  by("include-source").checked = false;
  by("edit-mode").value = settings().mode;
  by("edit-status").textContent = "";
  dialog.querySelector(".copy-fallback")?.remove();
  const diagnostics = by("ai-diagnostics");
  diagnostics.replaceChildren();
  diagnostics.hidden = !repair;
  if (repair) {
    const problems = state.rejected.issues.length ? state.rejected.issues : [{message:state.rejected.error}];
    for (const issue of problems) {
      const item = document.createElement("li");
      item.textContent = [friendlyPath(issue.path), issue.message, issue.help].filter(Boolean).join(" — ");
      diagnostics.append(item);
    }
  }
  dialog.showModal();
}

function friendlyPath(path) {
  if (path?.[0] === "scenes" && Number.isInteger(path[1])) {
    return "Scene " + (path[1] + 1) + (path.length > 2 ? " / " + path.slice(2).join(".") : "");
  }
  return path?.join(".");
}

function sceneThumbnail(source) {
  if (typeof source !== "string") return null;
  const root = new DOMParser().parseFromString(source, "image/svg+xml").documentElement;
  if (root.localName !== "svg") return null;
  if (!root.hasAttribute("xmlns")) root.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  const xml = new XMLSerializer().serializeToString(root);
  const url = URL.createObjectURL(new Blob([xml], {type:"image/svg+xml"}));
  state.thumbnailURLs.push(url);
  const image = document.createElement("img");
  image.className = "scene-thumbnail";
  image.src = url;
  image.alt = "";
  image.loading = "lazy";
  return image;
}

function storyboard() {
  const {scenes, engine} = state.project;
  state.thumbnailURLs.forEach(url => URL.revokeObjectURL(url));
  state.thumbnailURLs = [];
  const sources = engine === "2d" ? JSON.parse(state.document.replace(/^\uFEFF/, "")).scenes : [];
  const orientation = by("orientation").value;
  by("scenes").classList.toggle("portrait-thumbnails", engine === "2d" && orientation === "vertical");
  by("scene-count").textContent = scenes.length + (scenes.length === 1 ? " scene" : " scenes");
  by("scenes").replaceChildren(...scenes.map((scene, index) => {
    const item = document.createElement("button");
    item.className = "scene";
    const number = document.createElement("span");
    number.className = "scene-number";
    number.textContent = "Scene " + (index + 1);
    const current = document.createElement("span");
    current.className = "current-scene";
    current.setAttribute("aria-hidden", "true");
    current.textContent = "Active";
    number.append(current);
    const title = document.createElement("strong");
    title.textContent = scene.title;
    const summary = document.createElement("span");
    summary.className = "scene-detail";
    summary.textContent = scene.detail;
    const artwork = sources[index]?.artwork?.[orientation]?.svg ?? sources[index]?.svg;
    const thumbnail = sceneThumbnail(artwork);
    if (thumbnail) item.append(thumbnail);
    item.append(number, title, summary);
    item.addEventListener("click", () => goScene(index).catch(e => message(e.message)));
    item.addEventListener("keydown", event => {
      const amount = {ArrowRight:1, ArrowLeft:-1}[event.key];
      if (amount === undefined && event.key !== "Home" && event.key !== "End") return;
      event.preventDefault();
      const destination = event.key === "Home" ? 0 : event.key === "End" ? scenes.length - 1 : index + amount;
      goScene(destination, true).catch(e => message(e.message));
    });
    return item;
  }));
  selectScene();
}

function selectScene() {
  [...by("scenes").children].forEach((item, index) => item.setAttribute("aria-pressed", index === state.scene));
  by("previous-scene").disabled = state.scene === 0;
  by("next-scene").disabled = state.scene === state.project.scenes.length - 1;
  by("selected-scene").textContent = state.project.scenes[state.scene].title;
  by("position-value").textContent = by("position").value + "%";
}

async function goScene(index, focus = false) {
  if (index < 0 || index >= state.project.scenes.length) return;
  state.scene = index;
  by("position").value = 50;
  selectScene();
  const row = by("scenes");
  const card = row.children[index];
  if (focus) card.focus({preventScroll:true});
  const item = card.getBoundingClientRect();
  const strip = row.getBoundingClientRect();
  if (item.left < strip.left) row.scrollBy({left:item.left - strip.left - 4});
  if (item.right > strip.right) row.scrollBy({left:item.right - strip.right + 4});
  await setView("scene");
}

async function setView(view) {
  state.view = view;
  updatePreviewAspect();
  by("scene-view").setAttribute("aria-pressed", view === "scene");
  by("film-view").setAttribute("aria-pressed", view === "film");
  if (view === "film") {
    state.awaiting?.abort();
    by("screen").setAttribute("aria-busy", "false");
    by("art").hidden = true;
    by("scrub").hidden = true;
    previewMessage("");
    by("film").hidden = false;
    return;
  }
  by("film").pause();
  by("film").hidden = true;
  await preview();
}

async function preview() {
  state.awaiting?.abort();
  const controller = new AbortController();
  state.awaiting = controller;
  if (state.project.engine !== "2d") {
    by("art").hidden = true;
    by("scrub").hidden = true;
    by("screen").setAttribute("aria-busy", "false");
    previewMessage("Choose a composition and render a Blender preview to see this film.");
    return;
  }
  by("screen").setAttribute("aria-busy", "true");
  by("scrub").hidden = false;
  if (by("art").hidden) previewMessage("Drawing scene…");
  try {
    const response = await request("/api/preview", {...payload(), scene:state.scene,
      at:Number(by("position").value) / 100}, controller.signal);
    const image = await response.blob();
    if (controller.signal.aborted) return;
    if (state.imageURL) URL.revokeObjectURL(state.imageURL);
    state.imageURL = URL.createObjectURL(image);
    by("art").src = state.imageURL;
    by("art").alt = state.project.scenes[state.scene].title;
    by("art").hidden = false;
    previewMessage("");
  } catch (error) {
    if (!controller.signal.aborted) {
      by("art").hidden = true;
      previewMessage("Scene preview unavailable.");
      throw error;
    }
  } finally {
    if (state.awaiting === controller) by("screen").setAttribute("aria-busy", "false");
  }
}

function updateJob() {
  const job = state.job;
  by("job-panel").hidden = !job;
  updateRenderReturn();
  by("render").disabled = !state.project || state.opening || state.submitting || Boolean(job && active.has(job.state));
  const complete = job?.state === "complete";
  by("film-view").disabled = !complete;
  by("download-video").hidden = !complete;
  by("download-captions").hidden = !complete || !job.captions;
  if (!job) return;
  by("job-title").textContent = job.title;
  if (by("status").textContent !== job.detail) by("status").textContent = job.detail;
  by("progress").hidden = !active.has(job.state);
  by("cancel").hidden = !["queued", "rendering"].includes(job.state);
  by("recover").hidden = !["failed", "cancelled", "interrupted"].includes(job.state);
  if (complete) {
    const url = "/api/jobs/" + job.id + "/video";
    if (by("film").getAttribute("src") !== url) by("film").src = url;
    by("download-video").href = url;
    by("download-video").download = titleFile(job.title) + ".mp4";
    by("download-captions").href = "/api/jobs/" + job.id + "/captions";
    by("download-captions").download = titleFile(job.title) + ".vtt";
  }
}

function showJob(job, showFilm = true) {
  const isNewDelivery = job.state === "complete" && state.job?.state !== "complete";
  state.job = job;
  stored(jobKey, job.id);
  updateJob();
  if (showFilm && isNewDelivery && state.project?.title === job.title && !by("project").hidden) {
    setView("film").catch(e => message(e.message));
  }
  clearTimeout(state.timer);
  if (active.has(job.state)) state.timer = setTimeout(() => poll(job.id), 650);
}

async function poll(id) {
  try {
    const job = await data("/api/jobs/" + id);
    if (!state.job || state.job.id === id) showJob(job);
  } catch (error) {
    message(error.message);
  }
}
const click = (id, handler) => by(id).addEventListener("click", event => {
  Promise.resolve().then(() => handler(event)).catch(e => message(e.message));
});

const pageFromAddress = () => {
  const page = location.hash.slice(1);
  return Object.hasOwn(pages, page) ? page : "home";
};
by("studio-nav").addEventListener("click", event => {
  const link = event.target.closest("[data-page]");
  if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  showPage(link.dataset.page).catch(showImportError);
});
window.addEventListener("hashchange", () => {
  if (!location.hash || Object.hasOwn(pages, location.hash.slice(1))) {
    showPage(pageFromAddress(), {updateAddress:false}).catch(showImportError);
  }
});
click("browse", () => showPage("home"));
click("view-my-projects", () => showPage("my-projects"));
click("view-examples", () => showPage("examples"));
click("example-settings", () => showPage("settings"));
click("return-to-render", showEditor);
click("featured", () => openExample("lantern-current"));
click("import", focusImporter);
click("browse-files", () => by("file").click());
click("paste-project", () => by("paste-dialog").showModal());
click("paste-cancel", () => by("paste-dialog").close());
by("paste-form").addEventListener("submit", async event => {
  event.preventDefault();
  const source = by("pasted-json");
  by("paste-dialog").close();
  try {
    const text = extractPastedJSON(source.value);
    if (new Blob([text]).size > maximumImportBytes) throw new Error("Paste a JSON project under 2 MB.");
    if (await loadDocument(() => text, importTarget())) source.value = "";
  } catch (error) { showImportError(error); }
});
click("start-ai", showCreation);
click("new", showCreation);
click("creation-gallery", () => showPage("examples"));
const blank = () => loadDocument(async () => (await request("/api/new-project")).text(), {save:true});
click("creation-blank", blank);
click("quick-blank", blank);
click("creation-example", () => openExample(
  by("authoring-engine").value === "3d" ? "cam-and-follower" : "lantern-current"
));
const copyCreation = mode => async () => {
  await copyPrompt(creationPrompt(await contract(), settings(mode)), by("creation-status"), by("creation-prompt"));
  by("creation-return").classList.add("return-ready");
};
click("copy-creation", copyCreation("chat"));
click("copy-deepseek", copyCreation("deepseek"));
click("copy-coding-agent", copyCreation("agent"));
click("download-kit", async () => {
  const record = await contract();
  download(authoringKit(record), "stickloom-" + record.release + "-authoring-kit.md", "text/markdown");
  by("creation-status").textContent = "Authoring kit downloaded.";
});
click("repair", () => showEdit("repair"));
click("revise", () => showEdit("revision"));
click("reimport", () => {
  by("ai-edit").close();
  focusImporter();
});
click("copy-edit", async () => {
  const kind = by("ai-edit").dataset.kind;
  const revision = by("revision").value.trim();
  if (kind === "revision" && !revision) {
    by("edit-status").textContent = "Describe the change you want.";
    by("revision").focus();
    return;
  }
  const rejected = kind === "repair" ? state.rejected : null;
  const original = rejected?.text ?? state.document;
  const text = editPrompt(await contract(), {
    kind, revision, engine:sourceEngine(original), mode:by("edit-mode").value,
    issues:rejected?.issues, error:rejected?.error, source:by("include-source").checked ? original : ""
  });
  await copyPrompt(text, by("edit-status"), by("ai-edit"));
});
click("restore-previous", restorePrevious);
click("add-project-copy", () => loadDocument(() => state.document, {save:true}));
click("rename", () => {
  by("project-name").value = state.project.title;
  by("rename-form").hidden = false;
  by("project-name").focus();
});
click("cancel-rename", () => {
  by("rename-form").hidden = true;
  by("rename").focus();
});
by("rename-form").addEventListener("submit", async event => {
  event.preventDefault();
  try {
    const title = by("project-name").value.trim();
    await loadDocument(() => projectWithTitle(state.document, title), {save:true, entry:state.entry});
    by("rename-form").hidden = true;
  } catch (error) { message(error.message); }
});
by("authoring-engine").addEventListener("change", updateFormatNote);
updateFormatNote();
click("use", () => loadDocument(() => by("source").value, {save:true, entry:state.entry}));
click("scene-view", () => setView("scene"));
click("film-view", () => setView("film"));
click("previous-scene", () => goScene(state.scene - 1));
click("next-scene", () => goScene(state.scene + 1));
click("check", async () => {
  const result = await data("/api/inspect", payload());
  if (!state.job) {
    by("job-panel").hidden = false;
    by("job-title").textContent = "";
    by("status").textContent = result.title + " passed validation.";
  }
  message();
});
click("render", async () => {
  message();
  state.submitting = true;
  updateJob();
  try { showJob(await data("/api/render", payload())); }
  finally {
    state.submitting = false;
    updateJob();
  }
});
for (const action of ["cancel", "recover"]) click(action, async () => {
  showJob(await data("/api/jobs/" + state.job.id + "/" + action, {}));
});
click("download-project", () => download(state.document, titleFile(state.project.title) + ".json", "application/json"));
by("file").addEventListener("change", event => {
  const files = [...event.target.files];
  event.target.value = "";
  if (files.length) void importFiles(files);
});

const fileDrag = event => Array.from(event.dataTransfer?.types || []).includes("Files");
window.addEventListener("dragover", event => {
  if (fileDrag(event)) {
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
    const importer = by("project-importer");
    importer.parentElement.hidden = false;
    importer.classList.add("drag-ready");
  } else if (!event.target.closest?.("textarea, input, [contenteditable=true]")) event.preventDefault();
});
window.addEventListener("dragleave", event => {
  if (!event.relatedTarget) by("project-importer").classList.remove("drag-ready");
});
window.addEventListener("drop", event => {
  by("project-importer").classList.remove("drag-ready");
  const files = Array.from(event.dataTransfer?.files || []);
  if (files.length || !event.target.closest?.("textarea, input, [contenteditable=true]")) event.preventDefault();
  if (files.length) {
    by("paste-dialog").close();
    void importFiles(files);
  }
});
by("film").addEventListener("loadedmetadata", updatePreviewAspect);
by("position").addEventListener("input", selectScene);
for (const id of ["position", "orientation"]) {
  by(id).addEventListener("change", () => {
    updatePreviewAspect();
    if (id === "orientation") storyboard();
    setView("scene").catch(error => message(error.message));
  });
}
(async () => {
  const [gallery, capabilities] = await Promise.all([data("/api/examples"), data("/api/capabilities")]);
  state.narration = capabilities.narration;
  narrationControl();
  await showPage(pageFromAddress(), {updateAddress:false, focus:false});
  workspace.setExamples(gallery.examples);
  contract().catch(() => {});
  const job = stored(jobKey);
  if (job) await poll(job);
})().catch(error => message(error.message));
