/** Spanish texts. The API keeps its own internal values. */

export const CATEGORIES = {
  plumbing: "Plomería",
  electrical: "Electricidad",
  appliance_repair: "Reparación de electrodomésticos",
  general_maintenance: "Mantenimiento general",
  other: "Otro",
};

export const PRIORITIES = {
  low: "Baja",
  normal: "Normal",
  high: "Alta",
  urgent: "Urgente",
};

export const STATUSES = {
  pending: "Pendiente",
};

export const ROLES = {
  administrator: "Administrador",
  administrative_operator: "Operador administrativo",
  field_technician: "Técnico de campo",
};

/** Label of an internal value. A value without a translation is shown as it is. */
export function label(labels, value) {
  return Object.hasOwn(labels, value) ? labels[value] : value;
}

const dateFormat = new Intl.DateTimeFormat("es-CO", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "America/Bogota",
});

export function formatDateTime(value) {
  return dateFormat.format(new Date(value));
}

/** Explain why information could not be loaded. Without permission, the session continues. */
export function loadErrorMessage(error, notFoundMessage) {
  if (error.status === 403) {
    return "No tiene permiso para consultar esta información.";
  }
  if (error.status === 404) {
    return notFoundMessage;
  }
  if (error.status === 422) {
    return "La solicitud no es válida.";
  }
  if (error.status) {
    return unexpectedErrorMessage(error);
  }
  return "No se pudo conectar con el servidor. Compruebe que la aplicación esté en ejecución.";
}

/** Explain why a registration failed. Without a clear response, it could have been saved. */
export function saveErrorMessage(error, notFoundMessage) {
  if (error.status === 403) {
    // The server checks the permission before saving anything.
    return "No tiene permiso para realizar esta acción. No se guardó ningún registro.";
  }
  if (error.status === 404) {
    return notFoundMessage;
  }
  if (error.status === 422) {
    return "Algunos datos no son válidos. Revise el formulario.";
  }
  return `${unknownReason(error)} Revise la lista antes de intentarlo de nuevo, porque el registro pudo haberse guardado.`;
}

const BUSY = "El sistema está ocupado en este momento. No se guardó ningún cambio. Inténtelo de nuevo.";

/** Explain why a technician could not be registered. */
export function technicianErrorMessage(error) {
  if (error.status === 503) {
    return BUSY;
  }
  if (isUnknownResult(error)) {
    return `${unknownReason(error)} El técnico pudo haberse registrado. Seleccione «Revisar lista» para comprobarlo antes de continuar.`;
  }
  return saveErrorMessage(error, "No se encontró el servicio de registro.");
}

/** The list could not be loaded, so it is still unknown whether the technician was registered. */
export const REVIEW_FAILED =
  "No se pudo actualizar la lista. Todavía no se sabe si el técnico se registró. " +
  "Seleccione «Revisar lista» para intentarlo de nuevo.";

/** Whether something could have been saved: an unexpected error, or no response. */
export function isUnknownResult(error) {
  return !error.status || (error.status >= 500 && error.status !== 503);
}

/** Explain why an account was not changed. Without a clear response, it could have changed. */
export function accountChangeErrorMessage(error) {
  switch (error.status) {
    case 403:
      return "No tiene permiso para realizar esta acción. No se guardó ningún cambio.";
    case 404:
      return "Esta cuenta ya no está disponible. No se guardó ningún cambio.";
    case 409:
      return "La situación actual de la cuenta no permite este cambio. No se guardó ningún cambio.";
    case 422:
      return "La solicitud no es válida. No se guardó ningún cambio.";
    case 503:
      return BUSY;
  }
  return `${unknownReason(error)} El cambio pudo haberse guardado. Seleccione «Verificar estado» para consultar la cuenta antes de continuar.`;
}

/** Explain why it is still unknown whether an account changed. */
export function verificationErrorMessage(error) {
  const reason = loadErrorMessage(error, "Esta cuenta ya no está disponible.");
  return `No se pudo verificar la cuenta. ${reason} Todavía no se sabe si el cambio se guardó.`;
}

/** Explain why the user could not sign in, without revealing whether the username exists. */
export function signInErrorMessage(error) {
  if (error.status === 401) {
    return "El usuario o la contraseña no son correctos.";
  }
  if (error.status === 429) {
    const minutes = Math.ceil((error.retryAfter ?? 60) / 60);
    const wait = minutes === 1 ? "1 minuto" : `${minutes} minutos`;
    return `Demasiados intentos. Espere ${wait} antes de intentarlo de nuevo.`;
  }
  return sessionErrorMessage(error);
}

/** Explain why the session could not be checked. It does not depend on permissions. */
export function sessionErrorMessage(error) {
  return error.status === 403
    ? unexpectedErrorMessage(error)
    : loadErrorMessage(error, "No se encontró el servicio de sesiones.");
}

function unknownReason(error) {
  return error.status
    ? unexpectedErrorMessage(error)
    : "No se recibió una respuesta válida del servidor.";
}

function unexpectedErrorMessage(error) {
  return `Ocurrió un error inesperado en el servidor (código ${error.status}).`;
}
