// The CSRF token of our session (see app/csrf.py). We fetch it only once
// per page, the first time we need it.
let csrfToken = null;

// Return the CSRF token, asking the server for it the first time.
async function getCsrfToken() {
  if (csrfToken === null) {
    const response = await fetch("/api/auth/csrf");
    const data = await response.json();
    csrfToken = data.csrf_token;
  }
  return csrfToken;
}

// Send a request to our API and return the JSON answer.
// path is the part after /api, for example "/posts?page=2".
// options can contain: method ("GET", "POST", ...) and body (a JS object).
// Returns null for "204 No Content". Throws an Error (with .status) if the
// server answers with an error code.
async function api(path, options = {}) {
  const fetchOptions = {
    method: options.method || "GET",
    headers: {},
  };
  if (options.body instanceof FormData) {
    // A file upload: the browser writes the right Content-Type itself
    // (multipart/form-data with a "boundary"), so we must not set it.
    fetchOptions.body = options.body;
  } else if (options.body !== undefined) {
    fetchOptions.headers["Content-Type"] = "application/json";
    fetchOptions.body = JSON.stringify(options.body);
  }

  // Requests that change data must carry the CSRF token.
  if (fetchOptions.method !== "GET") {
    fetchOptions.headers["X-CSRF-Token"] = await getCsrfToken();
  }

  const response = await fetch("/api" + path, fetchOptions);
  if (response.status === 204) {
    return null;
  }

  // Error answers from FastAPI are JSON too, but a crash may send plain text.
  let data = null;
  const contentType = response.headers.get("Content-Type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (!response.ok) {
    const error = new Error(errorMessage(data, response.status));
    error.status = response.status;
    throw error;
  }
  return data;
}

// Get the message from an API error answer.
// Every API error has the same shape {"detail": "one sentence"} (see
// app/errors.py). Without JSON (server down, proxy error) we use a default.
function errorMessage(data, status) {
  if (data === null || typeof data.detail !== "string") {
    return "Something went wrong (error " + status + ").";
  }
  return data.detail;
}

// Show a message in the page's error element (<p id="error">).
function showError(message) {
  const errorElement = document.getElementById("error");
  errorElement.textContent = message;
  errorElement.hidden = false;
}

// Hide the page's error element.
function hideError() {
  document.getElementById("error").hidden = true;
}

// Turn a date from the API ("2026-12-13T10:00:00+00:00") into local text.
function formatDate(isoText) {
  return new Date(isoText).toLocaleString();
}
