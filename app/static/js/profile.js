// The username comes from the URL: profile.html?username=amine
const profileUsername = new URLSearchParams(window.location.search).get(
  "username"
);

// Put the profile information into the page (textContent only).
async function showProfile(profile) {
  document.getElementById("profile-name").textContent =
    profile.display_name || profile.username;
  document.getElementById("profile-username").textContent =
    "@" + profile.username;
  document.getElementById("profile-avatar").src =
    profile.avatar_url || DEFAULT_AVATAR;

  if (profile.programme) {
    document.getElementById("profile-programme").textContent =
      await programmeName(profile.programme);
  }
  if (profile.bio) {
    document.getElementById("profile-bio").textContent = profile.bio;
  }
  document.getElementById("profile-stats").textContent =
    "Joined " +
    new Date(profile.created_at).toLocaleDateString() +
    " · " +
    profile.post_count +
    " post(s) · " +
    profile.like_count +
    " like(s) received";
  document.getElementById("profile").hidden = false;
}

// Show the "Edit my profile" link only on my own profile.
async function showEditLink(profile) {
  const user = await getCurrentUser();
  if (user !== null && user.username === profile.username) {
    document.getElementById("edit-profile").hidden = false;
  }
}

// Load the posts of this user, one page at a time.
async function loadUserPosts() {
  const page = getPageNumber();
  const apiParams = new URLSearchParams();
  apiParams.set("author", profileUsername);
  apiParams.set("page", page);

  const data = await api("/posts?" + apiParams.toString());
  document.getElementById("posts-heading").hidden = false;
  showPostList(data.posts);
  showPager(page, data.has_next);
}

// Load the profile, then the posts.
async function start() {
  if (profileUsername === null) {
    showError("User not found");
    return;
  }
  try {
    const profile = await api("/users/" + encodeURIComponent(profileUsername));
    document.title = profile.username + " · EST Connect";
    await showProfile(profile);
    await showEditLink(profile);
    await showSocial(profile);
    await loadUserPosts();
  } catch (error) {
    showError(error.message);
  }
}

start();
