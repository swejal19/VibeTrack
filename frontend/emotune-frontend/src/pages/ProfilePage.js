import React, { useState, useEffect } from "react";
import { FiHeart, FiClock, FiCompass, FiX, FiExternalLink, FiEdit2 } from "react-icons/fi";
import "../pages/Profile.css";
import { formatEmotion } from "../components/EmotionDisplay";
import {
  getProfile,
  updatePassword,
  getMoodHistory,
  getMoodAnalytics,
  getMoodSummary,
  API_AUTH_URL,
  API_URL,
  resolvePhotoUrl,
} from "../api/backend";
import { useNavigate, useLocation } from "react-router-dom";
import Header from "../components/Header";
import MoodCharts from "../components/MoodCharts";
import { useAuth } from "../context/AuthContext";

function ProfilePage() {
  const [user, setUser] = useState({ name: "", email: "" });
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [profileImage, setProfileImage] = useState("");
  const [previewImage, setPreviewImage] = useState(null);
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("");
  const [likedSongs, setLikedSongs] = useState([]);
  const [moodHistory, setMoodHistory] = useState([]);
  const [analyticsData, setAnalyticsData] = useState({
    timeline: [],
    distribution: {},
  });
  const [summaryData, setSummaryData] = useState({
    streak: 0,
    dominant_mood: "",
    summary: "",
  });

  const navigate = useNavigate();
  const location = useLocation();
  const { token, user: authUser, clearAuth, updateUser } = useAuth();

  useEffect(() => {
    if (!message) return;

    const timer = setTimeout(
      () => {
        setMessage("");
        setMessageType("");
      },
      messageType === "success" ? 3000 : 4000
    );

    return () => clearTimeout(timer);
  }, [message, messageType]);

  const compressImage = (file, maxWidth = 800) => {
    return new Promise((resolve) => {
      const reader = new FileReader();
      reader.onload = (e) => {
        const img = new Image();
        img.onload = () => {
          const canvas = document.createElement("canvas");
          let width = img.width;
          let height = img.height;

          if (width > maxWidth) {
            height = (height * maxWidth) / width;
            width = maxWidth;
          }

          canvas.width = width;
          canvas.height = height;
          const ctx = canvas.getContext("2d");
          ctx.drawImage(img, 0, 0, width, height);

          canvas.toBlob(
            (blob) => {
              resolve(new File([blob], file.name, { type: "image/jpeg" }));
            },
            "image/jpeg",
            0.85
          );
        };
        img.src = e.target.result;
      };
      reader.readAsDataURL(file);
    });
  };

  useEffect(() => {
    if (!token || !authUser) return;

    const fetchUser = async () => {
      try {
        const data = await getProfile(token);

        if (data.profile_photo) {
          data.profile_photo = resolvePhotoUrl(data.profile_photo);
        }

        setUser(data);
      } catch (err) {
        console.error("Error fetching profile:", err);
        if (err.status === 401 || err.status === 403 || err.status === 422) {
          clearAuth();
          navigate("/login", { replace: true, state: { from: location } });
        } else {
          setMessage("Could not load profile. Please refresh.");
          setMessageType("error");
        }
      }
    };

    const fetchLikedSongs = async () => {
      try {
        const response = await fetch(`${API_URL}/api/liked-songs`, {
          method: "GET",
          credentials: "include",
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });

        const data = await response.json();
        setLikedSongs(data.liked_songs || []);
      } catch (error) {
        console.error("Fetch Liked Songs Error:", error);
      }
    };

    const loadMoodHistory = async () => {
      const data = await getMoodHistory();
      setMoodHistory(data.history || []);
    };

    const loadAnalytics = async () => {
      const data = await getMoodAnalytics();
      setAnalyticsData(data);
    };

    const loadSummary = async () => {
      const data = await getMoodSummary();
      setSummaryData(data);
    };

    fetchUser();
    fetchLikedSongs();
    loadMoodHistory();
    loadAnalytics();
    loadSummary();
  }, [token, authUser, clearAuth, navigate, location]);

  const handleRemoveSong = async (trackId) => {
    const token = localStorage.getItem("token");

    try {
      const res = await fetch(
        `${API_URL}/api/liked-songs/${encodeURIComponent(trackId)}`,
        {
          method: "DELETE",
          credentials: "include",
          headers: { Authorization: `Bearer ${token}` },
        }
      );

      const data = await res.json();
      if (!res.ok) throw new Error(data.error);

      setLikedSongs((prev) => prev.filter((s) => s.track_id !== trackId));
    } catch (err) {
      console.error("Remove error:", err);
      setMessage("Failed to remove song");
      setMessageType("error");
    }
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setUser((prev) => ({ ...prev, [name]: value }));
  };

  const uploadPhotoInstant = async (compressedFile) => {
    const token = localStorage.getItem("token");

    const formData = new FormData();
    formData.append("name", user.name);
    formData.append("profile_photo", compressedFile);

    try {
      const res = await fetch(`${API_AUTH_URL}/profile`, {
        method: "PUT",
        credentials: "include",
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });

      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed to upload image");

      const fullImageUrl = resolvePhotoUrl(data.profile_photo);

      setPreviewImage(fullImageUrl);
      setUser((prev) => ({ ...prev, profile_photo: fullImageUrl }));
      updateUser({ ...user, profile_photo: fullImageUrl });

      setMessage("Profile photo updated.");
      setMessageType("success");
    } catch (err) {
      setMessage(err.message);
      setMessageType("error");
    }
  };

  const handleImageChange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const validTypes = [
      "image/jpeg",
      "image/png",
      "image/jpg",
      "image/webp",
    ];
    if (!validTypes.includes(file.type)) {
      setMessage("Please upload a valid image (JPEG, PNG, WebP)");
      setMessageType("error");
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      setMessage("Image must be below 5MB");
      setMessageType("error");
      return;
    }

    const compressed = await compressImage(file);

    setPreviewImage(URL.createObjectURL(compressed));
    uploadPhotoInstant(compressed);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    const token = localStorage.getItem("token");

    if (!token) {
      setMessage("Session expired. Please login again.");
      setMessageType("error");
      clearAuth();
      navigate("/login", { replace: true, state: { from: location } });
      return;
    }

    setMessage("Updating profile...");
    setMessageType("success");

    try {
      const formData = new FormData();
      formData.append("name", user.name.trim());

      if (profileImage) {
        formData.append("profile_photo", profileImage);
      }

      const res = await fetch(`${API_AUTH_URL}/profile`, {
        method: "PUT",
        credentials: "include",
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });

      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed to update profile.");

      setMessage("Profile updated successfully.");
      setMessageType("success");

      if (data.profile_photo) {
        const fullImageUrl = resolvePhotoUrl(data.profile_photo);

        setPreviewImage(fullImageUrl);
        setUser((prev) => ({ ...prev, profile_photo: fullImageUrl }));
        updateUser({ ...user, profile_photo: fullImageUrl });
      } else {
        updateUser({ ...user, name: user.name.trim() });
      }

      setProfileImage(null);
    } catch (err) {
      console.error("Profile update error:", err);
      setMessage(err.message || "Failed to update profile.");
      setMessageType("error");
    }
  };

  const handlePasswordChange = async (e) => {
    e.preventDefault();

    if (!oldPassword || !newPassword) {
      setMessage("Please fill both password fields.");
      setMessageType("error");
      return;
    }

    try {
      const res = await updatePassword(oldPassword, newPassword);

      if (res.error) {
        setMessage(res.error);
        setMessageType("error");
      } else {
        setMessage("Password updated successfully.");
        setMessageType("success");
      }
    } catch (err) {
      console.error(err);
      setMessage("Failed to update password.");
      setMessageType("error");
    }
  };

  return (
    <div className="gs-profile-wrapper">
      <Header />
      <div className="gs-profile-page">
        <div className="gs-page-heading">
          <h1>Profile</h1>
          <p>Manage your account, liked tracks, and weekly mood analytics.</p>
        </div>

        <div className="gs-grid">
          {/* LEFT PROFILE CARD */}
          <div className="gs-card gs-profile-card">
            <img
              src={
                previewImage ||
                user.profile_photo ||
                "https://ui-avatars.com/api/?name=" +
                  encodeURIComponent(user.name || "User") +
                  "&background=222226&color=F4F1EA"
              }
              className="gs-avatar"
              alt="Profile"
            />

            <div className="gs-profile-identity">
              <label className="gs-change-photo">
                <FiEdit2 aria-hidden="true" />
                <span>Edit photo</span>
                <input
                  type="file"
                  accept="image/*"
                  onChange={handleImageChange}
                  style={{ display: "none" }}
                />
              </label>

              <h2 className="gs-username">{user.name}</h2>
              <p className="gs-user-email">{user.email}</p>

              <div className="gs-stats">
                <div className="gs-stat-item">
                  <div className="gs-stat-number">{summaryData.streak ?? 0}</div>
                  <div className="gs-stat-label">Day streak</div>
                </div>
                <div className="gs-stat-item">
                  <div className="gs-stat-number">
                    {summaryData.dominant_mood
                      ? formatEmotion(summaryData.dominant_mood)
                      : "—"}
                  </div>
                  <div className="gs-stat-label">Dominant mood</div>
                </div>
              </div>
            </div>
          </div>

          {/* ACCOUNT & PASSWORD FORMS */}
          <div className="gs-column">
            <div className="gs-card gs-form-card">
              <h3>Account details</h3>
              <form className="gs-form" onSubmit={handleSave}>
                <label htmlFor="profile-name">Full name</label>
                <input
                  id="profile-name"
                  type="text"
                  name="name"
                  value={user.name}
                  onChange={handleChange}
                />

                <label htmlFor="profile-email">Email address</label>
                <input
                  id="profile-email"
                  type="email"
                  value={user.email}
                  readOnly
                />

                <button type="submit" className="gs-btn-primary">
                  Save changes
                </button>
              </form>
            </div>

            <div className="gs-card gs-form-card">
              <h3>Change password</h3>
              <form className="gs-form" onSubmit={handlePasswordChange}>
                <label htmlFor="old-password">Current password</label>
                <input
                  id="old-password"
                  type="password"
                  value={oldPassword}
                  onChange={(e) => setOldPassword(e.target.value)}
                />

                <label htmlFor="new-password">New password</label>
                <input
                  id="new-password"
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />

                <button type="submit" className="gs-btn-outline">
                  Update password
                </button>
              </form>
            </div>
          </div>

          {/* LIKED SONGS */}
          <div className="gs-card gs-wide-card">
            <div className="gs-card-head">
              <h3>
                <FiHeart aria-hidden="true" />
                <span>Liked songs</span>
              </h3>
              <span className="gs-count-meta">{likedSongs.length} saved</span>
            </div>

            {likedSongs.length === 0 ? (
              <p className="gs-muted">You haven't liked any songs yet.</p>
            ) : (
              <div className="gs-liked-grid">
                {likedSongs.map((s) => (
                  <div key={s.track_id} className="gs-song-card">
                    <div className="gs-song-meta">
                      <div className="gs-track-name">{s.track_name}</div>
                      {s.artist_name && (
                        <div className="gs-track-artist">{s.artist_name}</div>
                      )}
                      <div className="gs-track-date">
                        <span>Liked {s.liked_at}</span>
                        {s.track_url && (
                          <a
                            href={s.track_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="gs-track-link"
                          >
                            <span>Open</span>
                            <FiExternalLink aria-hidden="true" />
                          </a>
                        )}
                      </div>
                    </div>
                    <button
                      type="button"
                      className="gs-remove"
                      aria-label={`Remove ${s.track_name}`}
                      title="Remove"
                      onClick={() => handleRemoveSong(s.track_id)}
                    >
                      <FiX aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* MOOD HISTORY + SUMMARY */}
          <div className="gs-two-col">
            <div className="gs-card">
              <div className="gs-card-head">
                <h3>
                  <FiClock aria-hidden="true" />
                  <span>Mood history</span>
                </h3>
                <span className="gs-count-meta">{moodHistory.length} recent</span>
              </div>

              {moodHistory.length === 0 ? (
                <p className="gs-muted">No mood history yet.</p>
              ) : (
                <ul className="gs-timeline">
                  {moodHistory.map((m, i) => (
                    <li key={i} className="gs-timeline-item">
                      <span className="gs-dot" aria-hidden="true" />
                      <div className="gs-mood">{formatEmotion(m.mood)}</div>
                      <div className="gs-date">
                        {new Date(m.detected_at).toLocaleDateString("en-GB", {
                          year: "numeric",
                          month: "short",
                          day: "numeric",
                          timeZone: "UTC",
                        })}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="gs-card s-card">
              <div className="gs-card-head">
                <h3>
                  <FiCompass aria-hidden="true" />
                  <span>Summary</span>
                </h3>
              </div>

              <div className="gs-summary-grid">
                <div className="gs-summary-stat">
                  <span className="gs-summary-label">Current streak</span>
                  <strong className="gs-summary-val">
                    {summaryData.streak ?? 0}{" "}
                    {summaryData.streak === 1 ? "day" : "days"}
                  </strong>
                </div>
                <div className="gs-summary-stat">
                  <span className="gs-summary-label">Dominant mood</span>
                  <strong className="gs-summary-val">
                    {summaryData.dominant_mood
                      ? formatEmotion(summaryData.dominant_mood)
                      : "—"}
                  </strong>
                </div>
              </div>

              <p className="gs-summary-text">{summaryData.summary}</p>
            </div>
          </div>

          {/* CHARTS */}
          <div className="gs-card gs-charts">
            <div className="gs-card-head">
              <h2>Weekly analytics</h2>
            </div>
            <MoodCharts analyticsData={analyticsData} />
          </div>
        </div>

        {message && (
          <div
            role="status"
            aria-live="polite"
            className={`gs-toast ${
              messageType === "success" ? "gs-success" : "gs-error"
            }`}
          >
            {message}
          </div>
        )}
      </div>
    </div>
  );
}

export default ProfilePage;
