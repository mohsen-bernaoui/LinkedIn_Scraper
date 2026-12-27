// A slow form says so and cannot be sent twice.
addEventListener("submit", (event) => {
  const button = event.target.querySelector("button[data-busy]");
  if (!button) return;
  if (event.target.dataset.sent) return event.preventDefault();
  event.target.dataset.sent = "1";
  button.dataset.label = button.textContent;
  button.textContent = button.dataset.busy;
  button.setAttribute("aria-disabled", "true");
});
// Coming back with the Back button restores the page as it was left.
addEventListener("pageshow", () => {
  document.querySelectorAll("form[data-sent]").forEach((form) => {
    delete form.dataset.sent;
    const button = form.querySelector("button[data-busy]");
    button.textContent = button.dataset.label;
    button.removeAttribute("aria-disabled");
  });
});
