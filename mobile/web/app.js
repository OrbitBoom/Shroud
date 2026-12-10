"use strict";
const canvas = document.getElementById("canvas");
const start = document.getElementById("start");
const play = document.getElementById("play");
const statusLine = document.getElementById("status");
const form = document.getElementById("profile");
const nameField = document.getElementById("name");
let python, client, db, generation = 0, savedChanges = -1;
const menu = document.getElementById("menu");
let lastMenu = "";
let saving = null, running = false, lastFrame = 0;
const touches = new Set();

function storage() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open("shroud-local-profiles", 1);
    request.onupgradeneeded = () => request.result.createObjectStore("saves");
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

async function restore() {
  const stored = await new Promise((resolve, reject) => {
    const read = db.transaction("saves").objectStore("saves").get("players");
    read.onsuccess = () => resolve(read.result);
    read.onerror = () => reject(read.error);
  });
  python.FS.mkdirTree("/save");
  if (stored) {
    generation = stored.generation;
    python.FS.writeFile("/save/players.sqlite3", stored.bytes);
    savedChanges = 0;
  }
}

function persist() {
  if (!client || !running || saving || savedChanges === client.changes()) return saving;
  const changes = client.changes();
  const bytes = python.FS.readFile("/save/players.sqlite3");
  saving = new Promise((resolve, reject) => {
    const tx = db.transaction("saves", "readwrite");
    const store = tx.objectStore("saves");
    const record = store.get("players");
    let conflict = false;
    record.onsuccess = () => {
      if ((record.result?.generation || 0) !== generation) {
        conflict = true;
        tx.abort();
      } else store.put({generation: generation + 1, bytes}, "players");
    };
    tx.oncomplete = () => {generation++; savedChanges = changes; resolve();};
    tx.onabort = () => reject(new Error(conflict ? "Another window saved this profile. Reopen the game." : "Could not save on this device. Check available storage."));
  }).catch(showError).finally(() => {saving = null; if (running) persist();});
  return saving;
}

function showError(error) {
  running = false;
  document.body.classList.remove("playing", "in-room");
  menu.hidden = form.hidden = true;
  start.hidden = false;
  console.error(error);
  statusLine.textContent = (error.message || String(error)).trim().split("\n").pop();
  play.textContent = "Reload";
  play.disabled = false;
  play.onclick = () => location.reload();
}

window.shroudExport = (filename, json) => {
  if (location.protocol === "shroud:" && window.webkit?.messageHandlers?.exportPlaytest) {
    window.webkit.messageHandlers.exportPlaytest.postMessage(json);
    return;
  }
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([json], {type:"application/json"}));
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
};

function suspend() {
  if (!running || !client) return;
  touches.clear();
  client.suspend();
  persist();
}
document.addEventListener("visibilitychange", () => {if (document.hidden) suspend();});
window.addEventListener("pagehide", suspend);
window.matchMedia("(orientation: portrait) and (pointer:coarse)").addEventListener("change", e => {if (e.matches) suspend();});
canvas.addEventListener("contextmenu", e => e.preventDefault());
for (const type of ["touchstart","touchend","touchmove","touchcancel"]) {
  window.addEventListener(type, e => {
    if (e.target === canvas) {e.preventDefault(); e.stopImmediatePropagation();}
  }, {capture:true, passive:false});
}
for (const [type, kind] of Object.entries({pointerdown:"down", pointermove:"move", pointerup:"up", pointercancel:"up"})) {
  canvas.addEventListener(type, event => {
    if (event.pointerType === "mouse" || !running) return;
    if (kind === "down") {touches.add(event.pointerId); canvas.setPointerCapture(event.pointerId);}
    if (!touches.has(event.pointerId)) return;
    event.preventDefault();
    const box = canvas.getBoundingClientRect();
    if (type === "pointercancel") {suspend(); return;}
    client.touch(kind, event.pointerId, (event.clientX-box.left)/box.width, (event.clientY-box.top)/box.height);
    if (kind === "up") touches.delete(event.pointerId);
  });
}
form.onsubmit = event => {event.preventDefault(); nameField.blur(); client.set_name(nameField.value, true);};
document.getElementById("cancel").onclick = () => {nameField.blur(); client.set_name("", false);};

function renderMenu() {
  const snapshot = client.menu_view();
  if (snapshot === lastMenu) return;
  lastMenu = snapshot;
  menu.hidden = !snapshot;
  if (!snapshot) return;
  const [page, heading, detail, actions, notice, trail] = JSON.parse(snapshot);
  document.getElementById("heading").textContent = heading;
  document.getElementById("detail").textContent = detail;
  document.getElementById("notice").textContent = notice;
  const lanterns = document.getElementById("lanterns");
  lanterns.hidden = !trail.length;
  lanterns.replaceChildren(...trail.map(([name,status,selected],index) => {
    const lantern = document.createElement("button");
    lantern.textContent = index + 1;
    lantern.dataset.medal = status;
    lantern.setAttribute("aria-label", `Chapter ${index + 1}, ${name}, ${status}`);
    lantern.setAttribute("aria-pressed", String(selected));
    lantern.onclick = () => {client.preview_chapter(index+1); renderMenu(); lanterns.children[index].focus();};
    return lantern;
  }));
  const nav = document.getElementById("actions");
  nav.replaceChildren(...actions.map(label => {
    const button = document.createElement("button");
    button.textContent = label;
    button.onclick = () => {client.choose(page, label); renderMenu(); persist();};
    return button;
  }));
}

function draw(now) {
  if (!running) return;
  if (!document.hidden && now-lastFrame >= 1000/(lastMenu ? 10 : 45)) {
    lastFrame = now;
    try {
      const page = client.frame();
      document.body.classList.toggle("in-room", page === "game");
      renderMenu();
      if (page === "name" && form.hidden) {nameField.value = ""; form.hidden = false;}
      if (page !== "name") form.hidden = true;
      persist();
      if (page === "closed") {Promise.resolve(saving).then(() => location.reload()); return;}
    } catch (error) {showError(error); return;}
  }
  requestAnimationFrame(draw);
}

play.onclick = async () => {
  play.disabled = true;
  try {
    statusLine.textContent = "Loading the game…";
    db = await storage();
    python = await loadPyodide({indexURL:new URL("runtime/", location.href).href});
    python._api._skip_unwind_fatal_error = true;
    python.canvas.setCanvas2D(canvas);
    await python.loadPackage(["pygame-ce", "sqlite3"]);
    const bundle = await fetch("game.zip");
    if (!bundle.ok) throw new Error("Game files could not be loaded.");
    python.unpackArchive(await bundle.arrayBuffer(), "zip", {extractDir:"/game"});
    await restore();
    python.runPython("import sys; sys.path.insert(0, '/game')");
    client = python.pyimport("client");
    client.start();
    running = true;
    start.hidden = true;
    document.body.classList.add("playing");
    canvas.focus();
    requestAnimationFrame(draw);
  } catch (error) {showError(error);}
};
if ("serviceWorker" in navigator && /^https?:$/.test(location.protocol)) {
  navigator.serviceWorker.register("./sw.js").catch(error => console.warn("Offline installation unavailable", error));
}
window.shroudSuspend = suspend;
