document.querySelectorAll("[data-imprimer]").forEach((b) => {
  b.hidden = false;
  b.addEventListener("click", () => window.print());
});
