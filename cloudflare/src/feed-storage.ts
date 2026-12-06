export function rememberFeedEntries(db: D1Database, ids: string[] | null): D1PreparedStatement {
  return db.prepare(`WITH configured AS (
    SELECT COALESCE(json_extract(s.settings, '$.streams'), json_extract(l.data, '$.streams')) AS streams
    FROM live l LEFT JOIN site_stream_settings s ON s.version = l.version AND s.approved = 1
    WHERE l.item_id = 'site'
  ), paths AS (
    SELECT json_extract(value, '$.id') AS id,
      COALESCE(NULLIF(json_extract(value, '$.path'), ''), json_extract(value, '$.id')) AS path,
      key AS ordinality
    FROM configured, json_each(configured.streams)
  ), entries AS (
    SELECT l.item_id, l.slug, l.published_at, NULLIF(json_extract(l.data, '$.external_url'), '') AS external,
      COALESCE((SELECT path FROM paths WHERE id = json_extract(l.data, '$.stream')),
        (SELECT path FROM paths ORDER BY ordinality LIMIT 1), 'journal') AS path
    FROM live l JOIN items i ON i.id = l.item_id
    LEFT JOIN entry_feed f ON f.item_id = l.item_id
    WHERE l.kind = 'entry' AND COALESCE(json_extract(l.data, '$.status'), '') <> 'draft'
      AND f.published_at IS NULL AND (? IS NULL OR l.item_id IN (SELECT value FROM json_each(?)))
  )
  INSERT INTO entry_feed (item_id, atom_id, published_at)
  SELECT item_id, COALESCE(external, '/' || path || '/' || slug || '/'), published_at
  FROM entries WHERE true
  ON CONFLICT(item_id) DO UPDATE SET published_at = excluded.published_at
  WHERE entry_feed.published_at IS NULL`).bind(ids && JSON.stringify(ids), ids && JSON.stringify(ids));
}
