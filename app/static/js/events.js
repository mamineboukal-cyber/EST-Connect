// The events page: upcoming or past events, one page at a time.
// The chosen period and page are in the URL (events.html?when=past&page=2).

// The two tabs.
const PERIODS = [
  { code: "upcoming", label: "Upcoming" },
  { code: "past", label: "Past" },
];

// The period chosen in the URL. Anything except "past" means upcoming.
function currentPeriod() {
  const when = new URLSearchParams(window.location.search).get("when");
  if (when === "past") {
    return "past";
  }
  return "upcoming";
}

// The page number from the URL (?page=2). Default is 1.
function getPage() {
  const page = parseInt(new URLSearchParams(window.location.search).get("page"), 10);
  if (isNaN(page) || page < 1) {
    return 1;
  }
  return page;
}

// The address of this page with a given period and page.
function eventsUrl(when, page) {
  return "events.html?when=" + when + "&page=" + page;
}

// Build the Upcoming / Past tabs, and highlight the current one.
function showTabs() {
  const box = document.getElementById("event-tabs");
  const current = currentPeriod();
  for (const period of PERIODS) {
    const tab = document.createElement("a");
    tab.className = "sort-tab";
    tab.textContent = period.label;
    tab.href = eventsUrl(period.code, 1);
    if (period.code === current) {
      tab.classList.add("active");
    }
    box.append(tab);
  }
}

// Build one card for one event (textContent only for user text).
function makeEventCard(event) {
  const card = document.createElement("article");
  card.className = "card";

  const title = document.createElement("h2");
  const titleLink = document.createElement("a");
  titleLink.href = "event.html?id=" + event.id;
  titleLink.textContent = event.title;
  title.append(titleLink);

  const meta = document.createElement("p");
  meta.className = "meta";
  meta.textContent = "by " + event.creator + " · " + formatDate(event.starts_at);

  const going = document.createElement("p");
  going.className = "meta event-count";
  going.textContent = event.going_count + " going";

  card.append(title, meta);

  // The location is optional: do not show an empty line.
  if (event.location !== "") {
    const location = document.createElement("p");
    location.className = "event-location";
    location.textContent = event.location;
    card.append(location);
  }

  card.append(going);
  return card;
}

// Show the "Newer" and "Older" links when there is such a page.
function showPager(page, hasNext) {
  const newerLink = document.getElementById("newer");
  const olderLink = document.getElementById("older");
  const when = currentPeriod();

  if (page > 1) {
    newerLink.href = eventsUrl(when, page - 1);
    newerLink.hidden = false;
  }
  if (hasNext) {
    olderLink.href = eventsUrl(when, page + 1);
    olderLink.hidden = false;
  }
}

// Load one page of events from the API and show them.
async function loadEvents() {
  const page = getPage();
  const list = document.getElementById("event-list");
  try {
    const data = await api("/events?when=" + currentPeriod() + "&page=" + page);
    list.replaceChildren();
    if (data.events.length === 0) {
      document.getElementById("empty").hidden = false;
    }
    for (const event of data.events) {
      list.append(makeEventCard(event));
    }
    showPager(page, data.has_next);
  } catch (error) {
    showError(error.message);
  }
}

// Only logged-in users may create an event.
async function showNewEventLink() {
  const user = await getCurrentUser();
  if (user !== null) {
    document.getElementById("new-event").hidden = false;
  }
}

showTabs();
loadEvents();
showNewEventLink();
