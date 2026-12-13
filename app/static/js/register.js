const registerForm = document.getElementById("register-form");

// Hide the form and tell the student to check their email.
function showCheckEmailMessage(email) {
  registerForm.hidden = true;
  document.getElementById("success-text").textContent =
    "Account created! We sent a link to " +
    email +
    ". Click it to verify your email, then log in.";
  document.getElementById("success").hidden = false;
}

// Send the form to the API. If it works, ask the student to check their email.
async function onRegisterSubmit(event) {
  event.preventDefault();
  hideError();

  const username = document.getElementById("username").value;
  const email = document.getElementById("email").value;
  const password = document.getElementById("password").value;

  try {
    const user = await api("/auth/register", {
      method: "POST",
      body: { username: username, email: email, password: password },
    });
    showCheckEmailMessage(user.email);
  } catch (error) {
    showError(error.message);
  }
}

registerForm.addEventListener("submit", onRegisterSubmit);
