/** Entry point: with a session, creates the views and shows the one in the address of the page. */

import { createCustomersView } from "./customers.js";
import { createOrdersView } from "./orders.js";
import { startSession } from "./session.js";

function showData() {
  const orders = createOrdersView();
  const customers = createCustomersView({ onCustomerCreated: orders.refreshCustomers });
  const views = { customers, orders };
  const links = [...document.querySelectorAll("#navigation a")];

  function showCurrentView() {
    const current = links.find((link) => link.hash === location.hash) ?? links.at(-1);
    for (const link of links) {
      views[link.dataset.view].view.hidden = link !== current;
      if (link === current) {
        link.setAttribute("aria-current", "page");
      } else {
        link.removeAttribute("aria-current");
      }
    }
    const selected = views[current.dataset.view];
    selected.panel.updateBackground();
    selected.refresh();
  }

  window.addEventListener("hashchange", showCurrentView);
  showCurrentView();
}

startSession(showData);
