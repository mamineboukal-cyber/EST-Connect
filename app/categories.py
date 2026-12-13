from fastapi import APIRouter

router = APIRouter(prefix="/api/categories", tags=["categories"])

# The categories of a post.
# This is the ONLY place to change: add, remove or rename a line here.
# "code" is stored in the database; "name" is what the students read.
CATEGORIES = [
    {"code": "announcements", "name": "Announcements"},
    {"code": "internships", "name": "Internships & jobs"},
    {"code": "projects", "name": "Projects"},
    {"code": "resources", "name": "Study resources"},
    {"code": "questions", "name": "Questions"},
    {"code": "campus", "name": "Campus life"},
]


# True if code is one of the categories above (for example "projects").
def is_valid_category(code):
    for category in CATEGORIES:
        if category["code"] == code:
            return True
    return False


# The readable name of a category code ("questions" -> "Questions").
# An unknown code (an old row, for example) is shown as it is.
def category_name(code):
    for category in CATEGORIES:
        if category["code"] == code:
            return category["name"]
    return code


# The list of categories, used to fill the chips and the dropdowns.
@router.get("")
def list_categories():
    return CATEGORIES
