/** Side panel of a view. It shows a form, the confirmation of a change or the detail of a record. */

import { LatestRequest } from "./api.js";
import { element } from "./dom.js";
import { loadErrorMessage } from "./text.js";

// Same width as in styles.css, where the panel starts to cover the list.
const coversList = window.matchMedia("(max-width: 75rem)");

export class Panel {
  #request = new LatestRequest();
  #opener = null;

  constructor(view) {
    this.view = view;
    this.panel = view.querySelector(".panel");
    this.title = this.panel.querySelector("h2");
    this.detail = this.panel.querySelector("[data-detail]");
    this.contents = this.panel.querySelectorAll("[data-content]");

    this.panel.querySelector('[data-action="close"]').addEventListener("click", () => this.close());
    this.panel.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        this.close();
      }
    });
    coversList.addEventListener("change", () => this.updateBackground());
  }

  /** Only the visible panel can be used when it covers the rest of the page. */
  updateBackground() {
    const covered = coversList.matches && !this.panel.hidden;
    this.view.querySelector(".list-area").inert = covered;
    if (!this.view.hidden) {
      for (const id of ["navigation", "user"]) {
        document.getElementById(id).inert = covered;
      }
    }
  }

  #open(content, title, opener) {
    this.#request.cancel();
    this.#opener = opener ?? this.#opener;
    this.title.textContent = title;
    for (const item of this.contents) {
      item.hidden = item.dataset.content !== content;
    }
    this.panel.hidden = false;
    // Messages are at the top, and the previous content could have been scrolled.
    for (const body of this.panel.querySelectorAll(".panel-body")) {
      body.scrollTop = 0;
    }
    this.updateBackground();
    this.title.focus();
  }

  openForm(title, opener) {
    this.#open("form", title, opener);
  }

  /** Whether that content is what the user sees in the panel. */
  isShowing(content) {
    return !this.panel.hidden && !this.panel.querySelector(`[data-content="${content}"]`).hidden;
  }

  openConfirmation(title) {
    this.#open("confirmation", title);
  }

  openDetail(title, ...content) {
    this.#open("detail", title);
    this.detail.replaceChildren(...content);
  }

  /** Load a record and show it, unless something else is opened first. */
  async loadDetail({ title, opener, load, show, notFoundMessage }) {
    this.#open("detail", title, opener);
    this.detail.replaceChildren(element("p", { role: "status", text: "Cargando…" }));
    const signal = this.#request.start();
    try {
      const record = await load(signal);
      if (!signal.aborted) {
        this.detail.replaceChildren(show(record));
      }
    } catch (error) {
      if (!signal.aborted) {
        const text = loadErrorMessage(error, notFoundMessage);
        this.detail.replaceChildren(
          element("p", { className: "notice notice-error", role: "alert", text }),
        );
      }
    }
  }

  close() {
    this.#request.cancel();
    this.panel.hidden = true;
    this.updateBackground();
    // The list may have been refreshed, so the button that opened the panel may not exist.
    const target = this.#opener?.isConnected ? this.#opener : this.view.querySelector("h1");
    this.#opener = null;
    target.focus();
  }
}
