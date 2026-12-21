"""Constants for TV Messages."""

DOMAIN = "tv_messages"

CONF_TVS = "tvs"
CONF_WEBHOOK_ID = "webhook_id"

ATTR_MESSAGE = "message"
ATTR_TVS = "tvs"

SERVICE_SEND = "send"

CARD_URL = "/tv_messages/tv-messages-card.js"

# media_player states that mean the screen can't show anything.
OFF_STATES = {"off", "standby", "unavailable", "unknown"}
