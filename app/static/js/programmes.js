// The list of programmes (filières), loaded once from the API.
let programmesCache = null;

// Return the list of programmes: [{code: "GI", name: "Génie Informatique"}, ...]
async function getProgrammes() {
  if (programmesCache === null) {
    programmesCache = await api("/programmes");
  }
  return programmesCache;
}

// Add one <option> per programme to a <select>, then select selectedCode.
// The select already contains its first option ("All programmes" or "None").
async function fillProgrammeSelect(select, selectedCode) {
  const programmes = await getProgrammes();
  for (const programme of programmes) {
    const option = document.createElement("option");
    option.value = programme.code;
    option.textContent = programme.code + " – " + programme.name;
    select.append(option);
  }
  select.value = selectedCode || "";
}

// Return the full name of a programme code ("GI" -> "Génie Informatique").
async function programmeName(code) {
  const programmes = await getProgrammes();
  for (const programme of programmes) {
    if (programme.code === code) {
      return programme.name;
    }
  }
  return code;
}
