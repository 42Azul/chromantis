"use strict";

const byId = id => document.getElementById(id);
const grid = byId("grid");
const cover = byId("cover");
const coverImage = cover.querySelector(".print-image");
const modal = document.querySelector("dialog");
const more = byId("more");
const next = byId("next");
const photo = byId("photo");
const large = byId("large");
const zoomIn = byId("zoom-in");
const zoomOut = byId("zoom-out");
const zoomFit = byId("zoom-fit");
const maxZoom = 4;
const pointers = new Map();
let scale = 1;
let panX = 0;
let panY = 0;
let gesture;
let lastTap;
let album;
let current = -1;
let opener;
let photoRequest;
let fullPhoto;

const missingLink = "Vuelve a abrir el enlace completo desde el mensaje que recibiste.";
const unavailable = "Puede que haya caducado o que ya no esté activo. Pide otro enlace a quien te lo envió.";

function showStatus(title, message) {
  byId("title").textContent = title;
  byId("status").textContent = message;
}

function clearFullPhoto() {
  if (fullPhoto) URL.revokeObjectURL(fullPhoto);
  fullPhoto = undefined;
  large.removeAttribute("src");
  large.alt = "";
  byId("save").removeAttribute("href");
  large.hidden = byId("save").hidden = true;
  for (const id of pointers.keys()) {
    if (photo.hasPointerCapture(id)) photo.releasePointerCapture(id);
  }
  pointers.clear();
  gesture = lastTap = undefined;
  setZoom(1);
}

function closeViewer(restoreFocus = true) {
  photoRequest?.abort();
  photoRequest = undefined;
  current = -1;
  clearFullPhoto();
  if (modal.open) modal.close();
  if (restoreFocus) opener?.focus({ preventScroll: true });
  opener = undefined;
}

function clearAlbum() {
  if (album) {
    album.key = "";
    album.controller.abort();
    album.observer.disconnect();
    album.queued.length = album.photos.length = 0;
    album = undefined;
  }
  closeViewer(false);
  for (const img of document.querySelectorAll("main img")) URL.revokeObjectURL(img.src);
  coverImage.replaceChildren();
  grid.replaceChildren();
  cover.hidden = byId("gallery").hidden = byId("details").hidden = true;
  more.hidden = byId("retry").hidden = true;
  byId("page-status").textContent = "";
  byId("viewer-title").textContent = "";
  byId("position").textContent = "";
  byId("loading").textContent = "";
  byId("navigation-note").textContent = "";
  byId("count").textContent = "";
  byId("expiry").textContent = "";
  byId("expiry").removeAttribute("datetime");
}

function expireAlbum() {
  const restoreFocus = modal.open || document.activeElement?.closest("main");
  clearAlbum();
  showStatus("Enlace no disponible", unavailable);
  if (restoreFocus) byId("title").focus();
}

async function get(session, path, signal = session.controller.signal) {
  if (album !== session) throw new Error();
  const response = await fetch(`/share/${path}`, {
    headers: { "X-Chromantis-Share": session.key },
    credentials: "omit", cache: "no-store", redirect: "error", referrerPolicy: "no-referrer", signal,
  });
  if (album !== session || signal.aborted) throw new Error();
  if ([401, 403, 404].includes(response.status)) expireAlbum();
  if (!response.ok) throw new Error();
  return response;
}

async function showPhoto(index, button) {
  const session = album;
  if (!session || index < 0 || index >= session.photos.length) return;
  photoRequest?.abort();
  const request = new AbortController();
  photoRequest = request;
  current = index;
  if (!modal.open) {
    opener = button;
    modal.showModal();
  }
  clearFullPhoto();
  byId("position").textContent = `Foto ${index + 1} de ${session.total}`;
  byId("previous").setAttribute("aria-disabled", String(index === 0));
  next.setAttribute("aria-disabled", String(index === session.photos.length - 1 && session.offset === null));
  byId("navigation-note").textContent = "";
  byId("loading").textContent = "Abriendo la foto…";
  byId("retry-photo").hidden = true;
  try {
    const blob = await (await get(session, `photo/${session.photos[index]}`, request.signal)).blob();
    if (request.signal.aborted) return;
    fullPhoto = URL.createObjectURL(blob);
    large.src = byId("save").href = fullPhoto;
    large.alt = `Foto ${index + 1} de ${session.total}`;
    byId("save").download = `foto-${index + 1}.jpg`;
    byId("loading").textContent = "";
    large.hidden = byId("save").hidden = false;
  } catch {
    if (request.signal.aborted) return;
    byId("loading").textContent = "No se ha podido abrir esta foto.";
    byId("retry-photo").hidden = false;
  }
}

function previews(session) {
  while (album === session && session.active < 2 && session.queued.length) {
    const button = session.queued.shift();
    session.active++;
    get(session, `preview/${session.photos[button.value]}`).then(r => r.blob()).then(blob => {
      if (album !== session) return;
      const img = new Image();
      img.alt = "";
      img.src = URL.createObjectURL(blob);
      (button === cover ? coverImage : button).replaceChildren(img);
    }).catch(() => {
      if (album === session && button !== cover) button.textContent = "Ver foto";
    }).finally(() => {
      session.active--;
      previews(session);
    });
  }
}

function appendPhoto(session, photo) {
  const index = session.photos.push(photo) - 1;
  const button = index === 0 ? cover : document.createElement("button");
  button.value = String(index);
  button.onclick = () => showPhoto(index, button);
  if (index > 0) {
    button.type = "button";
    button.className = "thumbnail";
    button.setAttribute("aria-label", `Abrir foto ${index + 1}`);
    grid.append(button);
  }
  session.observer.observe(button);
  return button;
}

async function loadPage(session) {
  const firstPage = session.offset === 0;
  const retry = byId("retry");
  if (firstPage) {
    showStatus("Abriendo el álbum…", "Cargando las fotos.");
    retry.setAttribute("aria-disabled", "true");
  } else {
    more.setAttribute("aria-disabled", "true");
    byId("page-status").textContent = "Cargando más fotos…";
  }
  try {
    const page = await (await get(session, `album?offset=${session.offset}`)).json();
    if (album !== session) return;
    session.total = page.count;
    session.offset = page.next;
    if (firstPage) {
      const title = (page.title || "").replace(/^\d{4}(?:[-_ ]\d{2}){2}[-_ ]+/, "").replaceAll("_", " ").trim();
      const displayTitle = title ? title[0].toLocaleUpperCase("es") + title.slice(1) : page.title || "Álbum compartido";
      showStatus(displayTitle, page.count ? "" : "Este álbum todavía no tiene fotos.");
      byId("viewer-title").textContent = displayTitle;
      byId("count").textContent = page.count === 1 ? "1 foto" : `${page.count} fotos`;
      byId("expiry").dateTime = page.expires_at;
      byId("expiry").textContent = new Date(page.expires_at).toLocaleDateString("es", { dateStyle: "long" });
      byId("details").hidden = !page.count;
      cover.hidden = !page.photos.length;
      byId("gallery").hidden = page.count < 2;
      if (document.activeElement === retry) byId("title").focus();
      retry.hidden = true;
    }
    let firstAdded;
    for (const photo of page.photos) {
      const button = appendPhoto(session, photo);
      firstAdded ??= button;
    }
    if (document.activeElement === more && firstAdded) firstAdded.focus();
    more.hidden = session.offset === null;
    more.textContent = "Ver más fotos";
    byId("page-status").textContent = "";
  } catch {
    if (album !== session) return;
    if (firstPage) {
      showStatus("No pudimos abrir el álbum", "Comprueba tu conexión y vuelve a intentarlo.");
      retry.hidden = false;
    } else {
      byId("page-status").textContent = "No se han podido cargar más fotos.";
      more.textContent = "Reintentar";
    }
  } finally {
    if (album === session) {
      retry.removeAttribute("aria-disabled");
      more.removeAttribute("aria-disabled");
    }
  }
}

function load(session) {
  if (session.offset === null) return;
  session.pending ??= loadPage(session).finally(() => { session.pending = undefined; });
  return session.pending;
}

async function movePhoto(direction) {
  const session = album;
  if (!session || !modal.open) return;
  const index = current + direction;
  if (index === session.photos.length && session.offset !== null) {
    const request = photoRequest;
    byId("navigation-note").textContent = "Cargando más fotos…";
    await load(session);
    if (album !== session || request !== photoRequest) return;
    byId("navigation-note").textContent = index < session.photos.length
      ? "" : "No se han podido cargar más fotos. Vuelve a pulsar Siguiente.";
  }
  showPhoto(index);
}

function openLink() {
  // The fragment is a one-time input to this page, never a request target or saved session.
  const key = location.hash.slice(1);
  history.replaceState(null, "", "/share/");
  clearAlbum();
  if (!key) {
    showStatus("Abre tu enlace", missingLink);
    return;
  }
  if (!/^[\w-]{43}$/.test(key)) {
    showStatus("Enlace no disponible", unavailable);
    return;
  }
  const session = {
    key, controller: new AbortController(), photos: [], queued: [], active: 0, offset: 0, total: 0,
  };
  session.observer = new IntersectionObserver(entries => {
    if (album !== session) return;
    for (const { isIntersecting, target } of entries) {
      if (!isIntersecting) continue;
      session.observer.unobserve(target);
      session.queued.push(target);
    }
    previews(session);
  }, { rootMargin: "200px" });
  album = session;
  window.scrollTo(0, 0);
  load(session);
}

next.onclick = () => movePhoto(1);
byId("previous").onclick = () => movePhoto(-1);
more.onclick = byId("retry").onclick = () => { if (album) load(album); };
byId("retry-photo").onclick = () => {
  byId("close").focus();
  showPhoto(current);
};
byId("close").onclick = () => closeViewer();
modal.oncancel = event => {
  event.preventDefault();
  closeViewer();
};
modal.onkeydown = event => {
  if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
  event.preventDefault();
  movePhoto(event.key === "ArrowRight" ? 1 : -1);
};

function renderZoom() {
  const width = photo.clientWidth;
  const height = photo.clientHeight;
  if (scale === 1 || !large.naturalWidth) {
    panX = panY = 0;
  } else {
    const fit = Math.min(width / large.naturalWidth, height / large.naturalHeight);
    const boundX = Math.max(0, (large.naturalWidth * fit * scale - width) / 2);
    const boundY = Math.max(0, (large.naturalHeight * fit * scale - height) / 2);
    panX = Math.max(-boundX, Math.min(boundX, panX));
    panY = Math.max(-boundY, Math.min(boundY, panY));
  }
  large.style.transform = `translate(${panX}px, ${panY}px) scale(${scale})`;
  photo.classList.toggle("zoomed", scale > 1);
  const ready = !large.hidden && large.naturalWidth > 0;
  zoomIn.setAttribute("aria-disabled", String(!ready || scale === maxZoom));
  zoomOut.setAttribute("aria-disabled", String(!ready || scale === 1));
  zoomFit.setAttribute("aria-disabled", String(!ready || scale === 1));
}

function setZoom(target, anchor, dx = 0, dy = 0) {
  const clamped = Math.max(1, Math.min(maxZoom, target));
  const ratio = clamped / scale;
  const bounds = photo.getBoundingClientRect();
  const x = anchor ? anchor.x - bounds.left - bounds.width / 2 : 0;
  const y = anchor ? anchor.y - bounds.top - bounds.height / 2 : 0;
  panX = x + (panX - x) * ratio + dx;
  panY = y + (panY - y) * ratio + dy;
  scale = clamped;
  renderZoom();
}

function toggleZoom(point) {
  if (!large.hidden && large.naturalWidth) setZoom(scale > 1 ? 1 : 2, point);
}

const pointerPosition = event => ({ x: event.clientX, y: event.clientY });
const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const midpoint = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });
large.addEventListener("load", renderZoom);
new ResizeObserver(renderZoom).observe(photo);
zoomIn.onclick = () => { if (zoomIn.getAttribute("aria-disabled") === "false") setZoom(scale * 1.5); };
zoomOut.onclick = () => { if (zoomOut.getAttribute("aria-disabled") === "false") setZoom(scale / 1.5); };
zoomFit.onclick = () => { if (zoomFit.getAttribute("aria-disabled") === "false") setZoom(1); };

photo.addEventListener("wheel", event => {
  if (large.hidden || !large.naturalWidth || !event.deltaY) return;
  event.preventDefault();
  const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? photo.clientHeight : 1;
  const delta = Math.max(-250, Math.min(250, event.deltaY * unit));
  setZoom(scale * Math.exp(-delta / 300), pointerPosition(event));
}, { passive: false });

photo.onpointerdown = event => {
  if (event.button !== 0 || event.target.closest("button")) return;
  const point = pointerPosition(event);
  if (!pointers.size) {
    gesture = { start: point, zoomed: scale > 1, multi: false, dragged: false, time: event.timeStamp };
  } else {
    gesture.multi = true;
    lastTap = undefined;
  }
  pointers.set(event.pointerId, point);
  photo.setPointerCapture(event.pointerId);
};

photo.onpointermove = event => {
  const previous = pointers.get(event.pointerId);
  if (!previous) return;
  const pair = [...pointers.keys()].slice(0, 2);
  const before = pair.map(id => pointers.get(id));
  const point = pointerPosition(event);
  pointers.set(event.pointerId, point);
  if (distance(point, gesture.start) > 10) gesture.dragged = true;
  if (large.hidden || !large.naturalWidth) return;
  if (pair.length === 2 && pair.includes(event.pointerId)) {
    const after = pair.map(id => pointers.get(id));
    const focus = midpoint(...before);
    const moved = midpoint(...after);
    const ratio = distance(...after) / Math.max(1, distance(...before));
    setZoom(scale * ratio, focus, moved.x - focus.x, moved.y - focus.y);
  } else if (pair.length === 1 && scale > 1) {
    setZoom(scale, previous, point.x - previous.x, point.y - previous.y);
  }
};

function endPointer(event) {
  if (!pointers.delete(event.pointerId)) return;
  if (event.type !== "pointerup") {
    gesture.multi = true;
    lastTap = undefined;
  }
  if (pointers.size) return;
  const { start, zoomed, multi, dragged, time } = gesture;
  gesture = undefined;
  if (multi) {
    if (scale <= 1.04) setZoom(1);
    return;
  }
  const { pointerType, timeStamp } = event;
  const point = pointerPosition(event);
  const dx = point.x - start.x;
  const dy = point.y - start.y;
  if (pointerType === "touch" && !zoomed && scale === 1 && Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.5) {
    lastTap = undefined;
    movePhoto(dx < 0 ? 1 : -1);
  } else if (!dragged && distance(start, point) <= 10 && timeStamp - time < 300) {
    if (lastTap?.pointerType === pointerType && timeStamp - lastTap.time <= 300 && distance(point, lastTap.point) <= 36) {
      toggleZoom(point);
      lastTap = undefined;
    } else lastTap = { point, time: timeStamp, pointerType };
  } else lastTap = undefined;
}

photo.onpointerup = photo.onpointercancel = photo.onlostpointercapture = endPointer;

window.addEventListener("pagehide", () => {
  clearAlbum();
  showStatus("Abre tu enlace", missingLink);
});
window.addEventListener("hashchange", openLink);
openLink();
