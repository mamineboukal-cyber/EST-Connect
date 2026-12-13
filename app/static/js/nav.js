// Ask the API who is logged in.
// Returns the user ({id, username, email, email_verified}), or null.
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

// Show the number of unread notifications on the bell link.
// Also called by notifications.js after it marks them as read.
function updateBell(count) {
  const bell = document.getElementById("nav-bell");
  if (bell === null) {
    return;
  }
  bell.textContent = "🔔 " + count;
  if (count > 0) {
    bell.classList.add("has-unread");
  } else {
    bell.classList.remove("has-unread");
  }
}

// Add the bell link (to notifications.html) and load the unread count.
async function addBell(navLinks) {
  const bell = makeLink("🔔", "notifications.html");
  bell.id = "nav-bell";
  bell.title = "Notifications";
  navLinks.append(bell);
  try {
    const data = await api("/notifications/unread-count");
    updateBell(data.count);
  } catch (error) {
    // Not important enough to show an error: the bell stays without a number.
  }
}

// Show the number of unread messages next to the "Messages" link.
// Also called by messages.js after it reads a chat.
function updateMessagesBadge(count) {
  const badge = document.getElementById("nav-messages-badge");
  if (badge === null) {
    return;
  }
  badge.textContent = count;
  badge.hidden = count === 0;
}

// Add the "Messages" link with its unread badge, and load the count.
async function addMessagesLink(navLinks) {
  const link = makeLink("Messages", "messages.html");
  link.id = "nav-messages";

  const badge = document.createElement("span");
  badge.id = "nav-messages-badge";
  badge.className = "unread-badge";
  badge.hidden = true;
  link.append(badge);
  navLinks.append(link);

  try {
    const data = await api("/messages/unread-count");
    updateMessagesBadge(data.count);
  } catch (error) {
    // Not important enough to show an error: the link stays without a number.
  }
}

// Fill the right side of the nav bar, depending on who is logged in.
async function loadNav() {
  const navLinks = document.getElementById("nav-links");

  // Every visitor (logged in or not) can browse the events page.
  navLinks.append(makeLink("Events", "events.html"));

  const user = await getCurrentUser();

  if (user === null) {
    navLinks.append(makeLink("Log in", "login.html"));

    // Sign up uses the same Google flow; this mode only changes the page text.
    const signupLink = makeLink("Sign up", "login.html?mode=signup");
    signupLink.className = "button nav-signup";
    navLinks.append(signupLink);
    return;
  }

  const name = makeProfileLink(user.username);
  name.className = "nav-user";

  const logoutButton = document.createElement("button");
  logoutButton.textContent = "Log out";
  logoutButton.addEventListener("click", logOut);

  navLinks.append(name);
  navLinks.append(makeLink("New post", "form.html"));
  await addMessagesLink(navLinks);
  await addBell(navLinks);
  navLinks.append(logoutButton);
}

loadNav();
