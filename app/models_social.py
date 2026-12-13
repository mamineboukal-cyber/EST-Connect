from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from .models import ProfileOut


# A public profile with the follow information added.
class SocialProfileOut(ProfileOut):
    follower_count: int
    following_count: int
    followed_by_me: bool


# One person in a followers / following list.
class UserSummaryOut(BaseModel):
    username: str
    display_name: str | None
    programme: str | None
    avatar_url: str | None


# One page of a followers / following list.
class UserListOut(BaseModel):
    users: list[UserSummaryOut]
    has_next: bool


# Data the browser sends to write a message. Spaces at both ends are removed
# BEFORE the length checks, so a message of only spaces is refused.
class MessageIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    body: str = Field(min_length=1, max_length=2000)


# One message of a chat. "mine" is true when I wrote it.
class MessageOut(BaseModel):
    id: int
    body: str
    created_at: datetime
    mine: bool


# One line of the conversation list.
class ConversationOut(BaseModel):
    username: str
    display_name: str | None
    avatar_url: str | None
    last_message: str
    last_message_at: datetime
    unread_count: int


# An open chat: who the other person is, plus the messages.
# has_more is true when older messages exist (use before_id to load them).
class ChatOut(BaseModel):
    username: str
    display_name: str | None
    avatar_url: str | None
    messages: list[MessageOut]
    has_more: bool
