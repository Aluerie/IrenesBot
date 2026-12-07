/* ---------------------------------------------------------------------------------------------------------------------
Quotes for `!quote`: funny moments from Irene's streams that moderators save and anybody can replay.
The id is the quote's number in chat ("#12"); numbers of deleted quotes aren't reused.
--------------------------------------------------------------------------------------------------------------------- */

CREATE TABLE IF NOT EXISTS irenesbot.quotes (
    id SERIAL PRIMARY KEY,
    content TEXT NOT NULL,
    game TEXT, -- the stream's category when the quote was added, if any
    added_by TEXT NOT NULL, -- display name of the moderator who added it
    added_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
