// If the URL has ?id=N we edit post N, otherwise we create a new post.
// ("let": after a new post is saved, we switch to edit mode, see below.)
let postId = new URLSearchParams(window.location.search).get("id");

// A poll can have at most 5 options (see models_content.py).
const MAX_POLL_OPTIONS = 5;

const titleInput = document.getElementById("title");
const bodyInput = document.getElementById("body");
const tagsInput = document.getElementById("tags");
const categoryInput = document.getElementById("category");
const imageInput = document.getElementById("image");
const removeImageBox = document.getElementById("remove-image");

// Turn "python, exams , ,stage" into ["python", "exams", "stage"].
function readTags() {
  const tags = [];
  for (const part of tagsInput.value.split(",")) {
    const tag = part.trim();
    if (tag !== "") {
      tags.push(tag);
    }
  }
  return tags;
}

// Fill the category dropdown from the API (app/categories.py).
// The HTML already contains "Campus life" as a fallback.
async function loadCategories() {
  try {
    const categories = await api("/categories");
    categoryInput.replaceChildren();
    for (const category of categories) {
      const option = document.createElement("option");
      option.value = category.code;
      option.textContent = category.name;
      categoryInput.append(option);
    }
    categoryInput.value = "campus";
  } catch (error) {
    showError(error.message);
  }
}

// Add one empty input for a poll option (5 maximum).
function addPollOptionInput() {
  const box = document.getElementById("poll-options");
  if (box.children.length >= MAX_POLL_OPTIONS) {
    return;
  }
  const input = document.createElement("input");
  input.className = "poll-option-input";
  input.maxLength = 80;
  input.placeholder = "Option " + (box.children.length + 1);
  box.append(input);
  updateAddOptionButton();
}

// Disable "Add an option" when there are already 5 inputs.
function updateAddOptionButton() {
  const count = document.getElementById("poll-options").children.length;
  document.getElementById("add-option").disabled = count >= MAX_POLL_OPTIONS;
}

// Read the poll inputs. Empty inputs are ignored: the poll is optional.
function readPollOptions() {
  const options = [];
  for (const input of document.querySelectorAll(".poll-option-input")) {
    const text = input.value.trim();
    if (text !== "") {
      options.push(text);
    }
  }
  return options;
}

// Prepare the page: only logged-in users may write.
// In edit mode, load the post and pre-fill the fields (author only).
async function start() {
  const user = await getCurrentUser();
  if (user === null) {
    window.location.href = "login.html";
    return;
  }

  await loadCategories();

  if (postId === null) {
    // A new poll starts with the minimum of two options.
    addPollOptionInput();
    addPollOptionInput();
    return;
  }

  document.getElementById("form-heading").textContent = "Edit post";

  // A poll is only set when the post is created.
  document.getElementById("poll-section").hidden = true;

  try {
    const post = await api("/posts/" + postId);
    if (post.author_id !== user.id) {
      window.location.href = "post.html?id=" + postId;
      return;
    }
    titleInput.value = post.title;
    bodyInput.value = post.body;
    tagsInput.value = post.tags.join(", ");
    categoryInput.value = post.category;
    showCurrentImage(post);
  } catch (error) {
    showError(error.message);
  }
}

// In edit mode, show the current image and the "Remove" checkbox.
function showCurrentImage(post) {
  if (post.image_url === null) {
    return;
  }
  const image = document.getElementById("current-image");
  image.src = post.image_url;
  image.hidden = false;
  document.getElementById("remove-image-label").hidden = false;
}

// After the text is saved: remove the image and/or upload the new one.
async function saveImage(savedPostId) {
  if (removeImageBox.checked) {
    await api("/posts/" + savedPostId + "/image", { method: "DELETE" });
  }
  if (imageInput.files.length > 0) {
    const formData = new FormData();
    formData.append("file", imageInput.files[0]);
    await api("/posts/" + savedPostId + "/image", {
      method: "POST",
      body: formData,
    });
  }
}

// Send the form: POST to create, PUT to edit. Then open the post.
async function onFormSubmit(event) {
  event.preventDefault();
  hideError();

  let method = "POST";
  let path = "/posts";
  if (postId !== null) {
    method = "PUT";
    path = "/posts/" + postId;
  }

  const data = {
    title: titleInput.value,
    body: bodyInput.value,
    tags: readTags(),
    category: categoryInput.value,
  };

  // The poll is only sent when creating a post. Its inputs are optional:
  // an empty list means "no poll" (PostIn turns it into null).
  if (postId === null) {
    data.poll_options = readPollOptions();
  }

  let post;
  try {
    post = await api(path, { method: method, body: data });
  } catch (error) {
    showError(error.message);
    return;
  }

  // The text is saved. If the image is refused, we stay on the page in
  // edit mode, so sending the form again updates this post (no duplicate).
  try {
    await saveImage(post.id);
    window.location.href = "post.html?id=" + post.id;
  } catch (error) {
    postId = String(post.id);
    showError("Your post was saved, but not the image: " + error.message);
  }
}

document.getElementById("post-form").addEventListener("submit", onFormSubmit);
document
  .getElementById("add-option")
  .addEventListener("click", addPollOptionInput);

start();
