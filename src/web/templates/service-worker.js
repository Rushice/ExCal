// Shows the "no connection" page when the server can't be reached. Only the static files are
// ever stored on the phone: never a page with data, or the reply to an action.

// Filled in by the server. Any change to a static file changes the version, and so this script,
// which is how browsers know to install it again
const CACHE = "excal-{{ version }}";
const FILES = {{ files | tojson }};

const OFFLINE_PAGE = "/static/offline.html";
const LONGEST_WAIT = 10_000; // In ms. A computer that is off may never answer

self.addEventListener("install", (event) => {
  event.waitUntil(saveFiles());
});

self.addEventListener("activate", (event) => {
  event.waitUntil(removeOldFiles());
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== location.origin) return;

  if (request.mode === "navigate") {
    event.respondWith(openPage(request));
  } else if (FILES.includes(url.pathname)) {
    // The "no connection" page asks for saved files, so that it doesn't wait for the server too
    event.respondWith(url.search === "?saved" ? savedFile(request) : openFile(request));
  }
  // The browser handles everything else as if this script weren't here
});

async function saveFiles() {
  const cache = await caches.open(CACHE);
  // no-cache makes the browser check with the server that its own copies are up to date
  await cache.addAll(FILES.map((file) => new Request(file, { cache: "no-cache" })));
  await self.skipWaiting();
}

async function removeOldFiles() {
  const names = await caches.keys();
  const old = names.filter((name) => name.startsWith("excal-") && name !== CACHE);
  await Promise.all(old.map((name) => caches.delete(name)));
  await self.clients.claim();
}

async function openPage(request) {
  try {
    const response = await fetchInTime(request);
    // Tailscale answers with 502 when ExCal isn't running on the computer. ExCal never does
    if (response.status !== 502) return response;
  } catch {
    // The server can't be reached
  }
  return savedFile(OFFLINE_PAGE);
}

// The server's copy comes first, so that a new page never gets an old script or style
async function openFile(request) {
  try {
    return await fetchInTime(request);
  } catch {
    return savedFile(request);
  }
}

async function savedFile(request) {
  const cache = await caches.open(CACHE);
  return (await cache.match(request, { ignoreSearch: true })) ?? Response.error();
}

async function fetchInTime(request) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), LONGEST_WAIT);
  try {
    return await fetch(request, { signal: controller.signal });
  } finally {
    clearTimeout(timer); // Only the wait for an answer is limited, not the download
  }
}
