// How many characters of the body we show on the home page.
const EXCERPT_LENGTH = 200;

// Read the page number from the URL (index.html?page=2). Default is 1.
function getPageNumber() {
  const params = new URLSearchParams(window.location.search);
  const page = parseInt(params.get("page"), 10);
  if (isNaN(page) || page < 1) {
    return 1;
  }
  return page;
}

// Keep only the start of a long text.
function makeExcerpt(text) {
  if (text.length <= EXCERPT_LENGTH) {
    return text;
  }
  return text.slice(0, EXCERPT_LENGTH) + "...";
}

// Build one card for one post. We only use textContent for user text.
function makePostCard(post) {
  const card = document.createElement("article");
  card.className = "card";

  const title = document.createElement("h2");
  const titleLink = document.createElement("a");
  titleLink.href = "post.html?id=" + post.id;
  titleLink.textContent = post.title;
  title.append(titleLink);

  const meta = document.createElement("p");
  meta.className = "meta";
  meta.textContent = "by " + post.author + " · " + formatDate(post.created_at);

  const body = document.createElement("p");
  body.className = "post-body";
  body.textContent = makeExcerpt(post.body);

  const likes = document.createElement("p");
  likes.className = "meta";
  likes.textContent = post.like_count + " like(s)";

  card.append(title, meta, body, likes);
  return card;
}

// Show the "Newer" and "Older" links when there is such a page.
function showPager(page, hasNext) {
  const newerLink = document.getElementById("newer");
  const olderLink = document.getElementById("older");

  if (page > 1) {
    newerLink.href = "index.html?page=" + (page - 1);
    newerLink.hidden = false;
  }
  if (hasNext) {
    olderLink.href = "index.html?page=" + (page + 1);
    olderLink.hidden = false;
  }
}

// Load one page of posts and show them.
async function loadPosts() {
  const page = getPageNumber();
  const postList = document.getElementById("post-list");

  try {
    const data = await api("/posts?page=" + page);

    if (data.posts.length === 0) {
      document.getElementById("empty").hidden = false;
    }
    for (const post of data.posts) {
      postList.append(makePostCard(post));
    }
    showPager(page, data.has_next);
  } catch (error) {
    showError(error.message);
  }
}

loadPosts();
