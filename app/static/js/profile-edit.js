const displayNameInput = document.getElementById("display-name");
const bioInput = document.getElementById("bio");
const programmeSelect = document.getElementById("programme");

// The logged-in user, filled in by start().
let currentUser = null;

// Only logged-in users can be here. Load my profile and pre-fill the form.
async function start() {
  currentUser = await getCurrentUser();
  if (currentUser === null) {
    window.location.href = "login.html";
    return;
  }
  try {
    const profile = await api(
      "/users/" + encodeURIComponent(currentUser.username)
    );
    displayNameInput.value = profile.display_name || "";
    bioInput.value = profile.bio || "";
    await fillProgrammeSelect(programmeSelect, profile.programme);
  } catch (error) {
    showError(error.message);
  }
}

// Save the profile, then open it.
async function onProfileSubmit(event) {
  event.preventDefault();
  hideError();
  try {
    await api("/users/me", {
      method: "PUT",
      body: {
        display_name: displayNameInput.value,
        bio: bioInput.value,
        programme: programmeSelect.value,
      },
    });
    window.location.href = profileUrl(currentUser.username);
  } catch (error) {
    showError(error.message);
  }
}

document
  .getElementById("profile-form")
  .addEventListener("submit", onProfileSubmit);

start();
