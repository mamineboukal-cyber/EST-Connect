// The post id comes from the URL: post.html?id=3
const postId = new URLSearchParams(window.location.search).get("id");

// Filled in by start(): the logged-in user (or null) and the post.
let currentUser = null;
let currentPost = null;

// ---------- The post ----------

// Put the post's text into the page (textContent only, never innerHTML).
// makePostMeta (cards.js) builds the "by author · programme · date" line.
function showPost(post) {
  document.getElementById("post-title").textContent = post.title;
  document.getElementById("post-badges").replaceWith(makeBadges(post));
  document.getElementById("post-meta").replaceWith(makePostMeta(post));
  document.getElementById("post-body").textContent = post.body;
  if (post.image_url) {
    const image = document.getElementById("post-image");
    image.src = post.image_url;
    image.hidden = false;
  }
  document.getElementById("post-tags").replaceWith(makeTagList(post.tags));
  document.getElementById("post").hidden = false;
}

// Show the like count, and a Like / Unlike button for logged-in users.
function showLikes() {
  document.getElementById("like-count").textContent =
    currentPost.like_count + " like(s)";

  if (currentUser === null) {
    return;
  }
  const likeButton = document.getElementById("like-button");
  if (currentPost.liked_by_me) {
    likeButton.textContent = "Unlike";
  } else {
    likeButton.textContent = "Like";
  }
  likeButton.hidden = false;
}

// Like the post, or remove the like if it is already liked.
async function onLikeClick() {
  let method = "POST";
  if (currentPost.liked_by_me) {
    method = "DELETE";
  }
  try {
    const data = await api("/posts/" + postId + "/like", { method: method });
    currentPost.like_count = data.like_count;
    currentPost.liked_by_me = !currentPost.liked_by_me;
    showLikes();
  } catch (error) {
    showError(error.message);
  }
}

// ---------- Poll ----------

// One option of the poll, as a button with a result bar behind the text.
// The percentage is the share of this option among all the votes.
function makePollButton(option) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "poll-option";
  if (currentPost.poll.my_vote === option.id) {
    button.classList.add("my-vote");
  }

  let percent = 0;
  if (currentPost.poll.total_votes > 0) {
    percent = Math.round((option.votes * 100) / currentPost.poll.total_votes);
  }

  const bar = document.createElement("span");
  bar.className = "poll-bar";
  bar.style.width = percent + "%";

  const label = document.createElement("span");
  label.className = "poll-label";
  label.textContent =
    option.text + " — " + option.votes + " (" + percent + "%)";

  button.append(bar, label);

  // A visitor can read the results but needs to log in to vote.
  if (currentUser !== null) {
    button.addEventListener("click", function () {
      vote(option.id);
    });
  } else {
    button.disabled = true;
  }
  return button;
}

// Draw the poll, or hide the section when the post has no poll.
function showPoll() {
  const box = document.getElementById("poll");
  box.replaceChildren();

  if (currentPost.poll === null) {
    box.hidden = true;
    return;
  }
  box.hidden = false;

  for (const option of currentPost.poll.options) {
    box.append(makePollButton(option));
  }

  const total = document.createElement("p");
  total.className = "meta poll-total";
  total.textContent = currentPost.poll.total_votes + " vote(s)";
  box.append(total);

  if (currentUser === null) {
    const hint = document.createElement("p");
    hint.className = "meta";
    hint.textContent = "Log in to vote.";
    box.append(hint);
  }
}

// Send my vote. The API sends the fresh results back, then we redraw.
// Voting again simply replaces the previous vote.
async function vote(optionId) {
  hideError();
  try {
    currentPost.poll = await api("/posts/" + postId + "/vote", {
      method: "POST",
      body: { option_id: optionId },
    });
    showPoll();
  } catch (error) {
    showError(error.message);
  }
}

// Show the Edit link and the Delete button, only to the author.
// (The API checks this again: hiding buttons is not security.)
function showOwnerActions() {
  if (currentUser === null || currentUser.id !== currentPost.author_id) {
    return;
  }
  document.getElementById("edit-link").href = "form.html?id=" + postId;
  document.getElementById("owner-actions").hidden = false;
}

// Ask for confirmation, delete the post, then go home.
async function onDeletePostClick() {
  if (!confirm("Delete this post?")) {
    return;
  }
  try {
    await api("/posts/" + postId, { method: "DELETE" });
    window.location.href = "index.html";
  } catch (error) {
    showError(error.message);
  }
}

// ---------- Comments ----------

// Build one comment item, with a Delete button for its author.
function makeCommentItem(comment) {
  const item = document.createElement("li");
  item.className = "comment";

  const meta = document.createElement("p");
  meta.className = "meta";
  meta.append(makeProfileLink(comment.author));
  meta.append(" · " + formatDate(comment.created_at));

  const body = document.createElement("p");
  body.className = "post-body";
  body.textContent = comment.body;

  item.append(meta, body);

  if (currentUser !== null && currentUser.id === comment.author_id) {
    const deleteButton = document.createElement("button");
    deleteButton.textContent = "Delete";
    deleteButton.addEventListener("click", function () {
      deleteComment(comment.id);
    });
    item.append(deleteButton);
  }
  return item;
}

// Load the comments from the API and (re)draw the list.
async function loadComments() {
  const list = document.getElementById("comments");
  const comments = await api("/posts/" + postId + "/comments");

  list.replaceChildren();
  if (comments.length === 0) {
    const empty = document.createElement("li");
    empty.className = "meta";
    empty.textContent = "No comments yet.";
    list.append(empty);
  }
  for (const comment of comments) {
    list.append(makeCommentItem(comment));
  }
}

// Ask for confirmation, delete one comment, then redraw the list.
async function deleteComment(commentId) {
  if (!confirm("Delete this comment?")) {
    return;
  }
  try {
    await api("/comments/" + commentId, { method: "DELETE" });
    await loadComments();
  } catch (error) {
    showError(error.message);
  }
}

// Send a new comment, empty the text box, then redraw the list.
async function onCommentSubmit(event) {
  event.preventDefault();
  hideError();
  const bodyInput = document.getElementById("comment-body");
  try {
    await api("/posts/" + postId + "/comments", {
      method: "POST",
      body: { body: bodyInput.value },
    });
    bodyInput.value = "";
    await loadComments();
  } catch (error) {
    showError(error.message);
  }
}

// ---------- Start ----------

// Load the user and the post, then show everything.
async function start() {
  if (postId === null) {
    showError("Post not found");
    return;
  }

  try {
    currentUser = await getCurrentUser();
    currentPost = await api("/posts/" + postId);
  } catch (error) {
    if (error.status === 404 || error.status === 422) {
      showError("Post not found");
    } else {
      showError(error.message);
    }
    return;
  }

  showPost(currentPost);
  showLikes();
  showPoll();
  showOwnerActions();

  document.getElementById("comments-section").hidden = false;
  if (currentUser !== null) {
    document.getElementById("comment-form").hidden = false;
  }
  try {
    await loadComments();
  } catch (error) {
    showError(error.message);
  }
}

document.getElementById("like-button").addEventListener("click", onLikeClick);
document
  .getElementById("delete-post")
  .addEventListener("click", onDeletePostClick);
document
  .getElementById("comment-form")
  .addEventListener("submit", onCommentSubmit);

start();
