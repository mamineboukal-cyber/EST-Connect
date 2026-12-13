// The server sends us back to login.html?error=domain or ?error=google.
// These are the messages for those two cases.
const LOGIN_ERRORS = {
  domain: "This email domain is not accepted. Use your school Google account.",
  google: "Google login failed. Please try again.",
};

// If the URL contains ?error=..., show the matching message.
function showLoginError() {
  const code = new URLSearchParams(window.location.search).get("error");
  if (LOGIN_ERRORS[code]) {
    showError(LOGIN_ERRORS[code]);
  }
}

// Ask the API which email domains are accepted, and show them on the page.
async function showAllowedDomains() {
  try {
    const data = await api("/auth/config");
    document.getElementById("allowed-domains").textContent =
      data.allowed_domains.join(", ");
  } catch (error) {
    // This hint is not essential: the login button still works without it.
    document.getElementById("allowed-domains").textContent = "your school domain";
  }
}

showLoginError();
showAllowedDomains();
