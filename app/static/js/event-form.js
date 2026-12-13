// Create a new event, or edit one when the URL has ?id=N.
let eventId = new URLSearchParams(window.location.search).get("id");

const titleInput = document.getElementById("title");
const descriptionInput = document.getElementById("description");
const locationInput = document.getElementById("location");
const startsAtInput = document.getElementById("starts-at");

// Add a zero in front of 1 digit numbers (9 -> "09"), for a date input.
function pad(number) {
  if (number < 10) {
    return "0" + number;
  }
  return String(number);
}

// Turn a date from the API into the text a datetime-local input shows,
// in the local time of the user: "2026-12-20T18:30".
function toLocalInputValue(isoText) {
  const date = new Date(isoText);
  return (
    date.getFullYear() +
    "-" +
    pad(date.getMonth() + 1) +
    "-" +
    pad(date.getDate()) +
    "T" +
    pad(date.getHours()) +
    ":" +
    pad(date.getMinutes())
  );
}

// Only logged-in users may create an event.
// In edit mode, load the event and pre-fill the fields (creator only).
async function start() {
  const user = await getCurrentUser();
  if (user === null) {
    window.location.href = "login.html";
    return;
  }

  if (eventId === null) {
    return;
  }

  document.getElementById("form-heading").textContent = "Edit event";
  try {
    const event = await api("/events/" + eventId);
    if (event.creator_id !== user.id) {
      window.location.href = "event.html?id=" + eventId;
      return;
    }
    titleInput.value = event.title;
    descriptionInput.value = event.description;
    locationInput.value = event.location;
    startsAtInput.value = toLocalInputValue(event.starts_at);
  } catch (error) {
    showError(error.message);
  }
}

// Send the form: POST to create, PUT to edit. Then open the event.
async function onFormSubmit(event) {
  event.preventDefault();
  hideError();

  let method = "POST";
  let path = "/events";
  if (eventId !== null) {
    method = "PUT";
    path = "/events/" + eventId;
  }

  // The input gives a local date ("2026-12-20T18:30").
  // toISOString() turns it into UTC ("2026-12-20T17:30:00.000Z"),
  // which is what the API expects.
  const startsAt = new Date(startsAtInput.value).toISOString();

  try {
    const saved = await api(path, {
      method: method,
      body: {
        title: titleInput.value,
        description: descriptionInput.value,
        location: locationInput.value,
        starts_at: startsAt,
      },
    });
    window.location.href = "event.html?id=" + saved.id;
  } catch (error) {
    showError(error.message);
  }
}

document.getElementById("event-form").addEventListener("submit", onFormSubmit);

start();
