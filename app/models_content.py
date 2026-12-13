from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Models for the content features: polls and events.
# The fields added to PostIn / PostOut stay in models.py, because that is
# where those two models live.


# How many options a poll can have.
MIN_POLL_OPTIONS = 2
MAX_POLL_OPTIONS = 5


# One option of a poll, as the API sends it, with its number of votes.
class PollOptionOut(BaseModel):
    id: int
    text: str
    votes: int


# The poll of a post. my_vote is the id of the option I voted for (or None).
class PollOut(BaseModel):
    options: list[PollOptionOut]
    total_votes: int
    my_vote: int | None


# Data the browser sends to vote: the id of the chosen option.
class PollVoteIn(BaseModel):
    option_id: int


# Data the browser sends to create or edit an event.
# str_strip_whitespace removes spaces at both ends before the length checks.
class EventIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    location: str = Field(default="", max_length=120)
    starts_at: datetime

    # A date sent without a timezone ("2026-12-20T18:00") is taken as UTC.
    # The event form sends a complete ISO date, but a manual API call may not.
    @field_validator("starts_at")
    @classmethod
    def add_timezone(cls, value):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


# An event as the API sends it back to the browser.
class EventOut(BaseModel):
    id: int
    creator_id: int
    creator: str
    title: str
    description: str
    location: str
    starts_at: datetime
    created_at: datetime
    going_count: int
    going_by_me: bool


# One page of events, with "is there another page?".
class EventListOut(BaseModel):
    events: list[EventOut]
    has_next: bool
