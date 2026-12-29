/** List of records, with its loading, empty and error states. */

import { LatestRequest } from "./api.js";
import { loadErrorMessage } from "./text.js";

export class RecordList {
  #request = new LatestRequest();

  /**
   * @param {HTMLElement} view Section that contains the list.
   * @param {object} options
   * @param {(signal: AbortSignal) => Promise<object[]>} options.load
   * @param {(record: object) => HTMLElement} options.createRow
   * @param {() => string} options.emptyMessage
   */
  constructor(view, { load, createRow, emptyMessage }) {
    this.load = load;
    this.createRow = createRow;
    this.emptyMessage = emptyMessage;
    this.table = view.querySelector("table");
    this.message = view.querySelector("[data-list-message]");
    this.error = view.querySelector("[data-list-error]");
    this.errorText = view.querySelector("[data-list-error-text]");
    view.querySelector('[data-action="retry"]').addEventListener("click", () => this.refresh());
  }

  /** @returns {Promise<boolean>} Whether this request loaded the list. */
  async refresh() {
    const signal = this.#request.start();
    this.error.hidden = true;
    this.message.textContent = "Cargando…";
    this.table.setAttribute("aria-busy", "true");

    try {
      const records = await this.load(signal);
      if (signal.aborted) {
        return false;
      }
      this.table.tBodies[0].replaceChildren(...records.map(this.createRow));
      this.table.hidden = records.length === 0;
      this.message.textContent = records.length === 0 ? this.emptyMessage() : "";
    } catch (error) {
      if (signal.aborted) {
        return false;
      }
      this.table.hidden = true;
      this.message.textContent = "";
      this.errorText.textContent = loadErrorMessage(error, "No se encontró la información.");
      this.error.hidden = false;
    }
    this.table.removeAttribute("aria-busy");
    return this.error.hidden;
  }
}
