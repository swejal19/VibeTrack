"""Read-only verification script for TiDB Cloud Starter / MySQL schema & data health.

Usage:
    cd backend
    python scripts/verify_schema.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import build_config
from db import open_connection

EXPECTED_TABLES = {
    "users": {
        "id",
        "name",
        "email",
        "password",
        "created_at",
        "reset_token",
        "reset_expiry",
        "profile_photo",
    },
    "liked_songs": {
        "id",
        "user_id",
        "track_id",
        "track_name",
        "artist_name",
        "album_name",
        "artwork_url",
        "preview_url",
        "track_url",
        "liked_at",
    },
    "mood_history": {"id", "user_id", "mood", "detected_at", "source", "meta"},
}

RECOMMENDED_HARDENING = {
    "users": {"profile_photo_public_id"},
}

REMOVED_SPOTIFY_COLUMNS = {
    "spotify_access_token",
    "spotify_refresh_token",
    "spotify_expires_at",
}


def main():
    cfg = build_config()
    print(f"Connecting to {cfg['MYSQL_HOST']}:{cfg['MYSQL_PORT']}/{cfg['MYSQL_DB']} (SSL={cfg['MYSQL_SSL_ENABLED']})...")

    conn = open_connection(cfg)
    issues = 0
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT VERSION(), @@time_zone")
            version, tz = cur.fetchone()
            print(f"Connected! Server: {version} | Session time_zone: {tz}")

            cur.execute("SHOW TABLES")
            tables = {row[0] for row in cur.fetchall()}
            print(f"Tables found: {sorted(tables)}")

            for table, expected_cols in EXPECTED_TABLES.items():
                if table not in tables:
                    print(f"[FAIL] Missing required table: {table}")
                    issues += 1
                    continue
                cur.execute(f"SHOW COLUMNS FROM `{table}`")
                actual_cols = {row[0] for row in cur.fetchall()}
                missing = expected_cols - actual_cols
                if missing:
                    print(f"[FAIL] Table `{table}` missing columns: {sorted(missing)}")
                    issues += 1
                else:
                    print(f"[OK] Table `{table}` has all required columns.")

                if table == "users":
                    leftover = REMOVED_SPOTIFY_COLUMNS & actual_cols
                    if leftover:
                        print(f"[WARN] Removed Spotify columns still present on `users`: {sorted(leftover)}")
                    else:
                        print("[OK] No Spotify columns remain on `users`.")

            if "oauth_states" in tables:
                print("[WARN] Legacy `oauth_states` table still exists (safe to drop).")
            else:
                print("[OK] Legacy `oauth_states` table removed.")

            for table, rec_cols in RECOMMENDED_HARDENING.items():
                if table not in tables:
                    print(f"[WARN] Recommended table missing: {table}")
                    continue
                cur.execute(f"SHOW COLUMNS FROM `{table}`")
                actual_cols = {row[0] for row in cur.fetchall()}
                missing = rec_cols - actual_cols
                if missing:
                    print(f"[WARN] Recommended columns missing in `{table}`: {sorted(missing)}")
                else:
                    print(f"[OK] Hardening columns verified for `{table}`.")

            # Check unique constraint on liked_songs (user_id, track_id)
            if "liked_songs" in tables:
                cur.execute("SHOW INDEX FROM `liked_songs` WHERE Non_unique = 0")
                uniq_rows = cur.fetchall()
                uniq_keys = {}
                for row in uniq_rows:
                    uniq_keys.setdefault(row[2], []).append(row[4])
                has_user_track_uniq = any(
                    set(cols) == {"user_id", "track_id"} for cols in uniq_keys.values()
                )
                if has_user_track_uniq:
                    print("[OK] UNIQUE(user_id, track_id) exists on `liked_songs`.")
                else:
                    print("[FAIL] UNIQUE(user_id, track_id) missing on `liked_songs`.")
                    issues += 1

                cur.execute(
                    "SELECT COUNT(*) FROM ("
                    "  SELECT user_id, track_id FROM `liked_songs` "
                    "  GROUP BY user_id, track_id HAVING COUNT(*) > 1"
                    ") dupes"
                )
                dup_likes = cur.fetchone()[0]
                if dup_likes:
                    print(f"[FAIL] Found {dup_likes} duplicate (user_id, track_id) group(s) in `liked_songs`.")
                    issues += 1
                else:
                    print("[OK] No duplicate rows in `liked_songs`.")

            if "users" in tables:
                cur.execute(
                    "SELECT COUNT(*) FROM ("
                    "  SELECT LOWER(email) FROM `users` "
                    "  GROUP BY LOWER(email) HAVING COUNT(*) > 1"
                    ") dupes"
                )
                dup_emails = cur.fetchone()[0]
                if dup_emails:
                    print(f"[FAIL] Found {dup_emails} case-insensitive duplicate email group(s) in `users`.")
                    issues += 1
                else:
                    print("[OK] No duplicate emails in `users`.")

            # Orphan checks
            if {"mood_history", "users"} <= tables:
                cur.execute(
                    "SELECT COUNT(*) FROM `mood_history` m "
                    "LEFT JOIN `users` u ON m.user_id = u.id WHERE u.id IS NULL"
                )
                orphans = cur.fetchone()[0]
                print(f"[{'FAIL' if orphans else 'OK'}] Orphaned mood_history rows: {orphans}")
                issues += int(bool(orphans))

            if {"liked_songs", "users"} <= tables:
                cur.execute(
                    "SELECT COUNT(*) FROM `liked_songs` l "
                    "LEFT JOIN `users` u ON l.user_id = u.id WHERE u.id IS NULL"
                )
                orphans = cur.fetchone()[0]
                print(f"[{'FAIL' if orphans else 'OK'}] Orphaned liked_songs rows: {orphans}")
                issues += int(bool(orphans))
    finally:
        conn.close()

    if issues:
        print(f"\nSchema verification finished with {issues} critical issue(s).")
        sys.exit(1)
    print("\nSchema verification passed with no critical issues.")


if __name__ == "__main__":
    main()
