/** Accessible reusable modal dialog with keyboard Escape handling. */

const backdrop = () => document.getElementById("modal-backdrop");
const titleEl = () => document.getElementById("modal-title");
const bodyEl = () => document.getElementById("modal-body");

let initialized = false;

export function initModal() {
  if (initialized) return;
  initialized = true;
  document.getElementById("modal-close-btn")?.addEventListener("click", closeModal);
  backdrop()?.addEventListener("click", (e) => {
    if (e.target === backdrop()) closeModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !backdrop()?.classList.contains("hidden")) {
      closeModal();
    }
  });
}

export function openModal(title, htmlContent, onMount = null) {
  initModal();
  titleEl().textContent = title;
  bodyEl().innerHTML = htmlContent;
  backdrop().classList.remove("hidden");
  if (typeof onMount === "function") {
    onMount(bodyEl());
  }
  const firstInput = bodyEl().querySelector("input, select, textarea, button");
  if (firstInput) firstInput.focus();
}

export function closeModal() {
  backdrop()?.classList.add("hidden");
  if (bodyEl()) bodyEl().innerHTML = "";
}
