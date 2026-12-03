const by = id => document.getElementById(id);
const date = new Intl.DateTimeFormat(undefined, {dateStyle:"medium", timeStyle:"short"});

function element(tag, text, className) {
  const item = document.createElement(tag);
  if (text) item.textContent = text;
  if (className) item.className = className;
  return item;
}

function button(text, action, report) {
  const item = element("button", text, "quiet");
  item.type = "button";
  item.addEventListener("click", () => Promise.resolve().then(action).catch(report));
  return item;
}

function fileLink(text, href, filename) {
  const link = element("a", text, "button quiet");
  link.href = href;
  link.download = filename;
  return link;
}

function duration(seconds) {
  const rounded = Math.round(seconds);
  if (rounded < 60) return (Math.round(seconds * 10) / 10) + " s";
  return Math.floor(rounded / 60) + "m " + (rounded % 60) + "s";
}

export function renderTime(seconds) {
  const elapsed = Math.floor(seconds);
  const tail = String(elapsed % 60).padStart(2, "0");
  const minutes = Math.floor(elapsed / 60);
  if (minutes < 60) return minutes + ":" + tail;
  return Math.floor(minutes / 60) + ":" + String(minutes % 60).padStart(2, "0") + ":" + tail;
}

export function showOutputLocation(path) {
  by("output-path").value = path;
  by("output-status").textContent = "";
  by("output-location").showModal();
}

function withTitle(source, title) {
  const document = JSON.parse(source.replace(/^\uFEFF/, ""));
  document.title = title;
  return JSON.stringify(document, null, 2);
}

export function connectLibrary({data, openProject, openExample, saveExample, openSnapshot, onHistory, report}) {
  const defaults = {enabled:true, expanded:true, hidden:[]};
  let preferences = defaults;
  let examples = [];
  let shown = 6;
  let renders = [];
  let action;
  let refreshing = 0;
  let projectStamp;
  let historyStamp;
  let queuedPreferences;
  let preferenceWrites = Promise.resolve();
  const call = body => data("/api/library", body);
  const jobRoute = render => "/api/jobs/" + render.id;

  function savePreferences(changes) {
    const next = {...(queuedPreferences ?? preferences), ...changes};
    queuedPreferences = next;
    const write = preferenceWrites.catch(() => {}).then(() => call({action:"preferences", ...next}));
    preferenceWrites = write;
    return write.then(saved => {
      preferences = saved;
      if (write === preferenceWrites) {
        queuedPreferences = null;
        renderExamples();
      }
    }, error => {
      if (write === preferenceWrites) {
        queuedPreferences = null;
        renderExamples();
      }
      throw error;
    });
  }

  function image(src) {
    const img = element("img");
    img.src = src;
    img.alt = "";
    img.loading = "lazy";
    return img;
  }

  function eligibleExamples() {
    return preferences.enabled ? examples.filter(item => !preferences.hidden.includes(item.id)) : [];
  }

  function exampleCard(entry, editable) {
    const node = element("article", "", "card");
    const open = button("", () => openExample(entry.id), report);
    open.className = "example-open";
    open.setAttribute("aria-label", entry.title);
    const copy = element("div", "", "card-copy");
    copy.append(element("span", entry.engine + " / " + entry.category, "card-kind"),
      element("strong", entry.title), element("span", entry.summary, "summary"));
    open.append(image("/api/covers/" + entry.id), copy);
    node.append(open);
    if (editable) {
      const actions = element("div", "", "card-actions");
      actions.append(button("Duplicate", () => saveExample(entry), report),
        button("Hide", () => savePreferences({
          hidden:[...(queuedPreferences ?? preferences).hidden, entry.id]
        }), report));
      node.append(actions);
    }
    return node;
  }

  function drawExampleResults() {
    const eligible = eligibleExamples();
    const query = by("search").value.trim().toLocaleLowerCase();
    const visible = eligible.filter(({title, engine, category, summary}) =>
      [title, engine, category, summary].join(" ").toLocaleLowerCase().includes(query));
    by("no-results").hidden = !eligible.length || !!visible.length;
    by("no-examples").hidden = !!eligible.length;
    by("hide-all-examples").hidden = !eligible.length;
    by("search").disabled = !eligible.length;
    by("gallery").replaceChildren(...visible.map(entry => exampleCard(entry, true)));
  }

  function renderExamples() {
    const eligible = eligibleExamples();
    by("show-examples").checked = preferences.enabled;
    by("expand-home-examples").checked = preferences.expanded;
    by("expand-home-examples").disabled = !preferences.enabled;
    by("home-examples").hidden = !eligible.length;
    by("home-examples").open = preferences.expanded;
    by("featured").hidden = !eligible.some(entry => entry.id === "lantern-current");
    by("home-gallery").replaceChildren(...eligible.map(entry => exampleCard(entry, false)));
    drawExampleResults();
    const hidden = examples.filter(entry => preferences.hidden.includes(entry.id));
    by("hidden-examples").replaceChildren(...hidden.map(entry =>
      button("Restore " + entry.title, () => savePreferences({
        enabled:true, hidden:(queuedPreferences ?? preferences).hidden.filter(key => key !== entry.id)
      }), report)));
    by("restore-examples").disabled = preferences.enabled && !hidden.length;
  }

  function edit(entry, kind) {
    action = {entry, kind};
    const name = by("library-name");
    name.hidden = kind === "remove";
    name.required = kind !== "remove";
    by("library-name-label").hidden = name.hidden;
    name.value = kind === "duplicate" ? entry.title.slice(0, 135) + " copy" : entry.title;
    const labels = {rename:"Rename project", duplicate:"Duplicate project", remove:"Remove from Your Projects"};
    by("library-action-title").textContent = labels[kind];
    by("library-action-submit").textContent = labels[kind];
    by("library-action-description").textContent = kind === "remove" ?
      "Remove “" + entry.title + "” from the library. This only hides the library entry. Its saved versions, original JSON files, exports and render history remain on this device." : "";
    by("library-action").showModal();
    if (!name.hidden) name.select();
  }

  function projectCard(entry, render, compact = false) {
    const item = element("li", "", compact ? "card continue-card" : "card own-project");
    const open = button("", () => openProject(entry.id), report);
    open.className = "project-card-open";
    open.setAttribute("aria-label", "Open " + entry.title);
    const cover = entry.thumbnail ? "/api/library/thumbnails/" + entry.version :
      render?.poster ? jobRoute(render) + "/poster" : "";
    const art = element("div", "", "project-cover");
    art.append(cover ? image(cover) : element("span", "3D preview after first render"));
    const information = element("div", "", "project-card-info");
    information.append(element("strong", entry.title), element("span", duration(entry.duration) + " · " +
      (render ? "Rendered" : "Draft"), "project-card-meta"));
    if (!compact) {
      const time = element("time", "Edited " + date.format(new Date(entry.edited)), "project-card-meta");
      time.dateTime = entry.edited;
      information.append(time);
    }
    open.append(art, information);
    item.append(open);
    if (!compact) {
      const actions = element("div", "", "card-actions");
      for (const [kind,label] of [["rename","Rename"],["duplicate","Duplicate"],["remove","Remove"]]) {
        const control = button(label, () => edit(entry, kind), report);
        control.setAttribute("aria-label", label + " " + entry.title);
        actions.append(control);
      }
      item.append(actions);
    }
    return item;
  }

  function drawProjects(projects) {
    const completed = new Map();
    for (const render of renders) {
      if (render.library_version && (!completed.has(render.library_version) || render.poster)) {
        completed.set(render.library_version, render);
      }
    }
    by("empty-projects").textContent = "Create a project or import a JSON file to get started.";
    by("empty-projects").hidden = !!projects.length;
    by("user-projects").replaceChildren(...projects.map(entry => projectCard(entry, completed.get(entry.version))));
    by("continue-creating").hidden = !projects.length;
    by("continue-projects").replaceChildren(...projects.slice(0, 3).map(entry =>
      projectCard(entry, completed.get(entry.version), true)));
  }

  function drawRenders() {
    by("empty-history").hidden = !!renders.length;
    by("older-renders").hidden = renders.length <= shown;
    by("render-history").replaceChildren(...renders.slice(0, shown).map(render => {
      const row = element("li", "", "history-item");
      const copy = element("div", "", "history-copy");
      const info = [render.finished ? date.format(new Date(render.finished)) : "", render.profile,
        {horizontal:"Landscape", vertical:"Portrait"}[render.orientation] || render.orientation,
        Number.isFinite(render.elapsed_seconds) ? "Rendered in " + renderTime(render.elapsed_seconds) : "",
        render.available ? "" : "Video missing"].filter(Boolean);
      copy.append(element("strong", render.title), element("span", info.join(" · "), "project-card-meta"));
      const controls = element("div", "", "actions");
      if (render.available) {
        controls.append(button("Play", () => {
          by("history-player-title").textContent = render.title;
          by("history-media-error").hidden = true;
          by("history-video").src = jobRoute(render) + "/video";
          by("history-player").showModal();
          by("history-video").play().catch(() => {});
        }, report));
        const filename = render.title.replace(/[^a-z0-9]+/gi, "-").replace(/^-|-$/g, "") || "stickloom";
        controls.append(fileLink("Export MP4", jobRoute(render) + "/video", filename + "-" + render.id.slice(0, 8) + ".mp4"));
        if (render.captions) controls.append(fileLink("Captions", jobRoute(render) + "/captions",
          filename + "-" + render.id.slice(0, 8) + ".vtt"));
        controls.append(button("Output location", () => showOutputLocation(render.output), report));
      }
      controls.append(button("Open project", () => openSnapshot(render), report));
      row.append(copy, controls);
      return row;
    }));
  }

  async function refresh() {
    const generation = ++refreshing;
    const [home, history] = await Promise.all([data("/api/library"), data("/api/history")]);
    if (generation !== refreshing) return;
    const nextHistory = JSON.stringify(history.renders);
    const nextProjects = JSON.stringify(home.projects);
    if (historyStamp !== nextHistory) {
      renders = history.renders;
      drawRenders();
      onHistory();
    }
    if (projectStamp !== nextProjects || historyStamp !== nextHistory) drawProjects(home.projects);
    projectStamp = nextProjects;
    historyStamp = nextHistory;
    if (!queuedPreferences) {
      const next = {...defaults, ...home.preferences};
      if (JSON.stringify(preferences) !== JSON.stringify(next)) {
        preferences = next;
        renderExamples();
      }
    }
  }

  function on(id, event, action) {
    by(id).addEventListener(event, ev => Promise.resolve().then(() => action(ev)).catch(report));
  }
  on("search", "input", drawExampleResults);
  on("home-examples", "toggle", () => {
    const open = by("home-examples").open;
    if (open !== (queuedPreferences ?? preferences).expanded) return savePreferences({expanded:open});
  });
  on("expand-home-examples", "change", () =>
    savePreferences({expanded:by("expand-home-examples").checked}));
  on("show-examples", "change", () => savePreferences({enabled:by("show-examples").checked}));
  on("hide-all-examples", "click", () => savePreferences({enabled:false}));
  on("restore-examples", "click", () => savePreferences({enabled:true, expanded:true, hidden:[]}));
  on("older-renders", "click", () => {shown += 6; drawRenders();});
  on("library-action-cancel", "click", () => by("library-action").close());
  on("copy-output-path", "click", async () => {
    const input = by("output-path");
    try {
      await navigator.clipboard.writeText(input.value);
      by("output-status").textContent = "Path copied.";
    } catch {
      input.select();
      by("output-status").textContent = "The path is selected for you to copy.";
    }
  });
  on("history-video", "error", () => {
    if (by("history-player").open) by("history-media-error").hidden = false;
  });
  on("history-player", "close", () => {
    by("history-video").pause();
    by("history-video").removeAttribute("src");
    by("history-video").load();
  });
  by("library-action-form").addEventListener("submit", event => {
    event.preventDefault();
    const {entry, kind} = action;
    const name = by("library-name").value.trim();
    if (kind !== "remove" && !name) return;
    by("library-action").close();
    const apply = async () => {
      if (kind === "remove") await call({action:"remove", id:entry.id});
      else {
        const source = await call({action:"open", id:entry.id});
        await call({action:"save", document:withTitle(source.document, name),
          ...(kind === "rename" ? {id:source.entry.id, version:entry.version} : {})});
      }
      await refresh();
    };
    apply().catch(report);
  });

  return {
    refresh,
    findRender: matches => renders.find(matches),
    setExamples(value) {examples = value; renderExamples();},
  };
}
