/** Requests to the REST API of the same application. Nothing is retried automatically. */

export class ApiError extends Error {
  /**
   * @param {number | null} status HTTP status, or null if there was no readable response.
   * @param {{field: string, type: string}[]} fields Fields rejected by the API.
   * @param {number | null} retryAfter Seconds to wait before another attempt.
   */
  constructor(status, fields = [], retryAfter = null) {
    super(`API error: ${status ?? "no response"}`);
    this.status = status;
    this.fields = fields;
    this.retryAfter = retryAfter;
  }
}

const SESSION_TIMEOUT = 10_000;

const dataAccess = new AbortController();
let onSessionEnd = () => {};

/** Cancel the requests for data, and prevent new ones, until the page is loaded again. */
export function stopDataRequests() {
  dataAccess.abort();
}

/** @param {() => void} callback Called when a request for data is rejected without a session. */
export function whenSessionEnds(callback) {
  onSessionEnd = callback;
}

/**
 * Request for data, which needs a session. If the session ends, the result never arrives, so nothing
 * that was waiting for it can continue.
 */
async function request(path, options = {}) {
  const never = new Promise(() => {});
  const signals = [dataAccess.signal, options.signal].filter(Boolean);
  let data;
  try {
    data = await send(path, { ...options, signal: AbortSignal.any(signals) });
  } catch (error) {
    if (dataAccess.signal.aborted) {
      return never;
    }
    if (error.status === 401) {
      onSessionEnd();
      return never;
    }
    throw error;
  }
  return dataAccess.signal.aborted ? never : data;
}

async function send(path, options) {
  let response;
  let data;
  try {
    response = await fetch(path, { cache: "no-store", ...options });
    data = response.status === 204 ? null : await response.json();
  } catch (error) {
    if (options.signal?.aborted) {
      throw error;
    }
    throw new ApiError(response && !response.ok ? response.status : null);
  }
  if (!response.ok) {
    const retryAfter = Number(response.headers.get("Retry-After")) || null;
    throw new ApiError(response.status, rejectedFields(data), retryAfter);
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

function json(body, method = "POST") {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

function post(path, body) {
  return request(path, json(body));
}

export function getSession() {
  return send("/auth/session", { signal: AbortSignal.timeout(SESSION_TIMEOUT) });
}

export function signIn(credentials) {
  return send("/auth/login", {
    ...json(credentials),
    signal: AbortSignal.timeout(SESSION_TIMEOUT),
  });
}

export function signOut() {
  return send("/auth/logout", { method: "POST", signal: AbortSignal.timeout(SESSION_TIMEOUT) });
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

export function listAccounts(signal) {
  return request("/users", { signal });
}

export function getAccount(id, signal) {
  return request(`/users/${encodeURIComponent(id)}`, { signal });
}

export function createTechnician(technician) {
  return post("/users", technician);
}

export function changeAccountState(id, isActive) {
  return request(`/users/${encodeURIComponent(id)}/state`, json({ is_active: isActive }, "PUT"));
}

export function changeAccountRole(id, role) {
  return request(`/users/${encodeURIComponent(id)}/role`, json({ role }, "PUT"));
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
