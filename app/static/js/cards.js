// Post cards and Newer / Older links, shared by the home and profile pages.

// How many characters of the body we show on a card.
const EXCERPT_LENGTH = 200;

// Read the page number from the URL (?page=2). Default is 1.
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

// The default picture for users without an avatar.
const DEFAULT_AVATAR = "img/avatar.svg";

// Build a round avatar image. url can be null: then we use the default one.
function makeAvatar(url) {
  const image = document.createElement("img");
  image.className = "avatar";
  image.src = url || DEFAULT_AVATAR;
  image.alt = "";
  return image;
}

// Build the "avatar by author · GI · date" line of a post.
// append() with a string adds plain text, so it is safe like textContent.
function makePostMeta(post) {
  const meta = document.createElement("p");
  meta.className = "meta";
  meta.append(makeAvatar(post.author_avatar_url));
  meta.append("by ", makeProfileLink(post.author));
  if (post.author_programme) {
    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = post.author_programme;
    meta.append(" ", badge);
  }
  meta.append(" · " + formatDate(post.created_at));
  return meta;
}

// The address of the home page filtered by one tag.
function tagUrl(tagName) {
  return "index.html?tag=" + encodeURIComponent(tagName);
}

// Small badges for a post: its category and "Poll" when it has a poll.
// They come after the title, so a student sees them before reading.
function makeBadges(post) {
  const line = document.createElement("p");
  line.className = "badge-line";

  const category = document.createElement("span");
  category.className = "badge category-badge";
  category.textContent = post.category_name;
  line.append(category);

  if (post.poll !== null) {
    const poll = document.createElement("span");
    poll.className = "badge poll-badge";
    poll.textContent = "Poll";
    line.append(poll);
  }
  return line;
}

// Build the list of tags of a post: small links that filter by that tag.
function makeTagList(tags) {
  const list = document.createElement("p");
  list.className = "tag-list";
  for (const tagName of tags) {
    const link = document.createElement("a");
    link.className = "tag";
    link.href = tagUrl(tagName);
    link.textContent = "#" + tagName;
    list.append(link);
  }
  return list;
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

  const body = document.createElement("p");
  body.className = "post-body";
  body.textContent = makeExcerpt(post.body);

  const likes = document.createElement("p");
  likes.className = "meta";
  likes.textContent = post.like_count + " like(s)";

  card.append(
    title,
    makeBadges(post),
    makePostMeta(post),
    body,
    makeTagList(post.tags),
    likes
  );
  return card;
}

// The URL of the current page with another page number.
// The other parameters (filters) are kept, so pagination keeps the filters.
function pageUrl(page) {
  const params = new URLSearchParams(window.location.search);
  params.set("page", page);
  return window.location.pathname + "?" + params.toString();
}

// Show the "Newer" and "Older" links when there is such a page.
function showPager(page, hasNext) {
  const newerLink = document.getElementById("newer");
  const olderLink = document.getElementById("older");

  if (page > 1) {
    newerLink.href = pageUrl(page - 1);
    newerLink.hidden = false;
  }
  if (hasNext) {
    olderLink.href = pageUrl(page + 1);
    olderLink.hidden = false;
  }
}

// Show a list of posts in #post-list (or "No posts yet" in #empty).
function showPostList(posts) {
  const postList = document.getElementById("post-list");
  if (posts.length === 0) {
    document.getElementById("empty").hidden = false;
  }
  for (const post of posts) {
    postList.append(makePostCard(post));
  }
}
