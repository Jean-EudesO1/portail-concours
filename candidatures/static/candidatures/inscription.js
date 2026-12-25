// Améliore le formulaire : sans JavaScript, les trois parties restent affichées et utilisables.
(() => {
  const form = document.querySelector("[data-inscription]");
  if (!form) return;

  // Ne propose que les cycles et spécialités ouverts au niveau choisi.
  const acces = JSON.parse(document.getElementById("acces").textContent);
  const { niveau, cycle, specialite } = form.elements;
  const champSpecialite = specialite.closest(".champ");

  const limiter = (select, permis) => {
    for (const option of select.options) {
      if (!option.value) continue;
      option.hidden = option.disabled = !permis.includes(option.value);
    }
    if (select.selectedOptions[0]?.disabled) select.value = "";
  };
  const actualiser = () => {
    const cycles = acces[niveau.value] ?? {};
    cycle.disabled = !niveau.value;
    limiter(cycle, Object.keys(cycles));
    const specialites = cycles[cycle.value] ?? [];
    limiter(specialite, specialites);
    champSpecialite.hidden = !specialites.length;
    specialite.required = specialites.length > 0;
  };
  niveau.addEventListener("change", actualiser);
  cycle.addEventListener("change", actualiser);
  actualiser();

  // Une étape à la fois.
  const etapes = [...form.querySelectorAll("fieldset[data-etape]")];
  const reperes = [...document.querySelectorAll(".etapes li")];
  const precedent = form.querySelector("[data-precedent]");
  const suivant = form.querySelector("[data-suivant]");
  const envoyer = form.querySelector("[type=submit]");
  let courante = 0;

  const montrer = (n, deplacer = true) => {
    courante = n;
    etapes.forEach((e, i) => { e.hidden = i !== n; });
    reperes.forEach((r, i) => (i === n ? r.setAttribute("aria-current", "step") : r.removeAttribute("aria-current")));
    precedent.hidden = n === 0;
    suivant.hidden = n === etapes.length - 1;
    envoyer.hidden = !suivant.hidden;
    if (deplacer) {
      document.querySelector(".etapes").scrollIntoView({ block: "start" });
      etapes[n].querySelector("legend").focus({ preventScroll: true });
    }
  };
  const valide = () => {
    const fautif = [...etapes[courante].querySelectorAll("input, select")].find((c) => !c.checkValidity());
    fautif?.reportValidity();
    return !fautif;
  };

  document.querySelector(".etapes").hidden = false;
  suivant.addEventListener("click", () => { if (valide()) montrer(courante + 1); });
  precedent.addEventListener("click", () => montrer(courante - 1));
  form.addEventListener("submit", (e) => {
    // La touche Entrée fait avancer d'une étape au lieu d'envoyer un dossier inachevé.
    if (courante < etapes.length - 1) {
      e.preventDefault();
      if (valide()) montrer(courante + 1);
      return;
    }
    envoyer.disabled = true;
  });
  document.querySelectorAll(".alerte a[href^='#id_']").forEach((lien) =>
    lien.addEventListener("click", (e) => {
      const champ = document.querySelector(lien.getAttribute("href"));
      const n = etapes.findIndex((etape) => etape.contains(champ));
      if (n < 0) return;
      e.preventDefault();
      montrer(n, false);
      champ.focus();
    })
  );
  const erreur = etapes.findIndex((e) => e.querySelector("[aria-invalid=true]"));
  montrer(Math.max(erreur, 0), false);
  form.noValidate = true;
  addEventListener("pageshow", () => { envoyer.disabled = false; });
})();
