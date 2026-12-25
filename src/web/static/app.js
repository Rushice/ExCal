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

// ── sending a form ──

// Something else can answer when the server is stopped, such as Tailscale
const isFromExCal = (xhr) => Boolean(xhr.getResponseHeader("X-ExCal"));

// A second tap soon after the first must not hit something that moved under it
let tapsTimer;
function ignoreTaps() {
  document.body.classList.add("ignore-taps");
  clearTimeout(tapsTimer);
  tapsTimer = setTimeout(() => document.body.classList.remove("ignore-taps"), 700);
}

document.addEventListener("htmx:beforeRequest", ({ detail }) => {
  ignoreTaps();
  // Wherever the last change was confirmed, it may no longer be true
  const old = document.querySelectorAll(`.messages .done, #${detail.elt.id} .messages > *`);
  for (const message of old) message.remove();
});

document.addEventListener("htmx:beforeSwap", ({ detail }) => {
  if (!isFromExCal(detail.xhr)) detail.shouldSwap = false;
  // Done with, unlike the others that are open in the list
  else if (!detail.isError) detail.requestConfig.elt.closest(".rows details")?.removeAttribute("open");
});

// A new list keeps the forms that are open in the old one, with what was typed in them
document.addEventListener("htmx:oobBeforeSwap", ({ detail }) => {
  for (const { id } of detail.target.querySelectorAll("details[open] > .changes")) {
    const changes = detail.fragment.querySelector(`#${id}`);
    changes?.setAttribute("hx-preserve", "");
    changes?.closest("details").setAttribute("open", "");
  }
});

function showUnreachable(form) {
  const message = document.createElement("p");
  message.className = "error";
  message.setAttribute("role", "alert");
  message.textContent =
    "ExCal didn't answer. What you typed is still here, and it is safe to try again.";
  form.querySelector(".messages").replaceChildren(message);
}

// Also when there was no reply
document.addEventListener("htmx:afterRequest", ({ detail }) => {
  ignoreTaps();
  // The reply may have replaced the form that was sent, or its list
  const form = document.getElementById(detail.requestConfig.elt.id);
  if (!isFromExCal(detail.xhr)) showUnreachable(form);
  const message = document.querySelector(".messages .done") ?? form?.querySelector(".messages .error");
  message?.scrollIntoView({ block: "nearest" });
});
