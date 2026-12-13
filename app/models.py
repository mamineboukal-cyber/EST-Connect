from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RegisterIn(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8)

    # Emails are not case sensitive: we always store them in lowercase,
    # without spaces at both ends.
    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.strip().lower()


class LoginIn(BaseModel):
    username: str
    password: str


# The logged-in user as the API sends it (never the password hash).
# email is None for old accounts created before emails were required.
class UserOut(BaseModel):
    id: int
    username: str
    email: str | None
    email_verified: bool


# Data the browser sends to create or edit a post.
# str_strip_whitespace removes spaces at both ends BEFORE the length checks,
# so a title made only of spaces is refused.
class PostIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=120)
    body: str = Field(min_length=1)


# A post as the API sends it back to the browser.
class PostOut(BaseModel):
    id: int
    title: str
    body: str
    created_at: datetime
    author_id: int
    author: str
    like_count: int
    liked_by_me: bool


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
