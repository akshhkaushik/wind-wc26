-- Wind vs football, FIFA World Cup 2026 (men's). Unit of analysis: team-half (regulation time).
-- Every table carries source + retrieval provenance. Missing means NULL, never guessed.
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS stadiums (
  stadium_id       INTEGER PRIMARY KEY,
  name             TEXT NOT NULL UNIQUE,
  city             TEXT,
  lat              REAL NOT NULL,
  lon              REAL NOT NULL,
  roof_class       TEXT,        -- venue CAPABILITY: climate_controlled | canopy_open_sides | retractable_no_ac | open_air
  roof_reported    TEXT,        -- reported tournament-roof behaviour, with attribution; NOT per-match evidence
  roof_per_match_known INTEGER DEFAULT 0,
  stadium_axis_deg REAL,        -- ESTIMATE: building long-axis bearing (0-180, from north) from OSM polygon PCA.
                                -- NOT a verified pitch axis. Do not use for exposure math.
  axis_source      TEXT DEFAULT 'osm_polygon_pca_unverified',
  coords_source    TEXT DEFAULT 'wikipedia_api',
  retrieved_at     TEXT         -- when this row's source data was fetched (UTC ISO)
);

CREATE TABLE IF NOT EXISTS matches (
  match_id         INTEGER PRIMARY KEY,
  stage            TEXT NOT NULL,
  date_local       TEXT NOT NULL,
  kickoff_local    TEXT NOT NULL,           -- venue-local HH:MM as printed in Wikipedia match boxes
  utc_offset       INTEGER NOT NULL,        -- printed beside the kickoff time in the same source
  team1 TEXT NOT NULL, team2 TEXT NOT NULL, -- FIFA trigrammes
  score1 INTEGER, score2 INTEGER,
  aet INTEGER DEFAULT 0, penalties TEXT,
  fh_goals1 INTEGER, fh_goals2 INTEGER,     -- derived from listed scorer minutes <= 45(+x)
  goals1_minutes TEXT, goals2_minutes TEXT,
  stadium_name     TEXT NOT NULL REFERENCES stadiums(name),
  fifa_url         TEXT,                    -- official FIFA match-centre record for cross-checking
  source           TEXT DEFAULT 'wikipedia_wikitext',
  provisional      INTEGER DEFAULT 1,       -- 0 means ONLY score1/score2 matched the FIFA match-centre page at
                                            -- fifa_url (see data/fifa_crosscheck.csv). Other fields (kickoff,
                                            -- scorers, halves) are NOT externally verified even when 0.
  retrieved_at     TEXT                     -- when the wikitext was fetched (UTC ISO)
);

-- Regulation halves only. Extra time (knockout AET) is NOT modelled; if added it must be
-- separate period records (period 3/4), never merged into halves 1/2.
CREATE TABLE IF NOT EXISTS team_halves (
  team_half_id     INTEGER PRIMARY KEY,
  match_id         INTEGER NOT NULL REFERENCES matches(match_id),
  team             TEXT NOT NULL,
  half             INTEGER NOT NULL CHECK (half IN (1,2)),
  attack_end_deg   REAL,
  end_source       TEXT,
  end_confidence   TEXT,   -- high | medium | low; some footage may not show end choice at all
  end_coded_by     TEXT,
  end_coded_at     TEXT,
  UNIQUE(match_id, team, half)
);

CREATE TABLE IF NOT EXISTS weather_hourly (
  stadium_name     TEXT NOT NULL REFERENCES stadiums(name),
  ts_local         TEXT NOT NULL,   -- local wall time as returned by Open-Meteo (no offset embedded)
  ts_utc           TEXT,            -- derived: ts_local minus utc_offset_seconds, ISO with Z
  tz_iana          TEXT,            -- timezone name returned by Open-Meteo for these coordinates
  wind_speed_kmh   REAL,
  wind_dir_deg     REAL,            -- meteorological convention: direction wind blows FROM
  temperature_c    REAL,
  rel_humidity     REAL,
  precip_mm        REAL,
  source           TEXT,            -- API + model-selection wording; exact model/grid unverified
  retrieved_at     TEXT,            -- actual fetch time of the raw JSON (UTC ISO)
  PRIMARY KEY (stadium_name, ts_local)
);

CREATE TABLE IF NOT EXISTS ingest_log (
  id INTEGER PRIMARY KEY, source TEXT, detail TEXT, retrieved_at TEXT
);
