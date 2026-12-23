/** Customers view. */

import { createCustomer, getCustomer, listCustomers } from "./api.js";
import { description, detailButton, element, row } from "./dom.js";
import { RequestForm } from "./form.js";
import { RecordList } from "./list.js";
import { Panel } from "./panel.js";
import { formatDateTime, saveErrorMessage } from "./text.js";

const SEARCH_DELAY = 300;

/** @param {{onCustomerCreated: () => void}} options */
export function createCustomersView({ onCustomerCreated }) {
  const view = document.getElementById("customers-view");
  const searchInput = document.getElementById("customer-search");
  const newButton = view.querySelector('[data-action="new"]');
  const panel = new Panel(view);
  let searchTimer;

  const list = new RecordList(view, {
    load: (signal) => listCustomers(searchInput.value.trim(), signal),
    createRow: (customer) =>
      row([
        ["Nombre", detailButton(customer.name, (button) => openCustomer(customer, button))],
        ["Teléfono", customer.phone],
        ["Correo", customer.email ?? "Sin registrar"],
      ]),
    emptyMessage: () =>
      searchInput.value.trim()
        ? `No hay clientes que coincidan con «${searchInput.value.trim()}».`
        : "Todavía no hay clientes registrados.",
  });

  const form = new RequestForm(view.querySelector('[data-content="form"]'), {
    send: createCustomer,
    errorMessage: (error) => saveErrorMessage(error, "No se encontró el servicio de registro."),
    onSaved(customer) {
      const notice = element("p", {
        className: "notice",
        role: "status",
        text: "El cliente se registró correctamente.",
      });
      panel.openDetail(customer.name, notice, customerDetail(customer));
      // The new customer might not match the current search.
      searchInput.value = "";
      refresh();
      onCustomerCreated();
    },
    onFailed() {
      openForm();
      refresh();
    },
  });

  function refresh() {
    clearTimeout(searchTimer);
    list.refresh();
  }

  function customerDetail(customer) {
    return description([
      ["Número de cliente", String(customer.id)],
      ["Nombre", customer.name],
      ["Teléfono", customer.phone],
      ["Correo", customer.email],
      ["Fecha de registro", formatDateTime(customer.created_at)],
    ]);
  }

  function openCustomer(customer, opener) {
    panel.loadDetail({
      title: customer.name,
      opener,
      load: (signal) => getCustomer(customer.id, signal),
      show: customerDetail,
      notFoundMessage: "Este cliente ya no existe.",
    });
  }

  function openForm() {
    panel.openForm("Nuevo cliente", newButton);
  }

  searchInput.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(refresh, SEARCH_DELAY);
  });
  view.querySelector("[data-search]").addEventListener("submit", (event) => {
    event.preventDefault();
    refresh();
  });
  newButton.addEventListener("click", openForm);
  view.querySelector('[data-action="cancel"]').addEventListener("click", () => {
    form.reset();
    panel.close();
  });

  return { view, panel, refresh };
}
