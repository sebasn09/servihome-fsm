/** Form that sends a request: validation, a single pending request and error messages. */

const REQUIRED = "Este campo es obligatorio.";
const INVALID = "Revise este valor.";
const REQUIRED_ERRORS = new Set(["missing", "string_too_short", "value_error"]);

export class RequestForm {
  #pending = false;

  /**
   * @param {HTMLFormElement} form The names of its controls are the fields of the API.
   * @param {object} options
   * @param {(values: object) => Promise<object>} options.send
   * @param {(record: object) => void} options.onSaved
   * @param {(error: Error) => void} options.onFailed
   * @param {(error: Error) => string} options.errorMessage
   * @param {(values: object) => object} [options.prepare] Converts the values. A value that is not
   *   valid becomes null.
   */
  constructor(form, { send, onSaved, onFailed, errorMessage, prepare = (values) => values }) {
    Object.assign(this, { form, send, onSaved, onFailed, errorMessage, prepare });
    this.fieldset = form.querySelector("fieldset");
    this.controls = [...this.fieldset.elements].filter((control) => control.name);
    this.error = form.querySelector("[data-form-error]");
    this.submitButton = form.querySelector('[type="submit"]');
    this.submitLabel = this.submitButton.textContent;
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      this.submit();
    });
  }

  get pending() {
    return this.#pending;
  }

  /** Change the texts of the button that sends the form. */
  setSubmitLabel(label, pendingLabel) {
    this.submitLabel = label;
    this.submitButton.textContent = label;
    this.submitButton.dataset.pendingLabel = pendingLabel;
  }

  reset() {
    this.form.reset();
    this.clearErrors();
  }

  clearErrors() {
    this.error.hidden = true;
    for (const control of this.controls) {
      control.removeAttribute("aria-invalid");
      document.getElementById(`${control.id}-error`).textContent = "";
    }
  }

  #markInvalid(control, message) {
    control.setAttribute("aria-invalid", "true");
    document.getElementById(`${control.id}-error`).textContent = message;
  }

  /** Show the general message, and go to the first field that needs a correction. */
  #showErrors(message) {
    this.error.textContent = message;
    this.error.hidden = false;
    this.controls.find((control) => control.hasAttribute("aria-invalid"))?.focus();
  }

  /** Values as they were entered, or null if any is not valid. The API decides how to clean them. */
  #read() {
    const values = this.prepare(
      Object.fromEntries(this.controls.map((control) => [control.name, control.value])),
    );
    let valid = true;
    for (const control of this.controls) {
      const empty = control.required && !control.value.trim();
      if (empty || values[control.name] === null) {
        this.#markInvalid(control, empty ? REQUIRED : INVALID);
        valid = false;
      }
    }
    return valid ? values : null;
  }

  #setPending(pending) {
    this.#pending = pending;
    this.fieldset.disabled = pending;
    for (const button of this.form.querySelectorAll("button")) {
      button.disabled = pending;
    }
    this.submitButton.textContent = pending
      ? this.submitButton.dataset.pendingLabel
      : this.submitLabel;
  }

  async submit() {
    // A form whose button is hidden cannot be sent.
    if (this.#pending || this.submitButton.hidden) {
      return;
    }
    this.clearErrors();
    const values = this.#read();
    if (!values) {
      this.#showErrors("Revise los campos marcados.");
      return;
    }

    this.#setPending(true);
    let record;
    try {
      record = await this.send(values);
    } catch (error) {
      this.#setPending(false);
      this.onFailed(error);
      this.#showRejection(error);
      return;
    }
    this.#setPending(false);
    this.reset();
    this.onSaved(record);
  }

  #showRejection(error) {
    for (const { field, type } of error.fields ?? []) {
      const control = this.controls.find((item) => item.name === field);
      if (control) {
        this.#markInvalid(control, REQUIRED_ERRORS.has(type) ? REQUIRED : INVALID);
      }
    }
    this.#showErrors(this.errorMessage(error));
  }
}
