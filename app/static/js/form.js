// If the URL has ?id=N we edit post N, otherwise we create a new post.
// ("let": after a new post is saved, we switch to edit mode, see below.)
let postId = new URLSearchParams(window.location.search).get("id");

const titleInput = document.getElementById("title");
const bodyInput = document.getElementById("body");
const tagsInput = document.getElementById("tags");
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

  let post;
  try {
    post = await api(path, {
      method: method,
      body: {
        title: titleInput.value,
        body: bodyInput.value,
        tags: readTags(),
      },
    });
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

start();
