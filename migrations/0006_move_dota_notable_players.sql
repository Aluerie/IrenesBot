/* ---------------------------------------------------------------------------------------------------------------------
`!npm` notable players move here from Dota2Bot's schema: only IreBot uses them,
and IreBot doesn't read Dota2Bot's tables anymore (it asks Dota2Bot's local API instead).
Dota2Bot drops its copy in a later migration of its own.
--------------------------------------------------------------------------------------------------------------------- */

CREATE TABLE IF NOT EXISTS irenesbot.dota_notable_players (
    friend_id BIGINT PRIMARY KEY,
    nickname TEXT -- Twitch name, pro player tag or nickname
);

-- An empty database (e.g. the tests) has no Dota2Bot schema to copy from.
DO $$
BEGIN
    IF to_regclass('dota2bot.dota_notable_players') IS NOT NULL THEN
        INSERT INTO irenesbot.dota_notable_players (friend_id, nickname)
        SELECT friend_id, nickname FROM dota2bot.dota_notable_players
        ON CONFLICT (friend_id) DO NOTHING;
    END IF;
END
$$;
