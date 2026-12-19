from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from db import get_cursor
from datetime import datetime, timedelta, timezone

mood_bp = Blueprint("mood_bp", __name__)

# ------------------------ GET MOOD HISTORY ------------------------
@mood_bp.route("/history", methods=["GET"])
@jwt_required()
def get_mood_history():
    user_id = int(get_jwt_identity())

    try:
        limit = int(request.args.get("limit", 20))
        offset = int(request.args.get("offset", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid pagination parameters"}), 400

    limit = max(1, min(limit, 100))
    offset = max(0, offset)

    with get_cursor(dictionary=True) as (_conn, cursor):
        cursor.execute("""
            SELECT mood, detected_at
            FROM mood_history
            WHERE user_id = %s
            ORDER BY detected_at DESC
            LIMIT %s OFFSET %s
        """, (user_id, limit, offset))
        data = cursor.fetchall()

    return jsonify({"history": data}), 200


# ---------------------- WEEKLY ANALYTICS ----------------------
@mood_bp.route("/analytics", methods=["GET"])
@jwt_required()
def mood_analytics():
    user_id = int(get_jwt_identity())

    one_week_ago = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=7)

    with get_cursor(dictionary=True) as (_conn, cursor):
        cursor.execute("""
            SELECT mood, detected_at
            FROM mood_history
            WHERE user_id = %s
            AND detected_at >= %s
            ORDER BY detected_at ASC
        """, (user_id, one_week_ago))
        rows = cursor.fetchall()

    if not rows:
        return jsonify({
            "timeline": [],
            "distribution": {}
        }), 200

    mood_count = {}
    timeline = []

    for row in rows:
        mood = row["mood"]
        date_str = row["detected_at"].strftime("%Y-%m-%d")

        timeline.append({"date": date_str, "mood": mood})
        mood_count[mood] = mood_count.get(mood, 0) + 1

    return jsonify({
        "timeline": timeline,
        "distribution": mood_count
    }), 200


# -------------------- MOOD STREAK + SUMMARY --------------------
@mood_bp.route("/summary", methods=["GET"])
@jwt_required()
def mood_summary():
    user_id = int(get_jwt_identity())

    with get_cursor(dictionary=True) as (_conn, cursor):
        cursor.execute("""
            SELECT DATE(detected_at) AS d,
                SUBSTRING_INDEX(
                    GROUP_CONCAT(mood ORDER BY detected_at DESC),
                    ',', 1
                ) AS mood
            FROM mood_history
            WHERE user_id=%s
            GROUP BY DATE(detected_at)
            ORDER BY d DESC
        """, (user_id,))
        rows = cursor.fetchall()

    if not rows:
        return jsonify({
            "streak": 0,
            "dominant_mood": None,
            "summary": "No mood data found. Start tracking your emotions!"
        }), 200

    dates = [row["d"] for row in rows]
    moods = [row["mood"] for row in rows]
    today = datetime.now(timezone.utc).date()
    yesterday = today - timedelta(days=1)

    if dates[0] == today:
        start_day = today
    elif dates[0] == yesterday:
        start_day = yesterday
    else:
        # Missed full day
        return jsonify({
            "streak": 0,
            "dominant_mood": max(set(moods), key=moods.count),
            "summary": "You missed a day. Start a new streak today!"
        }), 200

    # Count backward consecutive days
    streak = 0
    expected = start_day

    for d in dates:
        if d == expected:
            streak += 1
            expected -= timedelta(days=1)
        else:
            break

    # --------- Dominant mood + summary ----------
    dominant = max(set(moods), key=moods.count)
    summary = f"You are mostly feeling {dominant} recently."

    return jsonify({
        "streak": streak,
        "dominant_mood": dominant,
        "summary": summary
    }), 200
