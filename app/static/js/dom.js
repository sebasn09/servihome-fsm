/** Safe DOM construction. Text is never interpreted as HTML. */

export function element(tag, { className, text, ...attributes } = {}, ...children) {
  const node = document.createElement(tag);
  if (className) {
    node.className = className;
  }
  if (text !== undefined) {
    node.textContent = text;
  }
  for (const [name, value] of Object.entries(attributes)) {
    node.setAttribute(name, value);
  }
  node.append(...children);
  return node;
}

export function badge(kind, text) {
  return element("span", { className: `badge badge-${kind}`, text });
}

/** Button that opens the detail of a record. */
export function detailButton(text, onClick) {
  const button = element("button", { className: "open-detail", type: "button", text });
  button.addEventListener("click", () => onClick(button));
  return button;
}

/** Table row. The name of each column is shown next to its value on small screens. */
export function row(cells) {
  const tableCells = cells.map(([columnName, content]) =>
    element("td", { role: "cell", "data-label": columnName }, content),
  );
  return element("tr", { role: "row" }, ...tableCells);
}

/** List of names and values. Empty values are shown as such. */
export function description(entries) {
  const list = element("dl");
  for (const [name, value] of entries) {
    list.append(element("dt", { text: name }), element("dd", {}, value ?? "Sin registrar"));
  }
  return list;
}

export function addOptions(select, labels) {
  for (const [value, text] of Object.entries(labels)) {
    select.append(element("option", { value, text }));
  }
}
