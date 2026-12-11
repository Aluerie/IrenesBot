/* ---------------------------------------------------------------------------------------------------------------------
Chat messages for `!chatsays`, the Markov chain that makes up messages from what Irene's chat said before.
Only the cleaned text of human messages: no chatter, no time it was sent. The bot keeps the latest 50,000.
--------------------------------------------------------------------------------------------------------------------- */

CREATE TABLE IF NOT EXISTS irenesbot.markov_messages (
    id BIGSERIAL PRIMARY KEY,
    content TEXT NOT NULL
);
