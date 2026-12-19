import axios from "axios";

axios.defaults.withCredentials = true;

const rawApiUrl = (process.env.REACT_APP_API_URL || "").trim();
if (!rawApiUrl && process.env.NODE_ENV !== "test") {
  console.warn("REACT_APP_API_URL is not configured. API requests may fail.");
}

export const API_URL = rawApiUrl.replace(/\/+$/, "");
export const API_AUTH_URL = `${API_URL}/api/auth`;
export const API_BASE = `${API_URL}/api`;

const API_EMOTION_URL = `${API_URL}/api`;

export const resolvePhotoUrl = (photoPath) => {
  if (!photoPath) return "";
  const cleaned = String(photoPath).trim();
  if (!cleaned) return "";
  if (cleaned.startsWith("http://") || cleaned.startsWith("https://")) {
    return cleaned;
  }
  return `${API_URL}${cleaned.startsWith("/") ? "" : "/"}${cleaned}`;
};

const safeParseJson = async (res) => {
  try {
    return await res.json();
  } catch {
    return null;
  }
};

axios.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    if (
      originalRequest &&
      error.response?.status === 401 &&
      !originalRequest._retry &&
      !String(originalRequest.url || "").includes("/refresh-token")
    ) {
      originalRequest._retry = true;

      const oldToken = localStorage.getItem("token");
      if (!oldToken) return Promise.reject(error);

      try {
        const refreshRes = await fetch(`${API_AUTH_URL}/refresh-token`, {
          method: "POST",
          credentials: "include",
          headers: { Authorization: `Bearer ${oldToken}` },
        });

        if (refreshRes.ok) {
          const data = await safeParseJson(refreshRes);
          if (data?.token) {
            localStorage.setItem("token", data.token);
            originalRequest.headers = originalRequest.headers || {};
            originalRequest.headers["Authorization"] = `Bearer ${data.token}`;
            return axios(originalRequest);
          }
        }
      } catch (err) {
        console.error("JWT Refresh Failed:", err);
      }
    }

    return Promise.reject(error);
  }
);

/* ------------------- AUTH APIs ------------------- */

export const signupUser = async (name, email, password) => {
  try {
    const res = await fetch(`${API_AUTH_URL}/signup`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, email, password }),
    });
    const data = await safeParseJson(res);
    if (!res.ok) {
      return { error: data?.error || "Signup failed" };
    }
    return data || {};
  } catch (error) {
    console.error("Signup Error:", error);
    return { error: "Server error" };
  }
};

export const loginUser = async (email, password) => {
  try {
    const res = await fetch(`${API_AUTH_URL}/login`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    const data = await safeParseJson(res);
    if (res.ok && data?.token) {
      localStorage.setItem("token", data.token);
      localStorage.setItem("user", JSON.stringify(data.user));
      return data;
    }
    return { error: data?.error || "Invalid credentials" };
  } catch (error) {
    console.error("Login Error:", error);
    return { error: "Server error" };
  }
};

/* ------------------- PROFILE APIs ------------------- */

export const getProfile = async (token) => {
  const res = await fetch(`${API_AUTH_URL}/profile`, {
    credentials: "include",
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await safeParseJson(res);
  if (!res.ok) {
    const err = new Error(data?.error || "Failed to fetch profile");
    err.status = res.status;
    throw err;
  }
  return data;
};

export const updateProfile = async (token, formData) => {
  const res = await fetch(`${API_AUTH_URL}/profile`, {
    method: "PUT",
    credentials: "include",
    headers: {
      Authorization: `Bearer ${token}`,
    },
    body: formData,
  });
  const data = await safeParseJson(res);
  if (!res.ok) {
    return { error: data?.error || "Failed to update profile" };
  }
  return data || {};
};

export const updatePassword = async (old_password, new_password) => {
  try {
    const token = localStorage.getItem("token");

    const res = await fetch(`${API_AUTH_URL}/change-password`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ old_password, new_password }),
    });
    const data = await safeParseJson(res);
    if (!res.ok) {
      return { error: data?.error || "Failed to update password" };
    }
    return data || {};
  } catch (error) {
    return { error: "Server error" };
  }
};

/* ------------------- EMOTION API ------------------- */

export const getEmotion = async (base64Image) => {
  try {
    const token = localStorage.getItem("token");

    const response = await axios.post(
      `${API_EMOTION_URL}/detect-emotion`,
      { image: base64Image },
      {
        withCredentials: true,
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
      }
    );

    return response.data;
  } catch (error) {
    console.error("GetEmotion API Error:", error);
    const serverMsg = error.response?.data?.error;
    return { error: serverMsg || "Detection failed" };
  }
};

/* ------------------- FORGOT/RESET PASSWORD ------------------- */

export const forgotPassword = async (email) => {
  try {
    const res = await fetch(`${API_AUTH_URL}/forgot-password`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    });
    const data = await safeParseJson(res);
    if (!res.ok) {
      return { error: data?.error || "Failed to send reset link" };
    }
    return data || {};
  } catch (error) {
    console.error("ForgotPassword Error:", error);
    return { error: "Server error" };
  }
};

export const resetPassword = async (email, token, new_password) => {
  try {
    const res = await fetch(`${API_AUTH_URL}/reset-password`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, token, new_password }),
    });
    const data = await safeParseJson(res);
    if (!res.ok) {
      return { error: data?.error || "Failed to reset password" };
    }
    return data || {};
  } catch (error) {
    console.error("ResetPassword Error:", error);
    return { error: "Server error" };
  }
};

/* ------------------- Emotion Dashboard ------------------- */

export const getMoodHistory = async () => {
  const token = localStorage.getItem("token");

  const res = await fetch(`${API_EMOTION_URL}/mood/history`, {
    method: "GET",
    credentials: "include",
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await safeParseJson(res);
  return res.ok ? data || { history: [] } : { history: [] };
};

export const getMoodAnalytics = async () => {
  const token = localStorage.getItem("token");

  const res = await fetch(`${API_EMOTION_URL}/mood/analytics`, {
    method: "GET",
    credentials: "include",
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await safeParseJson(res);
  return res.ok
    ? data || { timeline: [], distribution: {} }
    : { timeline: [], distribution: {} };
};

export const getMoodSummary = async () => {
  const token = localStorage.getItem("token");

  const res = await fetch(`${API_EMOTION_URL}/mood/summary`, {
    method: "GET",
    credentials: "include",
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await safeParseJson(res);
  return res.ok
    ? data || { streak: 0, dominant_mood: null, summary: "" }
    : { streak: 0, dominant_mood: null, summary: "" };
};

/* ------------------- SPOTIFY OAUTH ------------------- */

export const initSpotifyOAuth = async () => {
  const token = localStorage.getItem("token");
  if (!token) return { error: "Not logged in" };

  try {
    const res = await fetch(`${API_BASE}/spotify/init`, {
      method: "POST",
      credentials: "include",
      headers: { Authorization: `Bearer ${token}` },
    });
    const data = await safeParseJson(res);
    if (!res.ok || !data?.auth_url) {
      return { error: data?.error || "Failed to initialize Spotify login" };
    }
    return { authUrl: data.auth_url };
  } catch (error) {
    console.error("Spotify Init Error:", error);
    return { error: "Server error" };
  }
};

export const connectSpotify = async () => {
  const result = await initSpotifyOAuth();
  if (result.error) return result;
  return result.authUrl;
};

export const getSpotifyProfile = async () => {
  const token = localStorage.getItem("token");
  if (!token) return null;

  try {
    const res = await fetch(`${API_BASE}/spotify/me`, {
      credentials: "include",
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok) return null;
    return await safeParseJson(res);
  } catch {
    return null;
  }
};
