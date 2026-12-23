/**
 * Session of the user: sign-in, sign-out and expiry.
 *
 * Each page load shows the data at most once. When the session ends, the data is removed and the page
 * is loaded again. The token is in a cookie that scripts cannot read. The browser storage only has the
 * two marks below, never credentials or data.
 */

import { getSession, signIn, signOut, stopDataRequests, whenSessionEnds } from "./api.js";
import { RequestForm } from "./form.js";
import { loadErrorMessage, signInErrorMessage } from "./text.js";

// In every tab: signing out was requested, and the server has not confirmed it.
const SIGN_OUT_PENDING = "servihome-sign-out-pending";
// In this tab: name of the message to show after loading the page again.
const NOTICE = "servihome-notice";
// Only one tab can sign in or out at a time. A sign-out waits for a sign-in that is being checked, so it
// also ends the session that the sign-in starts.
const COOKIE_LOCK = "servihome-cookie";
const OTHER_TAB = "La sesión se está cerrando en otra pestaña.";

const NOTICES = {
  ended: "La sesión terminó. Inicie sesión de nuevo para continuar.",
  signedOut: "La sesión se cerró correctamente.",
};

const navigation = document.getElementById("navigation");
const user = document.getElementById("user");
const screen = document.getElementById("session");
const title = document.getElementById("session-title");
const message = document.getElementById("session-message");
const error = document.getElementById("session-error");
const form = document.getElementById("sign-in-form");
const retryButton = document.getElementById("session-retry");
const username = document.getElementById("sign-in-username");
const password = document.getElementById("sign-in-password");

const channel = new BroadcastChannel("servihome-session");
let locked = false;
let endTimer;
let endTime = Infinity;
let checking = false;
let retry;

/** @param {() => void} showData Called once, only if there is an active session. */
export async function startSession(showData) {
  if (isSignOutPending()) {
    showSignOutPending("No se ha confirmado el cierre de la sesión anterior.");
    return;
  }
  let session;
  try {
    session = await getSession();
  } catch (failure) {
    if (locked) {
      return;
    }
    if (failure.status === 401) {
      showSignIn();
    } else {
      showCheckFailed(failure);
    }
    return;
  }
  // Another tab could have signed out while the server was answering.
  if (locked) {
    return;
  }
  if (isSignOutPending()) {
    lockForSignOut();
    return;
  }
  document.getElementById("user-name").textContent = session.user.name;
  screen.hidden = true;
  user.hidden = false;
  navigation.hidden = false;
  waitForEnd(session.expires_in);
  showData();
}

/** Remove the data from the page. It cannot be undone without loading the page again. */
function lock() {
  locked = true;
  clearTimeout(endTimer);
  stopDataRequests();
  for (const view of document.querySelectorAll(".view")) {
    view.remove();
  }
  navigation.hidden = true;
  user.hidden = true;
  document.getElementById("user-name").textContent = "";
  password.value = "";
  showScreen("ServiHome FSM");
}

function isSignOutPending() {
  return localStorage.getItem(SIGN_OUT_PENDING) !== null;
}

/** Another tab is signing out. Only a confirmed sign-out can remove its mark. */
function lockForSignOut() {
  lock();
  showSignOutPending(OTHER_TAB);
}

function restart(notice) {
  lock();
  if (notice) {
    sessionStorage.setItem(NOTICE, notice);
  }
  channel.postMessage("changed");
  location.reload();
}

/* Expiry */

function waitForEnd(seconds) {
  endTime = Date.now() + seconds * 1000;
  clearTimeout(endTimer);
  endTimer = setTimeout(checkSession, seconds * 1000);
}

/** Ask the server, because the activity in this or another tab could have extended the session. */
async function checkSession() {
  if (locked || checking) {
    return;
  }
  checking = true;
  try {
    const session = await getSession();
    if (!locked) {
      waitForEnd(session.expires_in);
    }
  } catch (failure) {
    if (locked) {
      return;
    }
    if (failure.status === 401) {
      restart("ended");
    } else {
      lock();
      showCheckFailed(failure);
    }
  } finally {
    checking = false;
  }
}

/* Screens without data */

function showScreen(heading, { text = "", failure = "", action } = {}) {
  title.textContent = heading;
  message.textContent = text;
  error.textContent = failure;
  error.hidden = !failure;
  form.hidden = true;
  retryButton.hidden = !action;
  retryButton.textContent = action?.label ?? "";
  retry = action?.run;
  screen.hidden = false;
}

function showSignIn() {
  const notice = sessionStorage.getItem(NOTICE);
  sessionStorage.removeItem(NOTICE);
  showScreen("Iniciar sesión", { text: NOTICES[notice] });
  form.hidden = false;
  username.focus();
}

function showCheckFailed(failure) {
  showScreen("No se pudo comprobar la sesión", {
    failure: loadErrorMessage(failure, "No se encontró el servicio de sesiones."),
    action: { label: "Reintentar", run: () => location.reload() },
  });
  title.focus();
}

function showSignOutPending(failure) {
  showScreen("Sesión bloqueada", {
    text: "Los datos están ocultos, pero la sesión podría seguir abierta en el servidor.",
    failure,
    action: { label: "Cerrar sesión", run: endSession },
  });
  title.focus();
}

/* Sign-in and sign-out */

new RequestForm(form, {
  send: (credentials) =>
    navigator.locks.request(COOKIE_LOCK, () => {
      if (isSignOutPending()) {
        throw new Error("Another tab is signing out");
      }
      return signIn(credentials);
    }),
  errorMessage: signInErrorMessage,
  onSaved() {
    if (isSignOutPending()) {
      lockForSignOut();
    } else if (!locked) {
      restart();
    }
  },
  onFailed() {
    if (isSignOutPending()) {
      lockForSignOut();
      return;
    }
    password.value = "";
    password.focus();
  },
});

/** The data is removed before asking the server, so a failure never shows it again. */
async function endSession() {
  localStorage.setItem(SIGN_OUT_PENDING, "true");
  lock();
  showScreen("Cerrando sesión…");
  title.focus();
  channel.postMessage("signing-out");
  try {
    await navigator.locks.request(COOKIE_LOCK, signOut);
  } catch {
    showSignOutPending("No se pudo confirmar el cierre de sesión. Inténtelo de nuevo.");
    return;
  }
  localStorage.removeItem(SIGN_OUT_PENDING);
  restart("signedOut");
}

document.getElementById("sign-out").addEventListener("click", endSession);
retryButton.addEventListener("click", () => retry());
whenSessionEnds(() => restart("ended"));

/* Other tabs, and pages that the browser keeps */

channel.addEventListener("message", ({ data }) => {
  if (data === "signing-out") {
    lockForSignOut();
  } else if (!isSignOutPending()) {
    lock();
    location.reload();
  }
});

// The timer does not advance while the computer is suspended.
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && Date.now() >= endTime) {
    checkSession();
  }
});

// Browsers can keep the whole page to show it again with the back button.
window.addEventListener("pagehide", lock);
window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    location.reload();
  }
});
