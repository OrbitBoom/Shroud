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
let offlineReady = location.protocol === "shroud:";
let saving = null, running = false, lastFrame = 0, drawRequest = 0;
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
    if (!Number.isSafeInteger(stored.generation) || stored.generation < 0 ||
        !(stored.bytes instanceof Uint8Array) || stored.bytes.length < 100 ||
        new TextDecoder().decode(stored.bytes.subarray(0,15)) !== "SQLite format 3") {
      throw new Error("This save appears damaged. Leave site data intact and contact the tester coordinator.");
    }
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
  }).catch(error => {
    if (error.message.startsWith("Another window")) showError(error);
    else showSaveRetry(error);
  }).finally(() => {saving = null; if (running) persist();});
  return saving;
}

function showSaveRetry(error) {
  showError(error);
  touches.clear();
  client.suspend();
  statusLine.textContent = "This device could not save. Free some storage, then retry without closing Shroud.";
  play.textContent = "Retry save";
  play.onclick = async () => {
    play.disabled = true;
    running = true;
    await persist();
    if (!running) return;
    client.wake();
    start.hidden = true;
    document.body.classList.add("playing");
    lastMenu = "";
    renderMenu();
    drawRequest = requestAnimationFrame(draw);
  };
}

function showError(error) {
  cancelAnimationFrame(drawRequest);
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

window.shroudHaptic = cue => {
  if (location.protocol==="shroud:" && window.webkit?.messageHandlers?.haptic) {
    try {window.webkit.messageHandlers.haptic.postMessage(cue);} catch {}
  } else if (navigator.vibrate) {try {navigator.vibrate(cue==="parry" ? 18 : 12);} catch {}}
};
function suspend() {
  if (!running || !client) return;
  touches.clear();
  client.suspend();
  persist();
}
document.addEventListener("visibilitychange", () => {if (document.hidden) suspend(); else if (running) client.wake();});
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

const atlasView = document.getElementById("atlas");
let grab = null, dragged = false, glideFrame = 0;
function stopGlide() {cancelAnimationFrame(glideFrame);glideFrame=0;}
atlasView.addEventListener("pointerdown", e => {
  if (!e.isPrimary || (e.pointerType==="mouse" && e.button!==0)) return;
  stopGlide();
  dragged = false;
  grab = {id:e.pointerId, x:e.clientX, offset:atlasView.scrollLeft, previous:e.clientX, at:performance.now(), speed:0};
});
atlasView.addEventListener("pointermove", e => {
  if (!grab || grab.id!==e.pointerId) return;
  const distance=e.clientX-grab.x, now=performance.now();
  if (!dragged && Math.abs(distance)<=5) return;
  if (!dragged) atlasView.setPointerCapture(e.pointerId);
  dragged=true;
  grab.speed=Math.min(1.8,Math.max(-1.8,(grab.previous-e.clientX)/Math.max(8,now-grab.at)));
  grab.previous=e.clientX;grab.at=now;
  atlasView.scrollLeft=grab.offset-distance;
  e.preventDefault();
});
window.addEventListener("pointerup", e => {
  if (!grab || grab.id!==e.pointerId) return;
  let speed=performance.now()-grab.at<90 ? grab.speed : 0, at=performance.now(), position=atlasView.scrollLeft;
  grab=null;
  if (!dragged || menu.dataset.motion==="reduce") return;
  function glide(now) {
    const dt=Math.min(40,now-at);at=now;
    speed*=Math.exp(-dt/120);position+=speed*dt;
    atlasView.scrollLeft=position;
    if (Math.abs(speed)>.04 && position>0 && position<atlasView.scrollWidth-atlasView.clientWidth)
      glideFrame=requestAnimationFrame(glide);
  }
  glideFrame=requestAnimationFrame(glide);
});
atlasView.addEventListener("pointercancel",()=>{grab=null;stopGlide();});
function renderMenu() {
  const snapshot = client.menu_view();
  if (snapshot === lastMenu) return;
  lastMenu = snapshot;
  menu.hidden = !snapshot;
  if (!snapshot) return;
  const [page, heading, detail, actions, notice, trail, accessibility, presentation] = JSON.parse(snapshot);
  document.getElementById("heading").textContent = heading;
  document.getElementById("detail").textContent = detail;
  document.getElementById("notice").textContent = notice;
  const previousPage = menu.dataset.page;
  menu.dataset.page = page;
  menu.dataset.motion = accessibility.motion ? "reduce" : "";
  document.body.classList.toggle("large-text", accessibility.large);
  document.body.classList.toggle("contrast", accessibility.contrast);
  document.getElementById("eyebrow").textContent = ({title:"THE LANTERN TRAIL",trail:"WORLD ATLAS",profile:"WANDERER’S JOURNAL",settings:"LOCAL PREFERENCES",wardrobe:"COSMETICS ONLY",caches:"EARNED IN PLAY"})[page] || "SHROUD";
  const atlas = document.getElementById("atlas");
  const lanterns = document.getElementById("lanterns");
  atlas.hidden = !trail.length;
  if (trail.length) {
    const [worldWidth,worldHeight]=presentation.atlasSize;
    lanterns.style.aspectRatio=worldWidth+"/"+worldHeight;
    const lastRegion = lanterns.dataset.region;
    const lit=trail.map(r=>["Bronze","Silver","Gold"].includes(r[1]));
    const newLights=lanterns.dataset.lit ? JSON.parse(lanterns.dataset.lit).map((v,i)=>lit[i]&&!v) : [];
    lanterns.dataset.lit=JSON.stringify(lit);
    const region = trail.findIndex(row => row[2]);
    lanterns.dataset.region = region;
    while(lanterns.children.length>trail.length) lanterns.lastElementChild.remove();
    trail.forEach(([name,status,selected,x,y],index) => {
      const lantern = lanterns.children[index] || lanterns.appendChild(document.createElement("button"));
      lantern.textContent = name;
      lantern.dataset.medal = status;
      if(newLights[index]&&!accessibility.motion) lantern.classList.add("kindled");
      lantern.style.left = (x / worldWidth * 100) + "%";
      lantern.style.top = (y / worldHeight * 100) + "%";
      lantern.setAttribute("aria-label", `Chapter ${index + 1}, ${name}, ${status}`);
      lantern.setAttribute("aria-pressed", String(selected));
      lantern.onclick = () => {
        if (dragged) return;
        stopGlide();
        client.preview_chapter(index+1); renderMenu();
        lantern.focus({preventScroll:true});
        requestAnimationFrame(()=>atlas.scrollTo({left:lantern.offsetLeft-atlas.clientWidth*.46,behavior:"instant"}));
      };
    });
    if (previousPage !== page || String(region)!==lastRegion) {
      const pin = lanterns.children[region];
      if (pin) atlas.scrollTo({left:pin.offsetLeft-atlas.clientWidth*.46,behavior:"instant"});
    }
  }
  const place=document.getElementById("home-place");
  place.hidden=page!=="title";
  place.textContent=presentation.landmark || "";
  const illustration=document.getElementById("illustration");
  illustration.hidden=!presentation.art;
  illustration.dataset.art=presentation.art || "";
  illustration.replaceChildren();
  if (presentation.art==="wardrobe") {
    const img=document.createElement("img");
    img.alt="Equipped outfit, "+presentation.outfit;
    img.src="living-ink/"+(presentation.outfit==="Reedshade"?"player-reed":"player-ink")+".png";
    img.dataset.outfit=presentation.outfit;
    if (presentation.category==="Mask" && presentation.tint) {
      illustration.style.setProperty("--mask-color","rgb("+presentation.tint.join(",")+")");
      illustration.classList.add("preview-mask");
    } else illustration.classList.remove("preview-mask");
    illustration.append(img);
    if (presentation.sample) {
      const mark=document.createElement("span");
      mark.className="equipment-sample";
      mark.style.backgroundColor=presentation.tint?"rgb("+presentation.tint.join(",")+")":"var(--paper)";
      mark.style.maskImage="url(living-ink/"+presentation.sample+".svg)";
      illustration.append(mark);
    }
  }
  if (page==="title") {
    if (!navigator.onLine) document.getElementById("eyebrow").textContent="OFFLINE   ·   LOCAL JOURNEY";
    else if (offlineReady) document.getElementById("eyebrow").textContent="THE LANTERN TRAIL   ·   OFFLINE READY";
  }
  const nav = document.getElementById("actions");
  nav.replaceChildren(...actions.map(label => {
    const button = document.createElement("button");
    const captions = { "Lantern trail":"World atlas", "Play":"Free journey", "New journey":"Free journey", "My profile":"Journal"};
    button.textContent = captions[label] || label;
    button.setAttribute("aria-label", label);
    if (page==="title" && label==="Seal exchange") {
      button.className="wallet";button.textContent=presentation.seals+" seals";
    }
    const card=presentation.cards?.find(row=>row[0]===label);
    if (card) {
      button.className="cache-card";
      const img=document.createElement("img"), condition=document.createElement("small"), state=document.createElement("span");
      img.alt="";img.src="living-ink/"+label.split(" ")[0].toLowerCase()+"-cache.png";
      button.setAttribute("aria-description", card[1]+". "+card[2]);
      condition.textContent=card[1];state.textContent=card[2];
      button.replaceChildren(img,document.createTextNode(label),condition,state);
    }
    button.onclick = () => {
      try {
        client.choose(page, label);
        renderMenu();
        persist();
      } catch (error) {showError(error);}
    };
    return button;
  }));
  if (previousPage !== page) {
    nav.scrollTop = 0;
    menu.scrollTop = 0;
    menu.querySelector("header").scrollTop = 0;
    document.getElementById("heading").focus({preventScroll:true});
  }
}

function updateViewport() {
  if (!client || !running) return;
  const canvasRect=canvas.getBoundingClientRect(), main=document.querySelector("main").getBoundingClientRect();
  const compact=document.body.classList.contains("compact-room") && matchMedia("(pointer:coarse) and (orientation:landscape)").matches;
  if (canvasRect.width>0) client.viewport(main.width,Math.min(main.height,canvasRect.height),canvasRect.width/1280,compact);
}
new ResizeObserver(updateViewport).observe(canvas);
function draw(now) {
  if (!running) return;
  if (!document.hidden && now-lastFrame >= (lastMenu ? 95 : 1000/60-1.2)) {
    lastFrame = now;
    try {
      const page = client.frame();
      document.body.classList.toggle("in-room", page === "game" || page === "overlay");
      const before=document.body.classList.contains("compact-room");
      document.body.classList.toggle("compact-room",page==="game");
      if (before!==(page==="game")) updateViewport();
      renderMenu();
      if (page === "name" && form.hidden) {nameField.value = ""; form.hidden = false;}
      if (page !== "name") form.hidden = true;
      persist();
      if (page === "closed") {Promise.resolve(saving).then(() => {if (running) location.reload();}); return;}
    } catch (error) {showError(error); return;}
  }
  drawRequest = requestAnimationFrame(draw);
}

play.onclick = async () => {
  play.disabled = true;
  try {
    statusLine.textContent = "Loading the game…";
    const [database, runtime, archive] = await Promise.all([
      storage(), loadPyodide({indexURL:new URL("runtime/", location.href).href}),
      fetch("game.zip").then(response => {
        if (!response.ok) throw new Error("Game files could not be loaded.");
        return response.arrayBuffer();
      })
    ]);
    db = database;
    python = runtime;
    statusLine.textContent = "Preparing artwork and sound…";
    python._api._skip_unwind_fatal_error = true;
    python.canvas.setCanvas2D(canvas);
    await python.loadPackage(["pygame-ce", "sqlite3"]);
    python.unpackArchive(archive, "zip", {extractDir:"/game"});
    statusLine.textContent = "Opening your local profile…";
    await restore();
    python.runPython("import sys; sys.path.insert(0, '/game')");
    client = python.pyimport("client");
    client.start();
    running = true;
    start.hidden = true;
    document.body.classList.add("playing");
    canvas.focus();
    drawRequest = requestAnimationFrame(draw);
  } catch (error) {showError(error);}
};
if ("serviceWorker" in navigator && /^https?:$/.test(location.protocol)) {
  navigator.serviceWorker.register("./sw.js").then(() => navigator.serviceWorker.ready).then(() => {
    offlineReady = true;
    if (running) lastMenu = "";
  }).catch(error => console.warn("Offline installation unavailable", error));
}
window.shroudSuspend = suspend;
