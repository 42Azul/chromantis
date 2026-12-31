"use strict";

// Keep the credential out of HTTP request targets, referrers and persistent browser storage.
const byId = id => document.getElementById(id);
let key = location.hash.slice(1);
history.replaceState(null, "", "/share/");
const grid = byId("grid");
const modal = document.querySelector("dialog");
const photos = [];
const queued = [];
let offset = 0;
let total = 0;
let current = -1;
let active = 0;
let loading = false;
let fullPhoto;
const unavailable = "Este enlace ha caducado o ya no está disponible. Pide otro enlace a quien te lo envió.";

function clearFullPhoto() {
  if (fullPhoto) URL.revokeObjectURL(fullPhoto);
  fullPhoto = undefined;
  byId("large").removeAttribute("src");
  byId("save").removeAttribute("href");
  byId("large").hidden = byId("save").hidden = true;
}

function closeAlbum() {
  key = "";
  queued.length = 0;
  photos.length = 0;
  observer.disconnect();
  modal.close();
  clearFullPhoto();
  for (const img of grid.querySelectorAll("img")) URL.revokeObjectURL(img.src);
  grid.replaceChildren();
  byId("more").hidden = byId("retry").hidden = true;
  byId("title").textContent = "Álbum compartido";
  byId("status").textContent = unavailable;
}

async function get(path) {
  if (!key) throw new Error();
  const response = await fetch(`/share/${path}`, {
    headers: { "X-Chromantis-Share": key },
    credentials: "omit", cache: "no-store", redirect: "error", referrerPolicy: "no-referrer",
  });
  if ([401, 403, 404].includes(response.status)) closeAlbum();
  if (!response.ok || !key) throw new Error();
  return response;
}

async function show(index) {
  if (!key || index < 0 || index >= photos.length) return;
  current = index;
  if (!modal.open) modal.showModal();
  clearFullPhoto();
  byId("position").textContent = `Foto ${index + 1} de ${total}`;
  byId("previous").disabled = index === 0;
  byId("next").disabled = index === photos.length - 1 && offset === null;
  byId("loading").hidden = false;
  byId("loading").textContent = "Abriendo la foto…";
  try {
    const blob = await (await get(`photo/${photos[index]}`)).blob();
    if (!key || current !== index || !modal.open) return;
    clearFullPhoto();
    fullPhoto = URL.createObjectURL(blob);
    byId("large").src = byId("save").href = fullPhoto;
    byId("large").alt = `Foto ${index + 1}`;
    byId("save").download = `foto-${index + 1}.jpg`;
    byId("loading").hidden = true;
    byId("large").hidden = byId("save").hidden = false;
  } catch {
    if (current === index) byId("loading").textContent = "No se ha podido abrir esta foto.";
  }
}

function previews() {
  while (active < 2 && queued.length && key) {
    const button = queued.shift();
    active++;
    get(`preview/${photos[button.value]}`).then(r => r.blob()).then(blob => {
      if (!key) return;
      const img = new Image();
      img.alt = "";
      img.src = URL.createObjectURL(blob);
      button.replaceChildren(img);
    }).catch(() => { button.textContent = "Ver foto"; }).finally(() => {
      active--;
      previews();
    });
  }
}

const observer = new IntersectionObserver(entries => {
  for (const entry of entries) {
    if (!entry.isIntersecting) continue;
    observer.unobserve(entry.target);
    queued.push(entry.target);
  }
  previews();
}, { rootMargin: "200px" });

async function load() {
  if (loading || offset === null) return;
  loading = true;
  byId("more").hidden = byId("retry").hidden = true;
  try {
    const album = await (await get(`album?offset=${offset}`)).json();
    if (!key) return;
    const title = (album.title || "").replace(/^\d{4}(?:[-_ ]\d{2}){2}[-_ ]+/, "").replaceAll("_", " ").trim();
    byId("title").textContent = title ? title[0].toLocaleUpperCase("es") + title.slice(1) : album.title || "Álbum compartido";
    const until = new Date(album.expires_at).toLocaleDateString("es", { dateStyle: "long" });
    total = album.count;
    byId("status").textContent = `${total === 1 ? "1 foto" : `${total} fotos`} · Disponible hasta el ${until}`;
    for (const photo of album.photos) {
      const button = document.createElement("button");
      const index = photos.push(photo) - 1;
      button.setAttribute("aria-label", `Abrir foto ${index + 1}`);
      button.value = String(index);
      button.addEventListener("click", () => show(index));
      grid.append(button);
      observer.observe(button);
    }
    offset = album.next;
    byId("more").hidden = offset === null;
    if (!photos.length) byId("status").textContent = "Este álbum todavía no tiene fotos.";
  } catch {
    if (key) {
      byId("status").textContent = "No hemos podido abrir el álbum. Comprueba tu conexión.";
      byId("retry").hidden = false;
    }
  } finally {
    loading = false;
  }
}

async function next() {
  const index = current + 1;
  if (index === photos.length && offset !== null) await load();
  if (modal.open && current === index - 1) {
    if (index < photos.length) show(index);
    else if (offset !== null) byId("position").textContent = "Sin conexión. Vuelve a pulsar Siguiente.";
  }
}

byId("next").onclick = next;
byId("previous").onclick = () => show(current - 1);
byId("more").onclick = byId("retry").onclick = load;
byId("close").onclick = () => modal.close();
modal.onclose = () => { current = -1; clearFullPhoto(); };
modal.onkeydown = event => {
  if (event.key === "ArrowRight") next();
  if (event.key === "ArrowLeft") show(current - 1);
};
window.addEventListener("pagehide", closeAlbum);
if (/^[\w-]{43}$/.test(key)) load();
else closeAlbum();
