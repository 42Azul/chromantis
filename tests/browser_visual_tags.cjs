// Run with Playwright and Chromium. SCREENSHOT_DIR optionally captures the synthetic UI.
const assert = require("node:assert/strict");
const { join } = require("node:path");
const { chromium } = require("playwright");

const origin = "http://127.0.0.1:8123";
const ui = join(__dirname, "../src/chromantis/api/ui");
const album = {
  path: "2024/Paseo de prueba", title: "Paseo de prueba", year: 2024,
  event_date: "2024-06-05", event_date_source: "album_correction", reason: "year_corrected=2024",
};
const photo = number => ({
  path: `${album.path}/Foto-${number}.jpg`, folder_path: album.path, event_date: album.event_date,
  title: `Foto-${number}.jpg`, identity: `synthetic-${number}`,
});
const tags = (...names) => names.map(tag => ({ tag, count: tag === "barco de vela" ? 25 : 1 }));

async function main() {
  const { CHROMIUM_EXECUTABLE, SCREENSHOT_DIR } = process.env;
  const browser = await chromium.launch({ executablePath: CHROMIUM_EXECUTABLE });
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    const errors = [];
    page.on("pageerror", error => errors.push(error));
    const requests = [];
    let enabled;
    let mode = "missing";
    let releaseSlowPage;
    let releaseSlowSearch;
    await page.route("**/*", async route => {
      const request = route.request();
      const url = new URL(request.url());
      assert.equal(url.origin, origin);
      if (!url.pathname.startsWith("/api/v1/")) {
        return route.fulfill({ path: join(ui, url.pathname === "/" ? "index.html" : url.pathname.split("/").at(-1)) });
      }
      assert.equal(request.method(), "GET", "Browsing automatic tags must be read-only.");
      const endpoint = url.pathname.slice("/api/v1/".length);
      const params = Object.fromEntries(url.searchParams);
      requests.push([endpoint, params]);
      const respond = json => route.fulfill({ json });
      switch (endpoint) {
        case "auth/me":
          return respond({ item: { first_name: "Familia de prueba", auth_mode: "family", role: "viewer" }, can_curate_albums: true });
        case "archive-status":
          return respond({ item: { thumbnails: true } });
        case "album-review":
          return respond({ item: null });
        case "album-review/people":
          return respond({ items: [] });
        case "album-tags":
        case "photo-tag-catalog":
          return respond({ items: endpoint === "album-tags" ? tags("paseo") : [], next_offset: null,
            ...(mode === "missing" ? {} : { visual_tags: enabled }) });
        case "visual-tags": {
          if (!enabled) return route.fulfill({ status: 404, json: {} });
          if (params.name === "pendiente") await new Promise(resolve => { releaseSlowPage = resolve; });
          const items = params.name === "pendiente" ? tags("resultado antiguo")
            : params.offset === "20" || params.name === "barco" ? tags("barco de vela")
              : params.name ? [] : tags("atardecer", "árbol", "bicicleta", "bosque", "cascada", "montaña");
          return respond({ items, next_offset: params.offset === "0" && !params.name ? 20 : null });
        }
        case "visual-images":
          if (!enabled) return route.fulfill({ status: 404, json: {} });
          if (params.tag === "barco") return respond({ items: [], next_offset: null });
          assert.equal(params.tag, "barco de vela");
          return respond(params.offset === "0"
            ? { items: Array.from({ length: 24 }, (_, index) => photo(index + 1)), next_offset: 24 }
            : { items: [photo(25)], next_offset: null });
        case "photo-search":
          if (params.q === "consulta anterior") {
            await new Promise(resolve => { releaseSlowSearch = resolve; });
            return route.abort();
          }
          assert.deepEqual(params, { q: "barco en 2024", offset: params.offset, limit: "24" });
          return respond(params.offset === "0"
            ? { items: [{ ...photo(1), match_sources: ["manual"] }], next_offset: 24 }
            : { items: [{ ...photo(25), match_sources: ["manual", "visual"] }], next_offset: null });
        case "thumbnail":
        case "image":
          return route.fulfill({ contentType: "image/svg+xml", body:
            `<svg xmlns="http://www.w3.org/2000/svg" width="640" height="480" viewBox="0 0 640 480">
               <path fill="#d2dfd8" d="M0 0h640v480H0z"/><circle fill="#f3cb8b" cx="475" cy="111" r="52"/>
               <path fill="#6792a0" d="M0 310h640v170H0z"/><path fill="#f8f2e3" d="M326 95v247H173z"/>
               <path fill="#8f5842" d="M145 358h346l-66 44H214z"/><path fill="#c6d6d7" d="M0 419h150v7H0zm489-82h151v7H489z"/>
             </svg>` });
        case "photo-tags":
          return respond({ items: [{ manual_tags: [] }] });
        case "image-dates":
          return respond({ item: { ...album, indexed_event_date: "2024-04-04" } });
        case "folders":
          return respond({ items: [album] });
        default:
          assert.fail(`Unexpected API request: ${endpoint}`);
      }
    });

    const catalog = page.locator("#album-tag-catalog");
    const kind = page.locator("#tag-catalog-kind");
    const list = page.locator("#album-tags-list");
    const filter = page.locator("#tag-catalog-name");
    const byName = name => page.getByRole("button", { name, exact: true });
    const sailboat = list.getByRole("button", { name: "barco de vela · 25" });
    const resultTitle = page.locator("#results-title");
    const capture = async scene => {
      if (!SCREENSHOT_DIR) return;
      for (const theme of ["light", "dark"]) {
        await page.locator("#appearance").selectOption(theme);
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        await page.screenshot({ path: join(SCREENSHOT_DIR, `${scene}-${theme}.png`), fullPage: true });
      }
    };

    for (mode of ["missing", "disabled", "enabled"]) {
      enabled = mode === "enabled";
      await page.goto(origin);
      await page.locator("#archive-nav").click();
      if (enabled) {
        await page.locator("#scope").selectOption({ label: "Fotos" });
        await page.locator("#query").fill("consulta anterior");
        await Promise.all([
          page.waitForRequest(request => new URL(request.url()).searchParams.get("q") === "consulta anterior"),
          page.locator("#archive-search").click(),
        ]);
        await page.locator("#query").fill("barco en 2024");
        await page.locator("#archive-search").click();
        await page.getByText("Coincidencia: etiqueta manual", { exact: true }).waitFor();
        releaseSlowSearch();
        await page.waitForFunction(() => document.activeElement.id === "results-title");
        assert.equal(await page.locator("#photo-year-filter").isVisible(), false);
        assert.equal(await page.locator("#photo-tag-filter").isVisible(), false);
        assert.equal(await byName("Guardar búsqueda").count(), 0);
        await byName("Página siguiente").click();
        await page.getByText("Coincidencia: etiqueta manual · sugerencia automática", { exact: true }).waitFor();
        await page.waitForFunction(() => document.activeElement.id === "results-title");
        await page.locator("#results img").waitFor();
        await capture("busqueda-fotos");
        assert.deepEqual(requests.filter(([endpoint]) => endpoint === "photo-search"), [
          ["photo-search", { q: "consulta anterior", offset: "0", limit: "24" }],
          ["photo-search", { q: "barco en 2024", offset: "0", limit: "24" }],
          ["photo-search", { q: "barco en 2024", offset: "24", limit: "24" }],
        ]);
        await page.locator("#scope").selectOption("folders");
        await page.locator("#query").fill("");
      }
      await catalog.locator("summary").click();
      await list.getByRole("button", { name: "paseo · 1" }).waitFor();
      assert.equal(await kind.locator('[value="visual"]').isDisabled(), !enabled);
      assert.equal(await page.locator('#scope [value="visual"]').count(), Number(enabled));
      await kind.selectOption("photos");
      await page.getByText(enabled
        ? "No hay etiquetas manuales en esta página. Puedes consultar «Automáticas de fotos»."
        : "No hay etiquetas manuales en esta página.", { exact: true }).waitFor();
    }
    assert.ok(!requests.some(([endpoint]) => endpoint.startsWith("visual-")));

    await kind.selectOption("visual");
    await list.getByRole("button", { name: "atardecer · 1" }).waitFor();
    await capture("catalogo");
    await byName("Más etiquetas").click();
    await sailboat.waitFor();
    assert.deepEqual(requests.at(-1), ["visual-tags", { limit: "20", offset: "20", name: "" }]);
    await byName("Etiquetas anteriores").click();
    await byName("Más etiquetas").waitFor();

    await filter.fill("pendiente");
    await Promise.all([
      page.waitForRequest(request => new URL(request.url()).searchParams.get("name") === "pendiente"),
      byName("Filtrar etiquetas").click(),
    ]);
    await filter.fill("barco");
    const pending = page.waitForResponse(response => new URL(response.url()).searchParams.get("name") === "pendiente");
    await byName("Filtrar etiquetas").click();
    await sailboat.waitFor();
    releaseSlowPage();
    await pending;
    await sailboat.click();
    await byName("Página siguiente").click();
    const photo25 = byName("Abrir Foto-25.jpg");
    await photo25.waitFor({ state: "visible" });
    assert.equal(await resultTitle.textContent(), "Etiqueta automática: barco de vela");
    assert.equal(await page.locator("#results .photo-tags-button").count(), 0);
    assert.deepEqual(requests.filter(([endpoint]) => endpoint === "visual-images"), [
      ["visual-images", { tag: "barco de vela", offset: "0", limit: "24" }],
      ["visual-images", { tag: "barco de vela", offset: "24", limit: "24" }],
    ]);
    await page.locator("#results img").waitFor();
    await capture("fotos");
    await photo25.click();
    const viewer = page.locator("#lightbox");
    await viewer.getByText("Fecha del álbum", { exact: true }).waitFor();
    assert.match(await viewer.innerText(), /2024-06-05/);
    assert.doesNotMatch(await viewer.innerText(), /corregida|2024-04-04/);
    await viewer.getByRole("button", { name: "Cerrar" }).click();
    assert.equal(await photo25.evaluate(node => node === document.activeElement), true);

    await byName("Ver álbum de Foto-25.jpg").click();
    await page.locator("#album-browse").getByRole("heading", { name: album.title }).waitFor();
    await byName("Volver a resultados").click();
    await page.waitForFunction(() => document.activeElement.getAttribute("data-source-photo")?.endsWith("Foto-25.jpg"));
    await byName("Volver a etiquetas").click();
    await sailboat.waitFor();
    assert.equal(await filter.inputValue(), "barco");
    await page.locator("#query").fill("barco");
    await page.locator("#archive-search").click();
    await page.getByText("No hay fotos con esa etiqueta automática.").waitFor();
    assert.equal(await page.locator("#results .photo-card").count(), 0);

    enabled = false;
    await sailboat.click();
    await page.getByText("Las etiquetas automáticas ya no están disponibles.").waitFor();
    assert.ok(await kind.locator('[value="visual"]').isDisabled());
    await page.locator("#timeline summary").click();
    await page.locator("#timeline-search").click();
    const folder = page.locator("#results .folder-card");
    await folder.getByText("2024-06-05").waitFor();
    assert.doesNotMatch(await folder.innerText(), /corregid/i);
    assert.deepEqual(errors, []);
    console.log("Photo search, visual tag catalog, and family dates passed in Chromium.");
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
