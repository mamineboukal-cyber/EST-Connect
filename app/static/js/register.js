const registerForm = document.getElementById("register-form");

// Send the form to the API. If it works, go to the login page.
async function onRegisterSubmit(event) {
  event.preventDefault();
  hideError();

  const username = document.getElementById("username").value;
  const password = document.getElementById("password").value;

  try {
    await api("/auth/register", {
      method: "POST",
      body: { username: username, password: password },
    });
    window.location.href = "login.html";
  } catch (error) {
    showError(error.message);
  }
}

registerForm.addEventListener("submit", onRegisterSubmit);
