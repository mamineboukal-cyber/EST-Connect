// The server sends us back to login.html?error=domain or ?error=google.
// These are the messages for those two cases.
const LOGIN_ERRORS = {
  domain: "This email domain is not accepted. Use your school Google account.",
  google: "Google login failed. Please try again.",
};

// The texts for the two modes. mode=signup changes the wording and the
// link under the card; everything else stays the same.
const MODE_TEXTS = {
  login: {
    pageTitle: "Log in · EST Connect",
    heading: "Log in",
    intro: "Welcome back! Use your Google account.",
    button: "Log in with Google",
    question: "New here?",
    linkText: "Sign up",
    linkHref: "login.html?mode=signup",
  },
  signup: {
    pageTitle: "Sign up · EST Connect",
    heading: "Create your account",
    intro: "Join EST Connect with your school Google account.",
    button: "Sign up with Google",
    question: "Already have an account?",
    linkText: "Log in",
    linkHref: "login.html",
  },
};

// Read ?mode=signup. Any other value means the normal log in mode.
function currentMode() {
  const mode = new URLSearchParams(window.location.search).get("mode");
  if (mode === "signup") {
    return "signup";
  }
  return "login";
}

// Put the texts for the current mode into the page.
function showMode() {
  const texts = MODE_TEXTS[currentMode()];

  document.title = texts.pageTitle;
  document.getElementById("login-title").textContent = texts.heading;
  document.getElementById("login-intro").textContent = texts.intro;
  document.getElementById("google-button").textContent = texts.button;
  document.getElementById("mode-question").textContent = texts.question;

  const modeLink = document.getElementById("mode-link");
  modeLink.textContent = texts.linkText;
  modeLink.href = texts.linkHref;
}

// If the URL contains ?error=..., show the matching message.
function showLoginError() {
  const code = new URLSearchParams(window.location.search).get("error");
  if (LOGIN_ERRORS[code]) {
    showError(LOGIN_ERRORS[code]);
  }
}

// Show the dev login box, but only when the server says it is allowed.
// Each demo user is a normal link: the server logs us in and redirects.
function showDevLogin(config) {
  if (config.dev_login !== true) {
    return;
  }
  const buttons = document.getElementById("dev-buttons");
  for (const username of config.dev_usernames) {
    const link = makeLink(
      username,
      "/api/auth/dev-login?username=" + encodeURIComponent(username)
    );
    link.className = "button";
    buttons.append(link, " ");
  }
  document.getElementById("dev-login").hidden = false;
}

// Ask the API which email domains are accepted, and show them on the page.
async function showAllowedDomains() {
  try {
    const data = await api("/auth/config");
    document.getElementById("allowed-domains").textContent =
      data.allowed_domains.join(", ");
    showDevLogin(data);
  } catch (error) {
    // This hint is not essential: the login button still works without it.
    document.getElementById("allowed-domains").textContent = "your school domain";
  }
}

showMode();
showLoginError();
showAllowedDomains();
