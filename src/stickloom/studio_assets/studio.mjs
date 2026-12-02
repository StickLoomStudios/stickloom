const by = id => document.getElementById(id);
const state = {document:"", scene:0, project:null, job:null, timer:0, imageURL:"", awaiting:null,
  request:0, view:"scene", examples:[], narration:false};
const active = new Set(["queued", "rendering", "stopping"]);
const projectKey = "stickloom-studio-project";
const jobKey = "stickloom-studio-job";

function stored(key, value) {
  try {
    if (value === undefined) return localStorage.getItem(key);
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch { return null; }
}

function message(text = "") {
  by("error").textContent = text;
  by("error").hidden = !text;
}

async function request(endpoint, body, signal) {
  const options = {signal};
  if (body !== undefined) Object.assign(options, {method:"POST",
    headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)});
  const response = await fetch(endpoint, options);
  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    throw new Error(problem?.error || "Studio could not complete this request. Check the local Studio window.");
  }
  return response;
}
const data = async (...args) => (await request(...args)).json();

function payload() {
  return {document:state.document, orientation:by("orientation").value, resolution:by("resolution").value,
    narration:by("speak").checked, composition:by("composition").value, profile:by("profile").value};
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

function library() {
  const query = by("search").value.trim().toLocaleLowerCase();
  const visible = state.examples.filter(({title, engine, category, summary}) =>
    [title, engine, category, summary].join(" ").toLocaleLowerCase().includes(query));
  by("no-results").hidden = !query || visible.length > 0;
  by("gallery").replaceChildren(...visible.map(item => {
    const button = document.createElement("button");
    button.className = "card";
    button.setAttribute("aria-label", item.title);
    const image = document.createElement("img");
    image.src = "/api/covers/" + item.id;
    image.alt = "";
    image.width = 480;
    image.height = 270;
    image.loading = "lazy";
    const content = document.createElement("span");
    content.className = "card-copy";
    const category = document.createElement("span");
    category.className = "card-kind";
    category.textContent = item.engine + " / " + item.category;
    const title = document.createElement("strong");
    title.textContent = item.title;
    const summary = document.createElement("span");
    summary.className = "summary";
    summary.textContent = item.summary;
    content.append(category, title, summary);
    button.append(image, content);
    button.addEventListener("click", () => openExample(item.id).catch(e => message(e.message)));
    return button;
  }));
}

function home() {
  by("project").hidden = true;
  by("home").hidden = false;
  by("film").pause();
  by("recent").hidden = !state.project;
  if (state.project) by("continue").textContent = "Continue " + state.project.title;
  by("main").focus();
}

async function loadDocument(getText) {
  message();
  const generation = ++state.request;
  by("loading").hidden = false;
  try {
    const text = await getText();
    const project = await data("/api/inspect", {...payload(), document:text});
    if (generation !== state.request) return;
    const changed = text !== state.document;
    if (changed && state.job && !active.has(state.job.state)) {
      state.job = null;
      stored(jobKey, null);
      clearTimeout(state.timer);
    }
    state.document = text;
    state.project = project;
    state.scene = 0;
    by("position").value = 50;
    by("source").value = text;
    by("title").textContent = project.title;
    by("kind").textContent = project.engine === "2d" ? "2D / SVG project" : "3D / Blender project";
    by("svg-settings").hidden = project.engine !== "2d";
    by("blender-settings").hidden = project.engine !== "3d";
    choices("composition", project.compositions || []);
    choices("profile", project.profiles || []);
    by("download-project").disabled = false;
    by("check").disabled = false;
    by("home").hidden = true;
    by("project").hidden = false;
    by("title").focus();
    stored(projectKey, text);
    storyboard();
    updateJob();
    await setView("scene");
  } catch (error) {
    if (generation === state.request) throw error;
  } finally {
    if (generation === state.request) by("loading").hidden = true;
  }
}

const openExample = id => loadDocument(async () => (await request("/api/examples/" + id)).text());

function storyboard() {
  const {scenes} = state.project;
  by("scene-count").textContent = scenes.length + (scenes.length === 1 ? " scene" : " scenes");
  by("scenes").replaceChildren(...scenes.map((scene, index) => {
    const item = document.createElement("button");
    item.className = "scene";
    const number = document.createElement("span");
    number.className = "scene-number";
    number.textContent = "Scene " + (index + 1);
    const title = document.createElement("strong");
    title.textContent = scene.title;
    const summary = document.createElement("span");
    summary.className = "scene-detail";
    summary.textContent = scene.detail;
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
  if (focus) by("scenes").children[index].focus();
  await setView("scene");
}

async function setView(view) {
  state.view = view;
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
  by("render").disabled = !state.project || Boolean(job && active.has(job.state));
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

function showJob(job) {
  const isNewDelivery = job.state === "complete" && state.job?.state !== "complete";
  state.job = job;
  stored(jobKey, job.id);
  updateJob();
  if (isNewDelivery && state.project?.title === job.title && !by("project").hidden) {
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

click("browse", home);
click("featured", () => openExample("lantern-current"));
click("continue", () => {
  by("home").hidden = true;
  by("project").hidden = false;
  by("title").focus();
});
click("import", () => by("file").click());
click("new", () => loadDocument(async () => {
  const example = await data("/api/examples/native-reference");
  example.title = "Untitled project";
  return JSON.stringify(example, null, 2);
}));
click("use", () => loadDocument(() => by("source").value));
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
  by("render").disabled = true;
  try { showJob(await data("/api/render", payload())); }
  catch (error) { updateJob(); throw error; }
});
for (const action of ["cancel", "recover"]) click(action, async () => {
  showJob(await data("/api/jobs/" + state.job.id + "/" + action, {}));
});
click("download-project", () => {
  const anchor = document.createElement("a");
  const url = URL.createObjectURL(new Blob([state.document], {type:"application/json"}));
  anchor.href = url;
  anchor.download = titleFile(state.project.title) + ".json";
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
by("file").addEventListener("change", async event => {
  try {
    const file = event.target.files[0];
    if (file?.size > 2_000_000) throw new Error("Choose a JSON file under 2 MB.");
    if (file) await loadDocument(() => file.text());
  } catch (error) { message(error.message); }
  event.target.value = "";
});
by("search").addEventListener("input", library);
by("position").addEventListener("input", selectScene);
for (const id of ["position", "orientation"]) {
  by(id).addEventListener("change", () => setView("scene").catch(error => message(error.message)));
}
(async () => {
  const [gallery, capabilities] = await Promise.all([data("/api/examples"), data("/api/capabilities")]);
  state.examples = gallery.examples;
  state.narration = capabilities.narration;
  narrationControl();
  library();
  const saved = stored(projectKey);
  if (saved) await loadDocument(() => saved);
  const job = stored(jobKey);
  if (job) await poll(job);
})().catch(error => message(error.message));
