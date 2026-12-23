/** Service orders view. */

import { createOrder, getOrder, LatestRequest, listCustomers, listOrders } from "./api.js";
import { addOptions, badge, description, detailButton, element, row } from "./dom.js";
import { RequestForm } from "./form.js";
import { RecordList } from "./list.js";
import { Panel } from "./panel.js";
import {
  CATEGORIES,
  formatDateTime,
  label,
  loadErrorMessage,
  PRIORITIES,
  saveErrorMessage,
  STATUSES,
} from "./text.js";

export function createOrdersView() {
  const view = document.getElementById("orders-view");
  const newButton = view.querySelector('[data-action="new"]');
  const customerSelect = document.getElementById("order-customer");
  const customerMessage = document.getElementById("order-customer-message");
  const reloadCustomersButton = view.querySelector('[data-action="reload-customers"]');
  const customersRequest = new LatestRequest();
  const panel = new Panel(view);

  addOptions(document.getElementById("order-category"), CATEGORIES);
  addOptions(document.getElementById("order-priority"), PRIORITIES);

  const list = new RecordList(view, {
    load: listOrders,
    createRow: (order) =>
      row([
        ["Orden", detailButton(order.order_number, (button) => openOrder(order, button))],
        ["Cliente", order.customer_name],
        ["Categoría", label(CATEGORIES, order.service_category)],
        ["Prioridad", priorityBadge(order)],
        ["Estado", statusBadge(order)],
      ]),
    emptyMessage: () => "Todavía no hay órdenes de servicio.",
  });

  const form = new RequestForm(view.querySelector('[data-content="form"]'), {
    send: createOrder,
    prepare: (values) => ({ ...values, customer_id: parseId(values.customer_id) }),
    errorMessage: (error) =>
      saveErrorMessage(error, "El cliente seleccionado ya no existe. Seleccione otro."),
    onSaved(order) {
      const notice = element("p", {
        className: "notice",
        role: "status",
        text: `La orden ${order.order_number} se creó correctamente.`,
      });
      panel.openDetail(`Orden ${order.order_number}`, notice, orderDetail(order));
      list.refresh();
    },
    onFailed(error) {
      panel.openForm("Nueva orden", newButton);
      list.refresh();
      if (error.status === 404) {
        loadCustomers();
      }
    },
  });

  function priorityBadge(order) {
    return badge(order.priority, label(PRIORITIES, order.priority));
  }

  function statusBadge(order) {
    return badge(order.status, label(STATUSES, order.status));
  }

  function orderDetail(order) {
    return description([
      ["Número de orden", order.order_number],
      ["Estado", statusBadge(order)],
      ["Prioridad", priorityBadge(order)],
      ["Categoría", label(CATEGORIES, order.service_category)],
      ["Cliente", order.customer_name],
      ["Teléfono", order.contact_phone],
      ["Correo", order.contact_email],
      ["Municipio", order.municipality],
      ["Dirección", order.original_address],
      ["Dirección normalizada", order.normalized_address],
      ["Complemento", order.address_complement],
      ["Descripción", order.description],
      ["Notas adicionales", order.additional_notes],
      ["Fecha de creación", formatDateTime(order.created_at)],
      ["Última actualización", formatDateTime(order.updated_at)],
    ]);
  }

  function openOrder(order, opener) {
    panel.loadDetail({
      title: `Orden ${order.order_number}`,
      opener,
      load: (signal) => getOrder(order.id, signal),
      show: orderDetail,
      notFoundMessage: "Esta orden ya no existe.",
    });
  }

  /** Fill the selector with the registered customers, and keep the current selection. */
  async function loadCustomers() {
    const signal = customersRequest.start();
    customerMessage.textContent = "Cargando clientes…";
    reloadCustomersButton.hidden = true;
    try {
      const customers = await listCustomers("", signal);
      if (signal.aborted) {
        return;
      }
      // Names and phone numbers can be repeated, so the number identifies each customer.
      const options = customers.map((customer) =>
        element("option", {
          value: String(customer.id),
          text: `${customer.name} · ${customer.phone} · N.º ${customer.id}`,
        }),
      );
      const selected = customerSelect.value;
      customerSelect.replaceChildren(customerSelect.options[0], ...options);
      customerSelect.value = options.some((option) => option.value === selected) ? selected : "";
      customerMessage.textContent =
        customers.length === 0 ? "No hay clientes. Registre uno en la sección Clientes." : "";
    } catch (error) {
      if (!signal.aborted) {
        customerMessage.textContent = loadErrorMessage(error, "No se encontraron los clientes.");
        reloadCustomersButton.hidden = false;
      }
    }
  }

  newButton.addEventListener("click", () => {
    panel.openForm("Nueva orden", newButton);
    if (!form.pending) {
      loadCustomers();
    }
  });
  reloadCustomersButton.addEventListener("click", loadCustomers);
  view.querySelector('[data-action="cancel"]').addEventListener("click", () => {
    form.reset();
    panel.close();
  });

  return { view, panel, refresh: () => list.refresh(), refreshCustomers: loadCustomers };
}

/** Convert the selected value to an integer, or null if it is not a valid ID. */
function parseId(value) {
  const id = Number(value);
  return /^\d+$/.test(value) && Number.isSafeInteger(id) ? id : null;
}
