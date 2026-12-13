// One event page. The id comes from the URL: event.html?id=3
const eventId = new URLSearchParams(window.location.search).get("id");

// Filled in by start(): the logged-in user (or null) and the event.
let currentUser = null;
let currentEvent = null;

// Put the event into the page (textContent only, never innerHTML).
function showEvent(event) {
  document.getElementById("event-title").textContent = event.title;
  document.title = event.title + " · EST Connect";

  const meta = document.getElementById("event-meta");
  meta.replaceChildren();
  meta.append("by ", makeProfileLink(event.creator));
  meta.append(" · " + formatDate(event.starts_at));

  if (event.location !== "") {
    document.getElementById("event-location").textContent = event.location;
  }
  if (event.description !== "") {
    document.getElementById("event-description").textContent = event.description;
  }
  document.getElementById("event").hidden = false;
}

// Show the number of people going, and the "I'm going" button.
function showRsvp() {
  let text = currentEvent.going_count + " going";
  if (currentEvent.going_by_me) {
    text += " (you are going)";
  }
  document.getElementById("event-going").textContent = text;

  // A visitor can see the count but needs to log in to answer.
  if (currentUser === null) {
    document.getElementById("rsvp-hint").hidden = false;
    return;
  }

  const button = document.getElementById("rsvp-button");
  if (currentEvent.going_by_me) {
    button.textContent = "Cancel my RSVP";
  } else {
    button.textContent = "I'm going";
  }
  button.hidden = false;
}

// Say I am going, or cancel my RSVP if I was already going.
async function onRsvpClick() {
  let method = "POST";
  if (currentEvent.going_by_me) {
    method = "DELETE";
  }
  try {
    const data = await api("/events/" + eventId + "/rsvp", { method: method });
    currentEvent.going_count = data.going_count;
    currentEvent.going_by_me = data.going_by_me;
    showRsvp();
  } catch (error) {
    showError(error.message);
  }
}

// Show the Edit link and the Delete button, only to the creator.
// (The API checks this again: hiding buttons is not security.)
function showOwnerActions() {
  if (currentUser === null || currentUser.id !== currentEvent.creator_id) {
    return;
  }
  document.getElementById("edit-link").href = "event-form.html?id=" + eventId;
  document.getElementById("owner-actions").hidden = false;
}

// Ask for confirmation, delete the event, then go back to the list.
async function onDeleteClick() {
  if (!confirm("Delete this event?")) {
    return;
  }
  try {
    await api("/events/" + eventId, { method: "DELETE" });
    window.location.href = "events.html";
  } catch (error) {
    showError(error.message);
  }
}

// Load the user and the event, then show everything.
async function start() {
  if (eventId === null) {
    showError("Event not found");
    return;
  }
  try {
    currentUser = await getCurrentUser();
    currentEvent = await api("/events/" + eventId);
  } catch (error) {
    if (error.status === 404 || error.status === 422) {
      showError("Event not found");
    } else {
      showError(error.message);
    }
    return;
  }

  showEvent(currentEvent);
  showRsvp();
  showOwnerActions();
}

document.getElementById("rsvp-button").addEventListener("click", onRsvpClick);
document.getElementById("delete-event").addEventListener("click", onDeleteClick);

start();
