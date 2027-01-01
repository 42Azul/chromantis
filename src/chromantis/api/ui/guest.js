"use strict";

const byId = id => document.getElementById(id);
const grid = byId("grid");
const cover = byId("cover");
const coverImage = cover.querySelector(".print-image");
const modal = document.querySelector("dialog");
const more = byId("more");
const next = byId("next");
let album;
let current = -1;
let opener;
let photoRequest;
let fullPhoto;
let touch;

const missingLink = "Vuelve a abrir el enlace completo desde el mensaje que recibiste.";
const unavailable = "Puede que haya caducado o que ya no esté activo. Pide otro enlace a quien te lo envió.";

function showStatus(title, message) {
  byId("title").textContent = title;
  byId("status").textContent = message;
}

function clearFullPhoto() {
  if (fullPhoto) URL.revokeObjectURL(fullPhoto);
  fullPhoto = undefined;
  byId("large").removeAttribute("src");
  byId("large").alt = "";
  byId("save").removeAttribute("href");
  byId("large").hidden = byId("save").hidden = true;
}

function closeViewer(restoreFocus = true) {
  photoRequest?.abort();
  photoRequest = undefined;
  current = -1;
  touch = undefined;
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
    byId("large").src = byId("save").href = fullPhoto;
    byId("large").alt = `Foto ${index + 1} de ${session.total}`;
    byId("save").download = `foto-${index + 1}.jpg`;
    byId("loading").textContent = "";
    byId("large").hidden = byId("save").hidden = false;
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

const photo = byId("photo");
photo.onpointerdown = event => {
  if (!event.isPrimary) touch = undefined;
  else if (event.pointerType === "touch" && !event.target.closest("button")) {
    touch = { id: event.pointerId, x: event.clientX, y: event.clientY };
  }
};
photo.onpointercancel = () => { touch = undefined; };
photo.onpointerup = event => {
  if (touch?.id !== event.pointerId) return;
  const x = event.clientX - touch.x;
  const y = event.clientY - touch.y;
  touch = undefined;
  if (Math.abs(x) > 48 && Math.abs(x) > Math.abs(y) * 1.5) movePhoto(x < 0 ? 1 : -1);
};

window.addEventListener("pagehide", () => {
  clearAlbum();
  showStatus("Abre tu enlace", missingLink);
});
window.addEventListener("hashchange", openLink);
openLink();
