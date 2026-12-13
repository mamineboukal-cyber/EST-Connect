// The filters are in the URL (index.html?programme=GI&page=2), so a
// filtered page can be shared as a link.
const urlParams = new URLSearchParams(window.location.search);

// The three ways to sort posts. The codes are the same as in the API.
const SORTS = [
  { code: "latest", label: "Latest" },
  { code: "trending", label: "Trending" },
  { code: "popular", label: "Popular" },
];

// The sort chosen in the URL. Without ?sort= the API uses "latest".
function currentSort() {
  return urlParams.get("sort") || "latest";
}

// The address of index.html with one filter changed (value null removes it).
// Changing a filter goes back to page 1: page 3 of another filter may be
// empty, which would be confusing.
function filterUrl(name, value) {
  const params = new URLSearchParams(window.location.search);
  if (value === null) {
    params.delete(name);
  } else {
    params.set(name, value);
  }
  params.delete("page");
  const query = params.toString();
  if (query === "") {
    return "index.html";
  }
  return "index.html?" + query;
}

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
  document.getElementById("category").value = urlParams.get("category") || "";
  document.getElementById("sort").value = currentSort();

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

// Build one category chip: "All" (code null) or one category.
function makeChip(label, code, active) {
  const chip = document.createElement("a");
  chip.className = "chip";
  chip.textContent = label;
  chip.href = filterUrl("category", code);
  if (active) {
    chip.classList.add("active");
  }
  return chip;
}

// Show one chip per category, plus "All" to remove the category filter.
async function loadCategoryChips() {
  const box = document.getElementById("category-chips");
  try {
    const categories = await api("/categories");
    const current = urlParams.get("category");
    box.append(makeChip("All", null, current === null));
    for (const category of categories) {
      const active = current === category.code;
      box.append(makeChip(category.name, category.code, active));
    }
  } catch (error) {
    showError(error.message);
  }
}

// Show the three sort tabs. The chosen one is highlighted.
function loadSortTabs() {
  const box = document.getElementById("sort-tabs");
  const current = currentSort();
  for (const sort of SORTS) {
    const tab = document.createElement("a");
    tab.className = "sort-tab";
    tab.textContent = sort.label;
    tab.href = filterUrl("sort", sort.code);
    if (sort.code === current) {
      tab.classList.add("active");
    }
    box.append(tab);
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
loadCategoryChips();
loadSortTabs();
loadPopularTags();
loadPosts();
