from __future__ import annotations

ACCESS_AUDIT_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS access_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    action TEXT NOT NULL,
    outcome TEXT NOT NULL,
    actor TEXT NOT NULL,
    grant_id INTEGER,
    device_id INTEGER,
    share_id INTEGER,
    label TEXT,
    resource INTEGER,
    album_id INTEGER,
    history_group TEXT NOT NULL CHECK (history_group IN
        ('lifecycle', 'owner', 'denial', 'unknown', 'read', 'preview'))
)
"""
ACCESS_AUDIT_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_access_audit_group ON access_audit(history_group, id DESC)
"""

# Separate, short-lived denial lookup. These rows can never authorize a request.
# Install the triggers only after upgrading older family_access tables.
RETIRED_ACCESS_TRIGGERS = (
    """CREATE TRIGGER IF NOT EXISTS retire_album_link AFTER DELETE ON album_shares
       BEGIN
           INSERT OR REPLACE INTO retired_access (digest, kind, share_id)
           VALUES (OLD.secret_hash, 'share', OLD.id);
       END""",
    """CREATE TRIGGER IF NOT EXISTS retire_family_device AFTER DELETE ON family_access
       BEGIN
           INSERT OR REPLACE INTO retired_access (digest, kind, grant_id, device_id)
           VALUES (OLD.secret_hash, OLD.kind, OLD.grant_id, OLD.id);
       END""",
    """CREATE TRIGGER IF NOT EXISTS retire_invitation AFTER UPDATE OF secret_hash ON family_access
       WHEN OLD.kind = 'invite' AND OLD.secret_hash IS NOT NEW.secret_hash
       BEGIN
           INSERT OR REPLACE INTO retired_access (digest, kind, device_id)
           VALUES (OLD.secret_hash, 'invite', OLD.id);
       END""",
    """CREATE TRIGGER IF NOT EXISTS retire_closed_grant AFTER UPDATE OF secret_hash ON family_grants
       WHEN OLD.secret_hash IS NOT NULL AND NEW.secret_hash IS NULL
       BEGIN
           INSERT OR REPLACE INTO retired_access (digest, kind, grant_id)
           VALUES (OLD.secret_hash, 'grant', OLD.id);
       END""",
    """CREATE TRIGGER IF NOT EXISTS retire_revoked_grant AFTER DELETE ON family_grants
       WHEN OLD.secret_hash IS NOT NULL
       BEGIN
           INSERT OR REPLACE INTO retired_access (digest, kind, grant_id)
           VALUES (OLD.secret_hash, 'grant', OLD.id);
       END""",
)

SCHEMA_SQL = f"""
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS folders (
    id INTEGER PRIMARY KEY,
    folder_path TEXT NOT NULL UNIQUE,
    ftp_root_path TEXT NOT NULL,
    year INTEGER NOT NULL,
    folder_name_raw TEXT NOT NULL,
    folder_slug TEXT NOT NULL,
    title TEXT NOT NULL,
    event_date TEXT NULL,
    scan_seen_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS images (
    id INTEGER PRIMARY KEY,
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    file_path TEXT NOT NULL UNIQUE,
    filename TEXT NOT NULL,
    extension TEXT NOT NULL,
    ftp_modified_at TEXT NULL,
    file_size INTEGER NULL,
    scan_seen_at TEXT NOT NULL,
    photo_identity TEXT NOT NULL DEFAULT (lower(hex(randomblob(16)))),
    photo_known_modified_at TEXT,
    photo_known_size INTEGER
);

CREATE TABLE IF NOT EXISTS sync_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mode TEXT NOT NULL,
    status TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    summary_json TEXT,
    error TEXT
);

CREATE TABLE IF NOT EXISTS image_enrichment (
    image_id INTEGER NOT NULL REFERENCES images(id) ON DELETE CASCADE,
    model TEXT NOT NULL,
    version TEXT NOT NULL,
    source_root TEXT NOT NULL,
    source_modified_at TEXT,
    source_size INTEGER,
    caption TEXT NOT NULL,
    ocr_text TEXT NOT NULL,
    object_tags_json TEXT NOT NULL,
    searchable_text TEXT NOT NULL,
    attempted_at TEXT NOT NULL,
    error TEXT,
    PRIMARY KEY (image_id, model, version)
);

CREATE TABLE IF NOT EXISTS image_capture_dates (
    image_id INTEGER PRIMARY KEY REFERENCES images(id) ON DELETE CASCADE,
    source_root TEXT NOT NULL,
    source_modified_at TEXT,
    source_size INTEGER,
    capture_date TEXT,
    attempted_at TEXT NOT NULL,
    retry INTEGER NOT NULL CHECK (retry IN (0, 1))
);

CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY,
    tag TEXT NOT NULL UNIQUE,
    source TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS folder_tags (
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    UNIQUE (folder_id, tag_id)
);

CREATE TABLE IF NOT EXISTS album_reviews (
    folder_id INTEGER PRIMARY KEY REFERENCES folders(id) ON DELETE CASCADE,
    reviewed_name TEXT,
    revision INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS places (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    name_key TEXT NOT NULL UNIQUE,
    latitude REAL,
    longitude REAL,
    CHECK (
        (latitude IS NULL AND longitude IS NULL) OR
        (latitude IS NOT NULL AND longitude IS NOT NULL AND
         latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)
    )
);

CREATE TABLE IF NOT EXISTS album_context (
    folder_id INTEGER PRIMARY KEY REFERENCES folders(id) ON DELETE CASCADE,
    title TEXT,
    event_date TEXT,
    note TEXT,
    aliases_json TEXT NOT NULL,
    revision INTEGER NOT NULL,
    place TEXT,
    place_id INTEGER REFERENCES places(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS memory_collections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_chat_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    UNIQUE (owner_chat_id, name_key)
);

CREATE TABLE IF NOT EXISTS memory_collection_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    collection_id INTEGER NOT NULL REFERENCES memory_collections(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('folder', 'image')),
    path TEXT NOT NULL,
    source_root TEXT NOT NULL,
    UNIQUE (collection_id, kind, path, source_root)
);

CREATE TABLE IF NOT EXISTS album_tag_decisions (
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    origin TEXT NOT NULL CHECK (origin IN ('name', 'manual')),
    label TEXT NOT NULL,
    tag TEXT,
    evidence TEXT,
    PRIMARY KEY (folder_id, origin, label)
);

CREATE TABLE IF NOT EXISTS family_grants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT NOT NULL,
    secret_hash TEXT UNIQUE,
    expires_at TEXT NOT NULL,
    max_devices INTEGER NOT NULL CHECK (max_devices BETWEEN 1 AND 10),
    issued_devices INTEGER NOT NULL DEFAULT 0 CHECK (issued_devices BETWEEN 0 AND max_devices)
);

CREATE TABLE IF NOT EXISTS family_access (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT NOT NULL,
    secret_hash TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL CHECK (kind IN ('invite', 'session')),
    expires_at TEXT NOT NULL,
    last_seen_at TEXT,
    grant_id INTEGER REFERENCES family_grants(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS album_shares (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_chat_id INTEGER NOT NULL,
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    secret_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    recipient TEXT,
    public INTEGER NOT NULL DEFAULT 0 CHECK (public IN (0, 1)),
    last_seen_at TEXT
);

{ACCESS_AUDIT_TABLE_SQL};
{ACCESS_AUDIT_INDEX_SQL};
CREATE INDEX IF NOT EXISTS idx_access_audit_album ON access_audit(album_id);
CREATE INDEX IF NOT EXISTS idx_access_audit_grant ON access_audit(grant_id, action, id DESC);
CREATE INDEX IF NOT EXISTS idx_access_audit_share ON access_audit(share_id, action, id DESC);
CREATE TRIGGER IF NOT EXISTS clear_access_album AFTER DELETE ON folders
BEGIN
    UPDATE access_audit SET album_id = NULL WHERE album_id = OLD.id;
END;

CREATE TABLE IF NOT EXISTS retired_access (
    digest TEXT PRIMARY KEY NOT NULL,
    kind TEXT NOT NULL,
    grant_id INTEGER,
    device_id INTEGER,
    share_id INTEGER,
    retired_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TRIGGER IF NOT EXISTS prune_retired_access AFTER INSERT ON retired_access
BEGIN
    DELETE FROM retired_access
    WHERE retired_at <= datetime('now', '-7 days')
       OR rowid <= (SELECT rowid FROM retired_access ORDER BY rowid DESC LIMIT 1 OFFSET 1000);
END;

CREATE TABLE IF NOT EXISTS image_tags (
    image_id INTEGER NOT NULL REFERENCES images(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    UNIQUE (image_id, tag_id)
);

CREATE TABLE IF NOT EXISTS authorized_chats (
    chat_id INTEGER PRIMARY KEY,
    username TEXT NULL,
    first_name TEXT NULL,
    role TEXT NOT NULL DEFAULT 'viewer',
    authorized_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bot_chat_sessions (
    chat_id INTEGER PRIMARY KEY,
    session_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_browse_sessions (
    chat_id INTEGER PRIMARY KEY,
    session_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS saved_searches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('images', 'random', 'folders')),
    query TEXT NOT NULL,
    result_count INTEGER NOT NULL,
    searched_at TEXT NOT NULL,
    pinned INTEGER NOT NULL DEFAULT 0,
    UNIQUE (chat_id, kind, query, result_count)
);

CREATE TABLE IF NOT EXISTS chat_preferences (
    chat_id INTEGER PRIMARY KEY,
    language TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS people (
    id INTEGER PRIMARY KEY,
    display_name TEXT NOT NULL,
    normalized_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS person_aliases (
    id INTEGER PRIMARY KEY,
    person_id INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    alias TEXT NOT NULL,
    alias_normalized TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS folder_people (
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    person_id INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    UNIQUE (folder_id, person_id)
);

CREATE TABLE IF NOT EXISTS photo_people (
    image_id INTEGER NOT NULL REFERENCES images(id) ON DELETE CASCADE,
    person_id INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    origin TEXT NOT NULL CHECK (origin = 'manual'),
    PRIMARY KEY (image_id, person_id)
);

CREATE TABLE IF NOT EXISTS photo_manual_tags (
    image_id INTEGER NOT NULL REFERENCES images(id) ON DELETE CASCADE,
    tag TEXT NOT NULL,
    origin TEXT NOT NULL CHECK (origin = 'manual'),
    PRIMARY KEY (image_id, tag)
);

CREATE TABLE IF NOT EXISTS invite_codes (
    code TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    created_by_chat_id INTEGER NULL,
    max_uses INTEGER NOT NULL DEFAULT 1,
    used_count INTEGER NOT NULL DEFAULT 0,
    expires_at TEXT NULL,
    revoked_at TEXT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY,
    actor_chat_id INTEGER NULL,
    action TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_folders_year ON folders(year);
CREATE INDEX IF NOT EXISTS idx_folders_slug ON folders(folder_slug);
CREATE INDEX IF NOT EXISTS idx_folders_event_date ON folders(event_date);
CREATE INDEX IF NOT EXISTS idx_folders_root ON folders(ftp_root_path);
CREATE INDEX IF NOT EXISTS idx_images_folder_id ON images(folder_id);
CREATE INDEX IF NOT EXISTS idx_images_filename ON images(filename);
CREATE INDEX IF NOT EXISTS idx_tags_tag ON tags(tag);
CREATE INDEX IF NOT EXISTS idx_authorized_chats_authorized_at ON authorized_chats(authorized_at);
CREATE INDEX IF NOT EXISTS idx_bot_chat_sessions_updated_at ON bot_chat_sessions(updated_at);
CREATE INDEX IF NOT EXISTS idx_saved_searches_recent ON saved_searches(chat_id, searched_at DESC);
CREATE INDEX IF NOT EXISTS idx_chat_preferences_language ON chat_preferences(language);
CREATE INDEX IF NOT EXISTS idx_people_normalized_name ON people(normalized_name);
CREATE INDEX IF NOT EXISTS idx_person_aliases_person_id ON person_aliases(person_id);
CREATE INDEX IF NOT EXISTS idx_person_aliases_normalized ON person_aliases(alias_normalized);
CREATE INDEX IF NOT EXISTS idx_folder_people_person_id ON folder_people(person_id);
CREATE INDEX IF NOT EXISTS idx_photo_people_person_id ON photo_people(person_id, image_id);
CREATE INDEX IF NOT EXISTS idx_photo_manual_tags_tag ON photo_manual_tags(tag, image_id);
CREATE INDEX IF NOT EXISTS idx_invite_codes_role ON invite_codes(role);
CREATE INDEX IF NOT EXISTS idx_invite_codes_expires_at ON invite_codes(expires_at);
CREATE INDEX IF NOT EXISTS idx_audit_events_action ON audit_events(action);
CREATE INDEX IF NOT EXISTS idx_audit_events_created_at ON audit_events(created_at);
CREATE INDEX IF NOT EXISTS idx_album_shares_owner ON album_shares(owner_chat_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_album_shares_expiry ON album_shares(expires_at);
"""

RESET_PHOTO_ANNOTATIONS_SQL = """
CREATE TRIGGER IF NOT EXISTS reset_photo_annotations
AFTER UPDATE OF photo_identity ON images
WHEN OLD.photo_identity IS NOT NEW.photo_identity
BEGIN
    DELETE FROM photo_people WHERE image_id = NEW.id;
    DELETE FROM photo_manual_tags WHERE image_id = NEW.id;
END
"""

RESET_IMAGE_ENRICHMENT_SQL = """
CREATE TRIGGER IF NOT EXISTS reset_image_enrichment
AFTER UPDATE OF photo_identity ON images
WHEN OLD.photo_identity IS NOT NEW.photo_identity
BEGIN
    DELETE FROM image_enrichment WHERE image_id = NEW.id;
END
"""

ALBUM_METADATA_VIEW_SQL = """
CREATE VIEW album_metadata AS
SELECT f.id, f.folder_path, f.ftp_root_path, f.folder_name_raw,
       f.title AS indexed_title, f.event_date AS indexed_date, f.year AS indexed_year,
       COALESCE(c.title, f.title) AS title,
       COALESCE(c.event_date, f.event_date) AS event_date,
       COALESCE(CAST(substr(c.event_date, 1, 4) AS INTEGER), f.year) AS year,
       c.title AS title_override, c.event_date AS date_override, c.note,
       c.aliases_json, COALESCE(c.revision, 0) AS context_revision,
       COALESCE(p.name, c.place) AS place, c.place AS legacy_place, c.place_id
FROM folders f
LEFT JOIN album_context c ON c.folder_id = f.id
LEFT JOIN places p ON p.id = c.place_id
"""
