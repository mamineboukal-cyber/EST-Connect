// Ask the API who is logged in.
// Returns the user ({id, username}), or null if nobody is logged in.
async function getCurrentUser() {
  try {
    return await api("/auth/me");
  } catch (error) {
    if (error.status === 401) {
      return null;
    }
    throw error;
  }
}

// Create a link element with some text.
function makeLink(text, href) {
  const link = document.createElement("a");
  link.textContent = text;
  link.href = href;
  return link;
}

// Log out, then go back to the home page.
async function logOut() {
  await api("/auth/logout", { method: "POST" });
  window.location.href = "index.html";
}

// Fill the right side of the nav bar, depending on who is logged in.
async function loadNav() {
  const navLinks = document.getElementById("nav-links");
  const user = await getCurrentUser();

  if (user === null) {
    navLinks.append(makeLink("Register", "register.html"));
    navLinks.append(makeLink("Log in", "login.html"));
    return;
  }

  const name = document.createElement("span");
  name.className = "nav-user";
  name.textContent = user.username;

  const logoutButton = document.createElement("button");
  logoutButton.textContent = "Log out";
  logoutButton.addEventListener("click", logOut);

  navLinks.append(name);
  navLinks.append(makeLink("New post", "form.html"));
  navLinks.append(logoutButton);
}

loadNav();
