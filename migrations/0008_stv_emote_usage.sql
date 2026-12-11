/* ---------------------------------------------------------------------------------------------------------------------
7TV emote usage for `!7tv stats` and `!7tv unused`: how many chat messages used each emote of a channel's attached
emote set, per UTC day. A message counts once per emote, however many times it repeats it. Nothing about who sent it.
Keyed by the emote's ID, not its alias, so renames keep the history.
--------------------------------------------------------------------------------------------------------------------- */

CREATE TABLE IF NOT EXISTS irenesbot.stv_emote_usage (
    broadcaster_id TEXT NOT NULL REFERENCES irenesbot.stv_users (broadcaster_id) ON DELETE CASCADE,
    emote_id TEXT NOT NULL,
    day DATE NOT NULL,
    uses INTEGER NOT NULL,
    PRIMARY KEY (broadcaster_id, emote_id, day)
);
