from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .categories import is_valid_category
from .models_content import MAX_POLL_OPTIONS, MIN_POLL_OPTIONS, PollOut
from .programmes import is_valid_programme


# The logged-in user as the API sends it (never the password hash).
# email is None for old accounts created before emails were required.
class UserOut(BaseModel):
    id: int
    username: str
    email: str | None
    email_verified: bool


# Rules for tags: at most 5 per post, 2 to 30 characters,
# only letters, digits and dashes.
MAX_TAGS = 5


# True if every character of the tag is a letter, a digit or a dash.
def has_only_tag_characters(tag):
    for character in tag:
        if not (character.isalnum() or character == "-"):
            return False
    return True


# Data the browser sends to create or edit a post.
# str_strip_whitespace removes spaces at both ends BEFORE the length checks,
# so a title made only of spaces is refused.
class PostIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=120)
    body: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    # Category code, checked against the list in app/categories.py.
    category: str = "campus"
    # Optional poll: 2 to 5 short texts, used only when creating a post.
    # None (or an empty list) means "no poll".
    poll_options: list[str] | None = None

    # The category must be one of the codes in app/categories.py.
    @field_validator("category")
    @classmethod
    def check_category(cls, category):
        if not is_valid_category(category):
            raise ValueError("Unknown category.")
        return category

    # Clean the poll options: no empty one, 2 to 5 options, 80 characters max.
    # An empty form section ([]) means "no poll", so it becomes None.
    @field_validator("poll_options")
    @classmethod
    def check_poll_options(cls, options):
        if options is None:
            return None
        clean_options = []
        for text in options:
            text = text.strip()
            if text != "":
                clean_options.append(text)
        if len(clean_options) == 0:
            return None
        if len(clean_options) < MIN_POLL_OPTIONS:
            raise ValueError("A poll needs 2 to 5 options.")
        if len(clean_options) > MAX_POLL_OPTIONS:
            raise ValueError("A poll needs 2 to 5 options.")
        for text in clean_options:
            if len(text) > 80:
                raise ValueError("Each poll option must have 80 characters max.")
        return clean_options

    # Clean the tags: lowercase, no empty tag, no duplicates, then check
    # the rules above. Returns the clean list.
    @field_validator("tags")
    @classmethod
    def check_tags(cls, tags):
        clean_tags = []
        for tag in tags:
            tag = tag.strip().lower()
            if tag == "" or tag in clean_tags:
                continue
            if len(tag) < 2 or len(tag) > 30:
                raise ValueError("Each tag must have 2 to 30 characters.")
            if not has_only_tag_characters(tag):
                raise ValueError("Tags can only contain letters, digits and dashes.")
            clean_tags.append(tag)
        if len(clean_tags) > MAX_TAGS:
            raise ValueError("A post can have at most 5 tags.")
        return clean_tags


# A post as the API sends it back to the browser.
class PostOut(BaseModel):
    id: int
    title: str
    body: str
    created_at: datetime
    author_id: int
    author: str
    author_programme: str | None
    like_count: int
    liked_by_me: bool
    tags: list[str]
    image_url: str | None
    author_avatar_url: str | None
    # Category code and its readable name ("campus" / "Campus life").
    category: str
    category_name: str
    # The poll of the post, or None when it has no poll.
    poll: PollOut | None


# Data the browser sends to add a comment.
class CommentIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    body: str = Field(min_length=1)


# A comment as the API sends it back to the browser.
class CommentOut(BaseModel):
    id: int
    post_id: int
    body: str
    created_at: datetime
    author_id: int
    author: str


# Data the browser sends to edit my profile. Every field is optional.
class ProfileIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    display_name: str | None = Field(default=None, max_length=60)
    bio: str | None = Field(default=None, max_length=300)
    programme: str | None = None

    # An empty field in the form means "no value": we store NULL.
    @field_validator("display_name", "bio", "programme")
    @classmethod
    def empty_to_none(cls, value):
        if value == "":
            return None
        return value

    # The programme must be one of the list in programmes.py.
    @field_validator("programme")
    @classmethod
    def check_programme(cls, value):
        if value is not None and not is_valid_programme(value):
            raise ValueError("Unknown programme.")
        return value


# A public profile as the API sends it.
class ProfileOut(BaseModel):
    username: str
    display_name: str | None
    bio: str | None
    programme: str | None
    avatar_url: str | None
    created_at: datetime
    post_count: int
    like_count: int


# A notification as the API sends it: "actor liked/commented post_title".
class NotificationOut(BaseModel):
    id: int
    type: str
    post_id: int | None  # None for a "follow" notification
    post_title: str | None
    actor: str
    is_read: bool
    created_at: datetime
