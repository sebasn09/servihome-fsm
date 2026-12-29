/**
 * Accounts view.
 *
 * The actions only depend on the account that is shown. The API decides which accounts each user can
 * see, and checks every change again. Hiding an action here is never a protection.
 */

import {
  changeAccountRole,
  changeAccountState,
  createTechnician,
  getAccount,
  listAccounts,
  LatestRequest,
} from "./api.js";
import { badge, description, detailButton, element, row } from "./dom.js";
import { RequestForm } from "./form.js";
import { RecordList } from "./list.js";
import { Panel } from "./panel.js";
import {
  accountChangeErrorMessage,
  formatDateTime,
  isUnknownResult,
  label,
  REVIEW_FAILED,
  ROLES,
  technicianErrorMessage,
  verificationErrorMessage,
} from "./text.js";

const TECHNICIAN = "field_technician";
const OTHER_ROLE = {
  administrator: "administrative_operator",
  administrative_operator: "administrator",
};
// The order matters: a password that is set before the reactivation does not work after it.
const PASSWORD_AFTER_REACTIVATING =
  "Después de reactivar la cuenta, solicite al responsable técnico del sistema que establezca una " +
  "nueva contraseña. La contraseña anterior ya no funcionará.";
const PASSWORD_NEEDED =
  "Solicite ahora al responsable técnico del sistema que establezca una nueva contraseña. " +
  "La contraseña anterior ya no funciona.";

/** @param {{username: string}} user User of the session. Usernames are unique, and never change. */
export function createUsersView(user) {
  const view = document.getElementById("users-view");
  const newButton = view.querySelector('[data-action="new"]');
  const confirmationContent = view.querySelector("[data-confirmation]");
  const cancelButton = view.querySelector('[data-action="cancel-change"]');
  const verifyButton = view.querySelector('[data-action="verify"]');
  const verification = new LatestRequest();
  const formCancelButton = view.querySelector('[data-action="cancel"]');
  const reviewButton = view.querySelector('[data-action="review"]');
  const unconfirmed = view.querySelector("[data-unconfirmed]");
  const nameControl = document.getElementById("technician-name");
  const panel = new Panel(view);
  // Change that is being confirmed or sent.
  let change;

  const list = new RecordList(view, {
    load: listAccounts,
    createRow: (account) =>
      row([
        ["N.º", String(account.id)],
        ["Nombre", nameCell(account)],
        ["Usuario", usernameCell(account)],
        ["Rol", label(ROLES, account.role)],
        ["Estado", stateBadge(account)],
      ]),
    emptyMessage: () => "Todavía no hay técnicos registrados.",
  });

  const form = new RequestForm(view.querySelector('[data-content="form"]'), {
    send: sendTechnician,
    errorMessage: technicianErrorMessage,
    onSaved(account) {
      showResult(account, `El técnico se registró con el número de usuario ${account.id}.`);
    },
    onFailed(error) {
      setReviewNeeded(isUnknownResult(error));
      openForm();
      list.refresh();
    },
  });

  const confirmation = new RequestForm(view.querySelector('[data-content="confirmation"]'), {
    send: () => change.send(),
    errorMessage: accountChangeErrorMessage,
    onSaved(account) {
      showResult(account, change.result, change.nextStep);
    },
    onFailed(error) {
      setVerificationNeeded(isUnknownResult(error));
      panel.openConfirmation(change.title);
      list.refresh();
    },
  });

  function isOwn(account) {
    return account.username === user.username;
  }

  function stateBadge(account) {
    return account.is_active ? badge("active", "Activo") : badge("inactive", "Inactivo");
  }

  function nameCell(account) {
    const button = detailButton(account.name, (opener) => openAccount(account, opener));
    // Names can be repeated, so the number identifies each button for assistive technologies.
    button.setAttribute("aria-label", `${account.name}, N.º ${account.id}`);
    return isOwn(account) ? element("span", {}, button, " (su cuenta)") : button;
  }

  /** A username that does not fit is divided after a separator, instead of inside a word. */
  function usernameCell(account) {
    if (!account.username) {
      return "No tiene";
    }
    const parts = account.username.split(/(?<=[._-])(?=[^._-])/);
    return element("span", {}, ...parts.flatMap((part) => [part, element("wbr")]).slice(0, -1));
  }

  function identity(account) {
    return [
      ["Número de usuario", String(account.id)],
      ["Nombre", account.name],
      ["Usuario", account.username ?? "No tiene"],
      ["Rol", label(ROLES, account.role)],
      ["Estado", stateBadge(account)],
    ];
  }

  function accountDetail(account) {
    const data = description([
      ...identity(account),
      ["Fecha de registro", formatDateTime(account.created_at)],
      ["Última actualización", formatDateTime(account.updated_at)],
    ]);
    if (isOwn(account)) {
      const text = "Esta es su cuenta. Solo otro administrador puede cambiar su estado o su rol.";
      return element("div", {}, data, element("p", { className: "field-message", text }));
    }
    const buttons = availableChanges(account).map((item) => {
      const button = element("button", { type: "button", className: "button", text: item.action });
      button.addEventListener("click", () => confirmChange(item));
      return button;
    });
    return element("div", {}, data, element("div", { className: "detail-actions" }, ...buttons));
  }

  function availableChanges(account) {
    const changes = [stateChange(account)];
    if (Object.hasOwn(OTHER_ROLE, account.role)) {
      changes.push(roleChange(account, OTHER_ROLE[account.role]));
    }
    return changes;
  }

  function confirmChange(selected) {
    // While a change is being sent, its confirmation is shown again instead of the new one.
    if (!confirmation.pending) {
      change = selected;
      confirmation.reset();
      confirmation.setSubmitLabel(change.action, change.pendingLabel);
      confirmation.submitButton.classList.toggle("button-danger", Boolean(change.danger));
      setVerificationNeeded(false);
      // The consequences go first, so a very long name cannot hide them.
      confirmationContent.replaceChildren(
        ...change.effects.map((text) => element("p", { className: "effect", text })),
        description(identity(change.account)),
      );
    }
    panel.openConfirmation(change.title);
  }

  /** While the result of a change is unknown, the only action is to verify the account. */
  function setVerificationNeeded(needed) {
    verification.cancel();
    setVerifying(false);
    verifyButton.hidden = !needed;
    confirmation.submitButton.hidden = needed;
    cancelButton.hidden = needed;
  }

  function setVerifying(verifying) {
    setWorking(verifyButton, verifying, verifying ? "Verificando…" : "Verificar estado");
  }

  /**
   * While it is unknown whether a technician was registered, the form keeps the name but cannot be sent.
   * It is only unlocked when the user reviews the list, and then decides to register again.
   */
  function setReviewNeeded(needed) {
    unconfirmed.hidden = true;
    reviewButton.hidden = !needed;
    form.submitButton.hidden = needed;
    formCancelButton.hidden = needed;
    nameControl.readOnly = needed;
  }

  /** Load the list again and ask for a decision. A repeated name proves nothing, so it is not compared. */
  async function reviewList() {
    if (isWorking(reviewButton)) {
      return;
    }
    setWorking(reviewButton, true, "Actualizando…");
    const loaded = await list.refresh();
    setWorking(reviewButton, false, "Revisar lista");
    // The user could have opened something else. The form is still locked.
    if (!panel.isShowing("form")) {
      return;
    }
    if (!loaded) {
      form.error.textContent = REVIEW_FAILED;
      form.error.scrollIntoView({ block: "nearest" });
      return;
    }
    panel.close();
    unconfirmed.querySelector("[data-unconfirmed-text]").textContent =
      `La lista está actualizada. Compruebe si aparece el registro de «${nameControl.value.trim()}».`;
    unconfirmed.hidden = false;
    unconfirmed.focus();
  }

  /** Read the account, without sending the change again. */
  async function verifyChange() {
    if (isWorking(verifyButton)) {
      return;
    }
    const signal = verification.start();
    confirmation.error.hidden = true;
    setVerifying(true);
    let account;
    try {
      account = await getAccount(change.account.id, signal);
    } catch (error) {
      if (!signal.aborted) {
        setVerifying(false);
        confirmation.error.textContent = verificationErrorMessage(error);
        confirmation.error.hidden = false;
        confirmation.error.scrollIntoView({ block: "nearest" });
      }
      return;
    }
    if (signal.aborted) {
      return;
    }
    setVerifying(false);
    // The user could have opened something else. It already shows its current data.
    if (!panel.isShowing("confirmation")) {
      return;
    }
    if (change.isApplied(account)) {
      showResult(account, "Verificación terminada: el cambio está guardado.", change.nextStep);
    } else {
      const text = "Verificación terminada: el cambio no está guardado. Puede intentarlo de nuevo.";
      showResult(account, text);
    }
  }

  function showResult(account, text, nextStep) {
    const content = [element("p", { text })];
    if (nextStep) {
      content.push(element("p", { text: nextStep }));
    }
    const notice = element("div", { className: "notice", role: "status" }, ...content);
    panel.openDetail(account.name, notice, accountDetail(account));
    list.refresh();
  }

  function openAccount(account, opener) {
    panel.loadDetail({
      title: account.name,
      opener,
      load: (signal) => getAccount(account.id, signal),
      show: accountDetail,
      notFoundMessage: "Esta cuenta ya no está disponible.",
    });
  }

  function openForm() {
    panel.openForm("Nuevo técnico", newButton);
  }

  newButton.addEventListener("click", openForm);
  formCancelButton.addEventListener("click", () => {
    form.reset();
    panel.close();
  });
  reviewButton.addEventListener("click", reviewList);
  view.querySelector('[data-action="register-again"]').addEventListener("click", () => {
    setReviewNeeded(false);
    form.clearErrors();
    openForm();
  });
  view.querySelector('[data-action="discard"]').addEventListener("click", () => {
    setReviewNeeded(false);
    form.reset();
    view.querySelector("h1").focus();
  });
  // The account is loaded again, because it could have changed.
  cancelButton.addEventListener("click", () => openAccount(change.account));
  verifyButton.addEventListener("click", verifyChange);

  return { view, panel, refresh: () => list.refresh() };
}

/** A button that is working keeps the focus, so it is not disabled. */
function setWorking(button, working, text) {
  button.setAttribute("aria-disabled", String(working));
  button.textContent = text;
}

function isWorking(button) {
  return button.getAttribute("aria-disabled") === "true";
}

/** The API does not say which field is not valid, but there is only one. */
async function sendTechnician(values) {
  try {
    return await createTechnician(values);
  } catch (error) {
    if (error.status === 422) {
      error.fields = [{ field: "name", type: "invalid" }];
    }
    throw error;
  }
}

function stateChange(account) {
  const isTechnician = account.role === TECHNICIAN;
  if (account.is_active) {
    return {
      account,
      title: "¿Desactivar esta cuenta?",
      action: "Desactivar cuenta",
      pendingLabel: "Desactivando…",
      effects: isTechnician
        ? ["La cuenta quedará inactiva. Sus órdenes de servicio y su historial no cambiarán."]
        : [
            "Se cerrarán las sesiones abiertas de esta persona, y no podrá iniciar sesión.",
            "Su contraseña dejará de funcionar. Si después reactiva la cuenta, necesitará una nueva.",
          ],
      danger: true,
      result: "La cuenta se desactivó correctamente.",
      isApplied: (current) => !current.is_active,
      send: () => changeAccountState(account.id, false),
    };
  }
  return {
    account,
    title: "¿Reactivar esta cuenta?",
    action: "Reactivar cuenta",
    pendingLabel: "Reactivando…",
    effects: isTechnician
      ? ["La cuenta volverá a estar activa. Los técnicos todavía no pueden iniciar sesión."]
      : ["La cuenta volverá a estar activa.", PASSWORD_AFTER_REACTIVATING],
    result: "La cuenta se reactivó correctamente.",
    isApplied: (current) => current.is_active,
    nextStep: isTechnician ? undefined : PASSWORD_NEEDED,
    send: () => changeAccountState(account.id, true),
  };
}

function roleChange(account, role) {
  const name = ROLES[role].toLowerCase();
  return {
    account,
    title: `¿Cambiar el rol a ${name}?`,
    action: `Cambiar a ${name}`,
    pendingLabel: "Cambiando…",
    effects: [
      role === "administrator"
        ? "Esta persona podrá administrar todas las cuentas, incluidas las de otros administradores."
        : "Esta persona ya no podrá administrar las cuentas de administradores y operadores, solo las de técnicos.",
      account.is_active
        ? "Se cerrarán sus sesiones abiertas. Podrá volver a iniciar sesión con su contraseña actual."
        : "La cuenta seguirá inactiva.",
    ],
    result: "El rol se cambió correctamente.",
    isApplied: (current) => current.role === role,
    send: () => changeAccountRole(account.id, role),
  };
}
