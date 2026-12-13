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

// Fill the programme dropdown and select the programme of the URL.
async function loadFilters() {
  const select = document.getElementById("programme");
  try {
    await fillProgrammeSelect(select, urlParams.get("programme"));
  } catch (error) {
    showError(error.message);
  }
}

loadFilters();
loadPosts();
