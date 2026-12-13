// Follow / Message buttons, follower counts and the followers / following
// lists of profile.html. profile.js calls showSocial(profile) after it has
// loaded the profile. Loaded before profile.js (and after api.js, nav.js).

// How the follow button looks: "Follow" or "Unfollow".
function setFollowButton(button, followedByMe) {
  if (followedByMe) {
    button.textContent = "Unfollow";
    button.classList.add("is-following");
  } else {
    button.textContent = "Follow";
    button.classList.remove("is-following");
  }
}

// Write the two counters (they are buttons that open the lists).
function setFollowCounts(followerCount, followingCount) {
  document.getElementById("followers-button").textContent =
    followerCount + " follower(s)";
  document.getElementById("following-button").textContent =
    followingCount + " following";
}

// The follower counter changes when I follow or unfollow: we keep the
// numbers here so we can rewrite both counters.
let followerCount = 0;
let followingCount = 0;

// Click on Follow / Unfollow: call the API, then update button and counter.
async function toggleFollow(button, username) {
  hideError();
  const following = button.classList.contains("is-following");
  const method = following ? "DELETE" : "POST";
  button.disabled = true;
  try {
    const data = await api("/users/" + encodeURIComponent(username) + "/follow", {
      method: method,
    });
    followerCount = data.follower_count;
    setFollowButton(button, data.followed_by_me);
    setFollowCounts(followerCount, followingCount);
  } catch (error) {
    showError(error.message);
  }
  button.disabled = false;
}

// Build one line of a user list: avatar, name (link to the profile), username.
function makeUserItem(person) {
  const item = document.createElement("li");
  item.append(makeAvatar(person.avatar_url));

  const link = makeLink(person.display_name || person.username, profileUrl(person.username));
  item.append(link);

  const details = document.createElement("span");
  details.className = "meta";
  let text = " @" + person.username;
  if (person.programme) {
    text += " · " + person.programme;
  }
  details.textContent = text;
  item.append(details);
  return item;
}

// Which list is open ("followers" or "following") and which page we loaded.
let openList = null;
let openListPage = 1;

// Load one page of the open list and add it to the page.
async function loadUserListPage() {
  const path =
    "/users/" + encodeURIComponent(profileUsername) + "/" + openList + "?page=" + openListPage;
  const data = await api(path);
  const list = document.getElementById("user-list");
  for (const person of data.users) {
    list.append(makeUserItem(person));
  }
  if (openListPage === 1 && data.users.length === 0) {
    list.append(makeEmptyItem());
  }
  document.getElementById("user-list-more").hidden = !data.has_next;
}

// The line shown when a list is empty.
function makeEmptyItem() {
  const item = document.createElement("li");
  item.className = "meta";
  item.textContent = "Nobody yet.";
  return item;
}

// Click on a counter: show the matching list (click again to hide it).
async function showUserList(kind) {
  hideError();
  const box = document.getElementById("user-list-box");
  if (openList === kind) {
    openList = null;
    box.hidden = true;
    return;
  }
  openList = kind;
  openListPage = 1;
  document.getElementById("user-list-title").textContent =
    kind === "followers" ? "Followers" : "Following";
  document.getElementById("user-list").replaceChildren();
  box.hidden = false;
  try {
    await loadUserListPage();
  } catch (error) {
    showError(error.message);
  }
}

// Click on "Load more": the next page of the open list.
async function loadMoreUsers() {
  openListPage += 1;
  try {
    await loadUserListPage();
  } catch (error) {
    showError(error.message);
  }
}

// Show the follow information of this profile. profile comes from
// GET /api/users/{username}.
async function showSocial(profile) {
  followerCount = profile.follower_count;
  followingCount = profile.following_count;
  setFollowCounts(followerCount, followingCount);
  document.getElementById("follow-counts").hidden = false;

  document
    .getElementById("followers-button")
    .addEventListener("click", () => showUserList("followers"));
  document
    .getElementById("following-button")
    .addEventListener("click", () => showUserList("following"));
  document
    .getElementById("user-list-more")
    .addEventListener("click", loadMoreUsers);

  // Follow and Message buttons: only for a logged-in visitor, and not on
  // my own profile.
  const user = await getCurrentUser();
  if (user === null || user.username === profile.username) {
    return;
  }
  const followButton = document.getElementById("follow-button");
  setFollowButton(followButton, profile.followed_by_me);
  followButton.addEventListener("click", () =>
    toggleFollow(followButton, profile.username)
  );
  document.getElementById("message-link").href =
    "messages.html?with=" + encodeURIComponent(profile.username);
  document.getElementById("profile-actions").hidden = false;
}
