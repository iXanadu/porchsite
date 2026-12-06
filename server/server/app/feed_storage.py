async def remember_feed_entries(db, ids):
    await db.execute(
        """WITH configured AS (
            SELECT COALESCE(s.settings::json->'streams', l.data::json->'streams') AS streams
            FROM live l LEFT JOIN site_stream_settings s ON s.version = l.version AND s.approved = 1
            WHERE l.item_id = 'site'
        ), paths AS (
            SELECT value->>'id' AS id, COALESCE(NULLIF(value->>'path', ''), value->>'id') AS path,
                ordinality
            FROM configured, json_array_elements(configured.streams) WITH ORDINALITY
        ), entries AS (
            SELECT l.item_id, l.slug, l.published_at, NULLIF(l.data::json->>'external_url', '') AS external,
                COALESCE((SELECT path FROM paths WHERE id = l.data::json->>'stream'),
                    (SELECT path FROM paths ORDER BY ordinality LIMIT 1), 'journal') AS path
            FROM live l JOIN items i ON i.id = l.item_id
            LEFT JOIN entry_feed f ON f.item_id = l.item_id
            WHERE l.kind = 'entry' AND COALESCE(l.data::json->>'status', '') <> 'draft'
              AND f.published_at IS NULL AND ($1::text[] IS NULL OR l.item_id = ANY($1))
        )
        INSERT INTO entry_feed (item_id, atom_id, published_at)
        SELECT item_id, COALESCE(external, '/' || path || '/' || slug || '/'), published_at
        FROM entries
        ON CONFLICT(item_id) DO UPDATE SET published_at = excluded.published_at
        WHERE entry_feed.published_at IS NULL""",
        ids,
    )
