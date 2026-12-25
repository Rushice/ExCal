"use strict";

// ── dates that start as today on this device's clock ──

// Fields with data-today-in="2026-03" start blank, and are only filled in during that month
function fillInToday() {
  const now = new Date();
  const pad = (number) => String(number).padStart(2, "0");
  const month = `${now.getFullYear()}-${pad(now.getMonth() + 1)}`;
  for (const input of document.querySelectorAll("input[data-today-in]")) {
    // Leave a date that was typed, but not one filled in here on an earlier day
    if (input.value !== (input.dataset.filledIn ?? "")) continue;
    input.value = input.dataset.todayIn === month ? `${month}-${pad(now.getDate())}` : "";
    input.dataset.filledIn = input.value;
  }
}

fillInToday();
document.addEventListener("htmx:load", fillInToday);
document.addEventListener("visibilitychange", fillInToday);

// ── messages in a form's .messages ──

function showUnreachable(form) {
  const message = document.createElement("p");
  message.className = "error";
  message.setAttribute("role", "alert");
  message.textContent =
    "ExCal didn't answer. What you typed is still here, and it is safe to try again.";
  form.querySelector(".messages")?.replaceChildren(message);
}

document.addEventListener("htmx:beforeRequest", ({ detail }) => {
  // Wherever the last change was confirmed, it may no longer be true
  const old = document.querySelectorAll(".messages .done");
  for (const message of [...old, ...(detail.elt.querySelector(".messages")?.children ?? [])]) {
    // Keep its space for a moment, so that a second tap can't hit something that moved
    message.classList.add("cleared");
    setTimeout(() => message.remove(), 1000);
  }
});
document.addEventListener("htmx:sendError", ({ detail }) => showUnreachable(detail.elt));
document.addEventListener("htmx:timeout", ({ detail }) => showUnreachable(detail.elt));

// Something else can answer when the server is stopped, such as Tailscale
document.addEventListener("htmx:beforeSwap", ({ detail }) => {
  if (detail.xhr.getResponseHeader("X-ExCal")) return;
  detail.shouldSwap = false;
  showUnreachable(detail.elt);
});
