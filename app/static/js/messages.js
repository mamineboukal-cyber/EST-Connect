// The messages page: conversation list on the left, open chat on the right.
// There are no websockets: every 5 seconds we ask the server for news.

// How often we ask for news (in milliseconds).
const POLL_INTERVAL = 5000;

// Username of the person whose chat is open (null = no chat open).
let currentUsername = null;

// The messages of the open chat, by id. A Map makes it easy to add a
// message we already have without showing it twice.
let chatMessages = new Map();
let hasOlder = false;

// ---------- Conversation list ----------

// Build one line of the conversation list (a link that opens the chat).
function makeConversationItem(conversation) {
  const item = document.createElement("li");

  const link = document.createElement("a");
  link.className = "conversation";
  if (conversation.username === currentUsername) {
    link.classList.add("active");
  }
  link.href = "messages.html?with=" + encodeURIComponent(conversation.username);
  link.addEventListener("click", (event) => {
    // Open the chat without reloading the page.
    event.preventDefault();
    openChat(conversation.username);
  });

  const name = document.createElement("span");
  name.className = "conversation-name";
  name.textContent = conversation.display_name || conversation.username;
  link.append(makeAvatar(conversation.avatar_url), name);

  if (conversation.unread_count > 0) {
    const badge = document.createElement("span");
    badge.className = "unread-badge";
    badge.textContent = conversation.unread_count;
    link.append(badge);
  }

  const preview = document.createElement("p");
  preview.className = "conversation-preview";
  preview.textContent = conversation.last_message;

  const time = document.createElement("p");
  time.className = "meta";
  time.textContent = formatDate(conversation.last_message_at);

  link.append(preview, time);
  item.append(link);
  return item;
}

// Load the conversation list and show it.
async function loadConversations() {
  const conversations = await api("/messages/conversations");
  const list = document.getElementById("conversation-list");
  list.replaceChildren();
  for (const conversation of conversations) {
    list.append(makeConversationItem(conversation));
  }
  document.getElementById("no-conversations").hidden = conversations.length > 0;
}

// Ask the server how many messages are unread and update the nav badge.
async function refreshBadge() {
  const data = await api("/messages/unread-count");
  updateMessagesBadge(data.count);
}

// ---------- Open chat ----------

// Build one message bubble: the text (textContent only) and its time.
function makeMessageItem(message) {
  const box = document.createElement("div");
  box.className = "chat-message";
  if (message.mine) {
    box.classList.add("mine");
  }

  const text = document.createElement("p");
  text.textContent = message.body;

  const time = document.createElement("p");
  time.className = "meta";
  time.textContent = formatDate(message.created_at);

  box.append(text, time);
  return box;
}

// Draw all the messages of the chat, oldest first.
// If scrollToEnd is false we keep the reading position (older messages added).
function showMessages(scrollToEnd) {
  const container = document.getElementById("chat-messages");
  const oldHeight = container.scrollHeight;
  const oldTop = container.scrollTop;

  // ids grow with time, so sorting by id sorts by time.
  const ids = Array.from(chatMessages.keys()).sort((a, b) => a - b);
  container.replaceChildren();
  for (const id of ids) {
    container.append(makeMessageItem(chatMessages.get(id)));
  }

  if (scrollToEnd) {
    container.scrollTop = container.scrollHeight;
  } else {
    // Older messages were added on top: keep what the user was reading.
    container.scrollTop = oldTop + (container.scrollHeight - oldHeight);
  }
  document.getElementById("older-button").hidden = !hasOlder;
}

// Put messages in chatMessages. Returns true if at least one is new.
function addMessages(messages) {
  let foundNew = false;
  for (const message of messages) {
    if (!chatMessages.has(message.id)) {
      chatMessages.set(message.id, message);
      foundNew = true;
    }
  }
  return foundNew;
}

// True if the chat is scrolled to (almost) the bottom.
function isNearBottom() {
  const container = document.getElementById("chat-messages");
  return container.scrollHeight - container.scrollTop - container.clientHeight < 60;
}

// Open the chat with a user: load the latest messages and show them.
async function openChat(username) {
  hideError();
  try {
    const chat = await api("/messages/with/" + encodeURIComponent(username));
    currentUsername = chat.username;
    chatMessages = new Map();
    addMessages(chat.messages);
    hasOlder = chat.has_more;

    document.getElementById("chat-name").textContent =
      chat.display_name || chat.username;
    document.getElementById("chat-avatar").src = chat.avatar_url || DEFAULT_AVATAR;
    document.getElementById("no-chat").hidden = true;
    document.getElementById("chat").hidden = false;
    showMessages(true);
    document.getElementById("chat-input").focus();

    // The server marked the messages as read: refresh the list and the badge.
    await loadConversations();
    await refreshBadge();
  } catch (error) {
    showError(error.message);
  }
}

// Click on "Load older messages": messages before the oldest one we have.
async function loadOlder() {
  hideError();
  const oldestId = Math.min(...chatMessages.keys());
  try {
    const chat = await api(
      "/messages/with/" + encodeURIComponent(currentUsername) + "?before_id=" + oldestId
    );
    addMessages(chat.messages);
    hasOlder = chat.has_more;
    showMessages(false);
  } catch (error) {
    showError(error.message);
  }
}

// Send the message typed in the form.
async function sendMessage(event) {
  event.preventDefault();
  hideError();
  const input = document.getElementById("chat-input");
  const body = input.value.trim();
  if (body === "" || currentUsername === null) {
    return;
  }
  try {
    const message = await api(
      "/messages/with/" + encodeURIComponent(currentUsername),
      { method: "POST", body: { body: body } }
    );
    input.value = "";
    addMessages([message]);
    showMessages(true);
    await loadConversations();
  } catch (error) {
    showError(error.message);
  }
}

// ---------- Polling ----------

// Ask the server for news: the conversation list, and the newest messages
// of the open chat.
async function poll() {
  // Do nothing while the tab is hidden: nobody is looking.
  if (document.hidden) {
    return;
  }
  try {
    if (currentUsername !== null) {
      const wasAtBottom = isNearBottom();
      const askedUsername = currentUsername;
      const chat = await api("/messages/with/" + encodeURIComponent(askedUsername));
      // The user may have opened another chat while we waited.
      if (askedUsername === currentUsername && addMessages(chat.messages)) {
        showMessages(wasAtBottom);
      }
    }
    await loadConversations();
    await refreshBadge();
  } catch (error) {
    // A failed poll is not worth an error message: we try again in 5 seconds.
  }
}

// ---------- Start ----------

async function start() {
  const user = await getCurrentUser();
  if (user === null) {
    window.location.href = "login.html";
    return;
  }

  document.getElementById("chat-form").addEventListener("submit", sendMessage);
  document.getElementById("older-button").addEventListener("click", loadOlder);

  const wanted = new URLSearchParams(window.location.search).get("with");
  try {
    await loadConversations();
  } catch (error) {
    showError(error.message);
  }
  if (wanted !== null) {
    await openChat(wanted);
  }

  setInterval(poll, POLL_INTERVAL);
  // When the user comes back to the tab, update at once.
  document.addEventListener("visibilitychange", poll);
}

start();
