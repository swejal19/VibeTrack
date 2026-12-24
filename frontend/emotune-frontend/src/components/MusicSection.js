import React, { useEffect, useState, useCallback, useRef } from "react";
import "../App.css";
import { formatEmotion } from "../components/EmotionDisplay";
import { API_URL } from "../api/backend";
import {
  FiMusic,
  FiGlobe,
  FiHeart,
  FiPlay,
  FiPause,
  FiSkipBack,
  FiSkipForward,
  FiRefreshCw,
  FiExternalLink,
} from "react-icons/fi";

const SONGS_PER_PAGE = 3;
const DEFAULT_ALBUM_ART = "/default-album.png";

const isSafeExternalUrl = (value) => {
  if (typeof value !== "string") return false;
  const trimmed = value.trim();
  return trimmed.startsWith("https://") || trimmed.startsWith("http://");
};

const MusicSection = ({ emotion }) => {
  const [songs, setSongs] = useState([]);
  const [startIndex, setStartIndex] = useState(0);
  const [language, setLanguage] = useState("all");
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [likeAnimation, setLikeAnimation] = useState(null);
  const [likingId, setLikingId] = useState(null);
  const [playingId, setPlayingId] = useState(null);
  const [failedPreviews, setFailedPreviews] = useState({});
  const audioRef = useRef(null);
  const loadingRef = useRef(false);
  const activeTrackIdRef = useRef(null);

  const stopPreview = useCallback(() => {
    // Clear active ref BEFORE mutating audio.src so synthetic empty-src errors never hide a track.
    activeTrackIdRef.current = null;
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.removeAttribute("src");
      audioRef.current.load();
    }
    setPlayingId(null);
  }, []);

  useEffect(() => {
    return () => stopPreview();
  }, [stopPreview]);

  const fetchSongs = useCallback(async () => {
    if (!emotion) return;
    if (loadingRef.current) return;

    loadingRef.current = true;
    setLoading(true);
    setErrorMsg("");
    stopPreview();

    try {
      const token = localStorage.getItem("token");

      const response = await fetch(
        `${API_URL}/api/recommendations?emotion=${encodeURIComponent(emotion)}&language=${encodeURIComponent(language)}`,
        {
          credentials: "include",
          headers: { Authorization: `Bearer ${token}` },
        }
      );

      const data = await response.json();

      if (!response.ok) {
        setErrorMsg(data?.error || "Failed to load recommendations.");
        setSongs([]);
        return;
      }

      const tracks =
        data.tracks ||
        data.songs ||
        data.recommendations ||
        (Array.isArray(data) ? data : []);

      setFailedPreviews({});

      if (Array.isArray(tracks) && tracks.length > 0) {
        setSongs([...tracks].sort(() => Math.random() - 0.5));
        setStartIndex(0);
      } else {
        setSongs([]);
      }
    } catch (err) {
      console.error("Error fetching songs:", err);
      setErrorMsg("Unable to fetch recommendations right now.");
      setSongs([]);
    } finally {
      loadingRef.current = false;
      setLoading(false);
    }
  }, [emotion, language, stopPreview]);

  useEffect(() => {
    if (!emotion || emotion === "---" || emotion === "Error: Try Again") {
      setSongs([]);
      stopPreview();
      return;
    }
    fetchSongs();
  }, [emotion, language, fetchSongs, stopPreview]);

  const handleNext = () => {
    stopPreview();
    setStartIndex((prev) => (prev + SONGS_PER_PAGE) % songs.length);
  };

  const handlePrev = () => {
    stopPreview();
    setStartIndex((prev) => (prev - SONGS_PER_PAGE + songs.length) % songs.length);
  };

  const handleRefresh = () => {
    if (loading) return;
    fetchSongs();
  };

  const handleTogglePreview = (song) => {
    if (!isSafeExternalUrl(song?.preview) || failedPreviews[song.id]) return;

    if (playingId === song.id) {
      stopPreview();
      return;
    }

    const audio = audioRef.current;
    if (!audio) return;

    const requestedId = song.id;
    activeTrackIdRef.current = requestedId;
    audio.pause();
    audio.src = song.preview;
    const playPromise = audio.play();
    if (playPromise && typeof playPromise.then === "function") {
      playPromise.then(
        () => {
          if (activeTrackIdRef.current === requestedId) {
            setPlayingId(requestedId);
          }
        },
        (err) => {
          // Ignore AbortError thrown when switching tracks or pausing before load completes.
          if (err?.name === "AbortError" || activeTrackIdRef.current !== requestedId) {
            return;
          }
          activeTrackIdRef.current = null;
          setFailedPreviews((prev) => ({ ...prev, [requestedId]: true }));
          setPlayingId(null);
        }
      );
    } else {
      setPlayingId(requestedId);
    }
  };

  const triggerHeartBurst = (songId) => {
    setLikeAnimation(songId);
    setTimeout(() => setLikeAnimation(null), 800);
  };

  const handleLike = async (song) => {
    if (likingId === song.id) return;

    try {
      const token = localStorage.getItem("token");
      const user = JSON.parse(localStorage.getItem("user") || "null");

      if (!token || !user) {
        setErrorMsg("Please login to like songs.");
        return;
      }

      setLikingId(song.id);
      const res = await fetch(`${API_URL}/api/like-song`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          track_id: song.id,
          track_name: song.name,
          artist_name: song.artist || null,
          album_name: song.album || null,
          artwork_url: song.image || null,
          preview_url: song.preview || null,
          track_url: song.url || null,
        }),
      });

      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        setErrorMsg(data?.error || "Failed to like song.");
        return;
      }

      triggerHeartBurst(song.id);
    } catch (error) {
      console.error("Like Error:", error);
      setErrorMsg("Failed to like song.");
    } finally {
      setLikingId(null);
    }
  };

  const displayedSongs = songs.slice(startIndex, startIndex + SONGS_PER_PAGE);
  const currentPage = Math.floor(startIndex / SONGS_PER_PAGE) + 1;
  const totalPages = Math.max(1, Math.ceil(songs.length / SONGS_PER_PAGE));

  return (
    <div className="music-card">
      <audio
        ref={audioRef}
        preload="none"
        onEnded={() => {
          activeTrackIdRef.current = null;
          setPlayingId(null);
        }}
        onError={(e) => {
          const audioEl = e.currentTarget;
          const activeId = activeTrackIdRef.current;
          // Ignore empty-src resets from stopPreview() and stale errors from superseded tracks.
          if (!activeId || !audioEl.getAttribute("src") || !audioEl.error) {
            return;
          }
          activeTrackIdRef.current = null;
          setFailedPreviews((prev) => ({ ...prev, [activeId]: true }));
          setPlayingId(null);
        }}
      />

      <div className="music-header">
        <div>
          <h2>
            <FiMusic aria-hidden="true" />
            <span>Recommendations</span>
          </h2>

          {emotion ? (
            <p className="emotion-text">
              Matching your vibe: <strong>{formatEmotion(emotion)}</strong>
            </p>
          ) : (
            <p className="emotion-text">Detect an emotion to begin</p>
          )}
        </div>

        <div className="language-select-wrapper">
          <label htmlFor="language">
            <FiGlobe aria-hidden="true" />
            <span>Language</span>
          </label>
          <select
            id="language"
            className="language-select"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
          >
            <option value="all">All</option>
            <option value="english">English</option>
            <option value="hindi">Hindi</option>
            <option value="punjabi">Punjabi</option>
            <option value="spanish">Spanish</option>
            <option value="tamil">Tamil</option>
            <option value="korean">Korean</option>
          </select>
        </div>
      </div>

      {loading && (
        <div className="loading-bars" aria-label="Loading recommendations">
          <div />
          <div />
          <div />
        </div>
      )}

      {!loading && displayedSongs.length > 0 ? (
        <>
          <div className="spotify-embeds fade-in">
            {displayedSongs.map((song) => {
              const openUrl = isSafeExternalUrl(song.url) ? song.url.trim() : null;
              const isPlaying = playingId === song.id;
              const hasPreview =
                isSafeExternalUrl(song.preview) && (!failedPreviews[song.id] || isPlaying);

              return (
                <div key={song.id} className="song-wrapper slide-in">
                  <div className="song-card">
                    <img
                      src={isSafeExternalUrl(song.image) ? song.image : DEFAULT_ALBUM_ART}
                      alt={song.name}
                      className="song-cover"
                      onError={(e) => {
                        e.currentTarget.onerror = null;
                        e.currentTarget.src = DEFAULT_ALBUM_ART;
                      }}
                    />

                    <div className="song-info">
                      <h4 className="song-title">{song.name}</h4>
                      <p className="song-artist">
                        {song.artist || "Unknown Artist"}
                      </p>
                    </div>

                    <button
                      type="button"
                      className={`like-btn ${likeAnimation === song.id ? "heart-burst" : ""}`}
                      onClick={() => handleLike(song)}
                      disabled={likingId === song.id}
                      aria-label={`Like ${song.name}`}
                      title="Like song"
                    >
                      <FiHeart aria-hidden="true" />
                    </button>

                    <div className="song-actions">
                      {hasPreview && (
                        <button
                          type="button"
                          className="preview-btn"
                          onClick={() => handleTogglePreview(song)}
                          aria-label={
                            isPlaying
                              ? `Pause preview of ${song.name}`
                              : `Play preview of ${song.name}`
                          }
                          title={isPlaying ? "Pause preview" : "Play 30s preview"}
                        >
                          {isPlaying ? <FiPause /> : <FiPlay />}
                        </button>
                      )}

                      {openUrl && (
                        <button
                          type="button"
                          className="spotify-open-btn"
                          onClick={() =>
                            window.open(openUrl, "_blank", "noopener,noreferrer")
                          }
                        >
                          <span>Open in Apple Music</span>
                          <FiExternalLink aria-hidden="true" />
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {errorMsg && (
            <p className="music-inline-error" role="alert">
              {errorMsg}
            </p>
          )}

          <div className="music-controls-row">
            <span className="music-page-meta">
              {currentPage} / {totalPages}
            </span>
            <div className="music-controls">
              <button
                type="button"
                className="control-btn"
                onClick={handlePrev}
                aria-label="Previous tracks"
              >
                <FiSkipBack aria-hidden="true" />
              </button>
              <button
                type="button"
                className="control-btn"
                onClick={handleNext}
                aria-label="Next tracks"
              >
                <FiSkipForward aria-hidden="true" />
              </button>
              <button
                type="button"
                className="control-btn"
                onClick={handleRefresh}
                aria-label="Refresh recommendations"
              >
                <FiRefreshCw aria-hidden="true" />
              </button>
            </div>
          </div>
        </>
      ) : (
        !loading &&
        emotion && (
          <p
            className={`music-empty-state ${errorMsg ? "music-inline-error" : ""}`}
            role={errorMsg ? "alert" : undefined}
          >
            {errorMsg || "No songs found for this mood and language."}
          </p>
        )
      )}
    </div>
  );
};

export default MusicSection;
