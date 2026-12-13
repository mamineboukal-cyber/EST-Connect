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
  if (options.body !== undefined) {
    fetchOptions.headers["Content-Type"] = "application/json";
    fetchOptions.body = JSON.stringify(options.body);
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

// Turn a FastAPI error answer into one readable sentence.
// "detail" is a string for our own errors (HTTPException), and a list of
// problems for validation errors (422), for example a password too short.
function errorMessage(data, status) {
  if (data === null || data.detail === undefined) {
    return "Something went wrong (error " + status + ").";
  }
  if (typeof data.detail === "string") {
    return data.detail;
  }
  const firstProblem = data.detail[0];
  const fieldName = firstProblem.loc[firstProblem.loc.length - 1];
  return fieldName + ": " + firstProblem.msg;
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
