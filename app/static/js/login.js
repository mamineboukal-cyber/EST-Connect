const loginForm = document.getElementById("login-form");

// Send the form to the API. If it works, the server sets the session cookie
// and we go to the home page.
async function onLoginSubmit(event) {
  event.preventDefault();
  hideError();

  const username = document.getElementById("username").value;
  const password = document.getElementById("password").value;

  try {
    await api("/auth/login", {
      method: "POST",
      body: { username: username, password: password },
    });
    window.location.href = "index.html";
  } catch (error) {
    showError(error.message);
  }
}

loginForm.addEventListener("submit", onLoginSubmit);
