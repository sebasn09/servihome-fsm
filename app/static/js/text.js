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

/** Explain why information could not be loaded. */
export function loadErrorMessage(error, notFoundMessage) {
  if (error.status === 404) {
    return notFoundMessage;
  }
  if (error.status === 422) {
    return "La solicitud no es válida.";
  }
  if (error.status) {
    return `Ocurrió un error inesperado en el servidor (código ${error.status}).`;
  }
  return "No se pudo conectar con el servidor. Compruebe que la aplicación esté en ejecución.";
}

/** Explain why a registration failed. Without a clear response, it could have been saved. */
export function saveErrorMessage(error, notFoundMessage) {
  if (error.status === 404) {
    return notFoundMessage;
  }
  if (error.status === 422) {
    return "Algunos datos no son válidos. Revise el formulario.";
  }
  const reason = error.status
    ? `Ocurrió un error inesperado en el servidor (código ${error.status}).`
    : "No se recibió una respuesta válida del servidor.";
  return `${reason} Revise la lista antes de intentarlo de nuevo, porque el registro pudo haberse guardado.`;
}
