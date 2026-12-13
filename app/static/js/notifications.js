// The sentence of a notification, for example: amine liked your post "Exams".
function notificationText(notification) {
  // A follow has no post.
  if (notification.type === "follow") {
    return notification.actor + " started following you";
  }
  let action = "commented on your post";
  if (notification.type === "like") {
    action = "liked your post";
  }
  return notification.actor + " " + action + " “" + notification.post_title + "”";
}

// Build one notification: a link to its post (textContent only).
function makeNotificationItem(notification) {
  const item = document.createElement("li");

  const link = document.createElement("a");
  link.className = "notification";
  if (!notification.is_read) {
    link.classList.add("unread");
  }
  if (notification.type === "follow") {
    // A follow opens the profile of the new follower.
    link.href = profileUrl(notification.actor);
  } else {
    link.href = "post.html?id=" + notification.post_id;
  }

  const text = document.createElement("span");
  text.textContent = notificationText(notification);

  const date = document.createElement("p");
  date.className = "meta";
  date.textContent = formatDate(notification.created_at);

  link.append(text, date);
  item.append(link);
  return item;
}

// Show my notifications, then mark them all as read.
// (They keep their "unread" style on this page, so I can see what is new.)
async function start() {
  const user = await getCurrentUser();
  if (user === null) {
    window.location.href = "login.html";
    return;
  }
  try {
    const notifications = await api("/notifications");
    const list = document.getElementById("notifications");
    if (notifications.length === 0) {
      document.getElementById("empty").hidden = false;
    }
    for (const notification of notifications) {
      list.append(makeNotificationItem(notification));
    }
    await api("/notifications/read", { method: "POST" });
    updateBell(0);
  } catch (error) {
    showError(error.message);
  }
}

start();
