/* ---------------------------------------------------------------------------------------------------------------------
Make the columns that always have a value NOT NULL, as their `@db_row` classes already declare them.

They have defaults, and no query ever writes NULL to them, but the baseline didn't say so. With the constraint
the database refuses a NULL instead of the bot crashing later on the query that reads it (strict row validation).
Production had no NULLs in them on 2026-12-10.
--------------------------------------------------------------------------------------------------------------------- */

ALTER TABLE irenesbot.first_chatter_redeems ALTER COLUMN first_times SET NOT NULL;

ALTER TABLE irenesbot.stv_blacklist_rewards
    ALTER COLUMN duration SET NOT NULL,
    ALTER COLUMN remove_only SET NOT NULL;

ALTER TABLE irenesbot.stv_blacklist_emotes ALTER COLUMN blacklisted_at SET NOT NULL;

ALTER TABLE irenesbot.stv_cycle_emotes ALTER COLUMN added_at SET NOT NULL;
