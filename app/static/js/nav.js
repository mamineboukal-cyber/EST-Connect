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

// The address of a user's profile page.
// encodeURIComponent makes any username safe inside a URL.
function profileUrl(username) {
  return "profile.html?username=" + encodeURIComponent(username);
}

// A link to a user's profile, showing their username.
function makeProfileLink(username) {
  return makeLink(username, profileUrl(username));
}

// Log out, then go back to the home page.
async function logOut() {
  await api("/auth/logout", { method: "POST" });
  window.location.href = "index.html";
}

// Ask the API to send the verification email again, and show the answer.
async function resendVerification(noticeText) {
  try {
    const data = await api("/auth/resend-verification", { method: "POST" });
    noticeText.textContent = data.message;
  } catch (error) {
    noticeText.textContent = error.message;
  }
}

// Show a notice under the nav bar when the user's email is not verified.
function showVerifyNotice() {
  const notice = document.createElement("div");
  notice.className = "notice";

  const noticeText = document.createElement("span");
  noticeText.textContent =
    "Your email is not verified yet: you can read, but not post, comment or like.";

  const resendButton = document.createElement("button");
  resendButton.textContent = "Resend verification email";
  resendButton.addEventListener("click", function () {
    resendVerification(noticeText);
  });

  notice.append(noticeText, resendButton);
  document.querySelector(".nav").after(notice);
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

  const name = makeProfileLink(user.username);
  name.className = "nav-user";

  const logoutButton = document.createElement("button");
  logoutButton.textContent = "Log out";
  logoutButton.addEventListener("click", logOut);

  navLinks.append(name);
  navLinks.append(makeLink("New post", "form.html"));
  navLinks.append(logoutButton);

  if (!user.email_verified) {
    showVerifyNotice();
  }
}

loadNav();
