import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query

from .auth import get_current_user, require_user
from .db import get_db
from .models_content import EventIn, EventListOut, EventOut

router = APIRouter(prefix="/api/events", tags=["events"])
logger = logging.getLogger(__name__)

# Number of events shown on one page of events.html.
PAGE_SIZE = 10


# Return the id of the user, or None for a visitor who is not logged in.
def user_id_or_none(user):
    if user is None:
        return None
    return user["id"]


# The ONE query that reads events, used for the list AND for one event.
# "(upcoming)s" is None when we load a single event: then the date filter
# lets every event through. For the list it is True (future events) or
# False (finished events).
# "{order}" is replaced by one of the ORDER BY texts below, never by
# something the visitor typed, so it is safe.
EVENTS_QUERY = """
    SELECT e.id, e.creator_id, e.title, e.description, e.location,
           e.starts_at, e.created_at,
           u.username AS creator,
           (SELECT COUNT(*)
            FROM event_rsvps r
            WHERE r.event_id = e.id) AS going_count,
           EXISTS (
               SELECT 1 FROM event_rsvps r
               WHERE r.event_id = e.id AND r.user_id = %(me)s
           ) AS going_by_me
    FROM events e
    JOIN users u ON u.id = e.creator_id
    WHERE (%(event_id)s::integer IS NULL OR e.id = %(event_id)s)
      AND (%(upcoming)s::boolean IS NULL
           OR (%(upcoming)s::boolean AND e.starts_at >= now())
           OR (NOT %(upcoming)s::boolean AND e.starts_at < now()))
    ORDER BY {order}
    LIMIT %(limit)s OFFSET %(offset)s
"""


# Upcoming events: the soonest first. Past events: the most recent first.
EVENT_ORDERS = {
    "upcoming": "e.starts_at ASC, e.id ASC",
    "past": "e.starts_at DESC, e.id DESC",
}

# The two values of ?when=.
EVENT_PERIODS = ("upcoming", "past")


# Run EVENTS_QUERY. "when" is "upcoming", "past", or None for one event.
def fetch_events(conn, user, when=None, event_id=None, limit=1, offset=0):
    upcoming = None
    if when is not None:
        upcoming = when == "upcoming"
    order = EVENT_ORDERS.get(when, "e.starts_at ASC, e.id ASC")
    params = {
        "me": user_id_or_none(user),
        "event_id": event_id,
        "upcoming": upcoming,
        "limit": limit,
        "offset": offset,
    }
    query = EVENTS_QUERY.format(order=order)
    return conn.execute(query, params).fetchall()


# Load one event with its creator and its RSVP counts.
# Raise 404 if the event does not exist. Used by almost every route below.
def load_event(conn, event_id, user):
    events = fetch_events(conn, user, event_id=event_id)
    if len(events) == 0:
        raise HTTPException(status_code=404, detail="Event not found.")
    return events[0]


# Check that the logged-in user created this event. Raise 403 if not.
def check_creator(event, user):
    if event["creator_id"] != user["id"]:
        raise HTTPException(
            status_code=403, detail="You can only change your own events."
        )


# List events, paginated. ?when=upcoming (default) or ?when=past.
# We ask for one extra event: if it comes back, there is a next page.
@router.get("", response_model=EventListOut)
def list_events(
    when: str = Query(default="upcoming", max_length=10),
    page: int = Query(default=1, ge=1),
    user=Depends(get_current_user),
    conn=Depends(get_db),
):
    # An empty "?when=" means upcoming; any other value must be one of the two.
    if when == "":
        when = "upcoming"
    if when not in EVENT_PERIODS:
        raise HTTPException(status_code=422, detail="Unknown event period.")
    rows = fetch_events(
        conn,
        user,
        when=when,
        limit=PAGE_SIZE + 1,
        offset=(page - 1) * PAGE_SIZE,
    )
    has_next = len(rows) > PAGE_SIZE
    return {"events": rows[:PAGE_SIZE], "has_next": has_next}


# Show one event (no login needed).
@router.get("/{event_id}", response_model=EventOut)
def get_event(event_id: int, user=Depends(get_current_user), conn=Depends(get_db)):
    return load_event(conn, event_id, user)


# Create an event for the logged-in user.
# A NEW event must be in the future: a past date is refused with 422.
@router.post("", status_code=201, response_model=EventOut)
def create_event(data: EventIn, user=Depends(require_user), conn=Depends(get_db)):
    if data.starts_at <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=422, detail="The event date must be in the future."
        )
    row = conn.execute(
        "INSERT INTO events (creator_id, title, description, location, starts_at) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (user["id"], data.title, data.description, data.location, data.starts_at),
    ).fetchone()
    conn.commit()
    logger.info("Event %s created by user %s", row["id"], user["id"])
    return load_event(conn, row["id"], user)


# Edit an event. Only its creator may do it.
# An old event stays editable (for example to fix its description).
@router.put("/{event_id}", response_model=EventOut)
def update_event(
    event_id: int,
    data: EventIn,
    user=Depends(require_user),
    conn=Depends(get_db),
):
    event = load_event(conn, event_id, user)
    check_creator(event, user)
    conn.execute(
        "UPDATE events SET title = %s, description = %s, location = %s, "
        "starts_at = %s WHERE id = %s",
        (data.title, data.description, data.location, data.starts_at, event_id),
    )
    conn.commit()
    return load_event(conn, event_id, user)


# Delete an event. Only its creator may do it.
# Its RSVPs are deleted too (ON DELETE CASCADE in schema_content.sql).
@router.delete("/{event_id}", status_code=204)
def delete_event(event_id: int, user=Depends(require_user), conn=Depends(get_db)):
    event = load_event(conn, event_id, user)
    check_creator(event, user)
    conn.execute("DELETE FROM events WHERE id = %s", (event_id,))
    conn.commit()
    logger.info("Event %s deleted by user %s", event_id, user["id"])


# Say that I am going. Going twice is not an error
# ("ON CONFLICT DO NOTHING").
@router.post("/{event_id}/rsvp")
def rsvp(event_id: int, user=Depends(require_user), conn=Depends(get_db)):
    load_event(conn, event_id, user)
    conn.execute(
        "INSERT INTO event_rsvps (user_id, event_id) VALUES (%s, %s) "
        "ON CONFLICT DO NOTHING",
        (user["id"], event_id),
    )
    conn.commit()
    event = load_event(conn, event_id, user)
    return {"going_count": event["going_count"], "going_by_me": event["going_by_me"]}


# Remove my RSVP (nothing happens if I was not going).
@router.delete("/{event_id}/rsvp")
def cancel_rsvp(event_id: int, user=Depends(require_user), conn=Depends(get_db)):
    load_event(conn, event_id, user)
    conn.execute(
        "DELETE FROM event_rsvps WHERE user_id = %s AND event_id = %s",
        (user["id"], event_id),
    )
    conn.commit()
    event = load_event(conn, event_id, user)
    return {"going_count": event["going_count"], "going_by_me": event["going_by_me"]}
