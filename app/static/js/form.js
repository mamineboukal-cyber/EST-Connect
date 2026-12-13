// If the URL has ?id=N we edit post N, otherwise we create a new post.
const postId = new URLSearchParams(window.location.search).get("id");

const titleInput = document.getElementById("title");
const bodyInput = document.getElementById("body");
const tagsInput = document.getElementById("tags");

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

// Prepare the page: only logged-in users may write.
// In edit mode, load the post and pre-fill the fields (author only).
async function start() {
  const user = await getCurrentUser();
  if (user === null) {
    window.location.href = "login.html";
    return;
  }

  if (postId === null) {
    return;
  }

  document.getElementById("form-heading").textContent = "Edit post";
  try {
    const post = await api("/posts/" + postId);
    if (post.author_id !== user.id) {
      window.location.href = "post.html?id=" + postId;
      return;
    }
    titleInput.value = post.title;
    bodyInput.value = post.body;
    tagsInput.value = post.tags.join(", ");
  } catch (error) {
    showError(error.message);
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

  try {
    const post = await api(path, {
      method: method,
      body: {
        title: titleInput.value,
        body: bodyInput.value,
        tags: readTags(),
      },
    });
    window.location.href = "post.html?id=" + post.id;
  } catch (error) {
    showError(error.message);
  }
}

document.getElementById("post-form").addEventListener("submit", onFormSubmit);

start();
