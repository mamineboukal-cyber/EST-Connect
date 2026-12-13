// The filters are in the URL (index.html?programme=GI&page=2), so a
// filtered page can be shared as a link.
const urlParams = new URLSearchParams(window.location.search);

// Load one page of posts (with the filters of the URL) and show them.
async function loadPosts() {
  const page = getPageNumber();

  // Send the same filters to the API, with a clean page number.
  const apiParams = new URLSearchParams(window.location.search);
  apiParams.set("page", page);

  try {
    const data = await api("/posts?" + apiParams.toString());
    showPostList(data.posts);
    showPager(page, data.has_next);
  } catch (error) {
    showError(error.message);
  }
}

// Put the filters of the URL back into the form, so the student sees them.
async function loadFilters() {
  document.getElementById("q").value = urlParams.get("q") || "";

  const tag = urlParams.get("tag");
  if (tag) {
    document.getElementById("tag").value = tag;
    document.getElementById("active-tag-name").textContent = "#" + tag;
    document.getElementById("active-tag").hidden = false;
  }

  const select = document.getElementById("programme");
  try {
    await fillProgrammeSelect(select, urlParams.get("programme"));
  } catch (error) {
    showError(error.message);
  }
}

// Show the most used tags, each one a link with its number of posts.
async function loadPopularTags() {
  const list = document.getElementById("popular-tags");
  try {
    const tags = await api("/tags");
    if (tags.length === 0) {
      list.textContent = "No tags yet.";
    }
    for (const tag of tags) {
      const link = document.createElement("a");
      link.className = "tag";
      link.href = tagUrl(tag.name);
      link.textContent = "#" + tag.name + " (" + tag.count + ")";
      list.append(link);
    }
  } catch (error) {
    showError(error.message);
  }
}

loadFilters();
loadPopularTags();
loadPosts();
