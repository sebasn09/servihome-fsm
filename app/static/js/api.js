/** Requests to the REST API of the same application. Nothing is retried automatically. */

export class ApiError extends Error {
  /**
   * @param {number | null} status HTTP status, or null if there was no readable response.
   * @param {{field: string, type: string}[]} fields Fields rejected by the API.
   */
  constructor(status, fields = []) {
    super(`API error: ${status ?? "no response"}`);
    this.status = status;
    this.fields = fields;
  }
}

async function request(path, options = {}) {
  let response;
  let data;
  try {
    response = await fetch(path, { cache: "no-store", ...options });
    data = await response.json();
  } catch (error) {
    if (options.signal?.aborted) {
      throw error;
    }
    throw new ApiError(response && !response.ok ? response.status : null);
  }
  if (!response.ok) {
    throw new ApiError(response.status, rejectedFields(data));
  }
  return data;
}

function rejectedFields(data) {
  if (!Array.isArray(data?.detail)) {
    return [];
  }
  return data.detail
    .filter((error) => error.loc?.[0] === "body" && error.loc.length > 1)
    .map((error) => ({ field: String(error.loc[1]), type: String(error.type) }));
}

function post(path, body) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function listCustomers(search, signal) {
  const query = search ? `?${new URLSearchParams({ search })}` : "";
  return request(`/customers${query}`, { signal });
}

export function getCustomer(id, signal) {
  return request(`/customers/${encodeURIComponent(id)}`, { signal });
}

export function createCustomer(customer) {
  return post("/customers", customer);
}

export function listOrders(signal) {
  return request("/orders", { signal });
}

export function getOrder(id, signal) {
  return request(`/orders/${encodeURIComponent(id)}`, { signal });
}

export function createOrder(order) {
  return post("/orders", order);
}

/** Keeps only the last of several requests, so that an old response never replaces a newer one. */
export class LatestRequest {
  #controller = null;

  start() {
    this.cancel();
    this.#controller = new AbortController();
    return this.#controller.signal;
  }

  cancel() {
    this.#controller?.abort();
  }
}
