
import React, { useEffect, useState } from 'react';
import "./Header.css";

import { FaUser, FaSignOutAlt, FaHome, FaSpotify } from 'react-icons/fa';
import { useNavigate, useLocation } from "react-router-dom";
import { API_AUTH_URL, API_URL, getSpotifyProfile, initSpotifyOAuth } from "../api/backend";

const Header = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const path = location.pathname;

  const [spotifyConnected, setSpotifyConnected] = useState(false);
  const [spotifyInfo, setSpotifyInfo] = useState(null);

  const isLanding = path === "/";
  const isAuthPage = path === "/login" || path === "/signup";

  useEffect(() => {
    const token = localStorage.getItem("token");
    if (!token) return;

    fetch(`${API_URL}/api/check-spotify`, {
      method: "GET",
      credentials: "include",
      headers: { Authorization: `Bearer ${token}` }
    })
      .then(res => res.json())
      .then(async (data) => {
        if (data.connected) {
          setSpotifyConnected(true);

          const info = await getSpotifyProfile();
          if (info?.connected) {
            setSpotifyInfo(info);
          }

          setTimeout(() => {
            const btn = document.querySelector(".spotify-badge");
            if (btn) btn.classList.add("pulse");
          }, 200);
        }
      })
      .catch(() => {});
  }, []);

  const handleLogout = () => {
    localStorage.clear();
    sessionStorage.setItem("freshLogin", "1");
    navigate("/", { replace: true });
  };

  const handleSpotifyConnect = async () => {
    const oldToken = localStorage.getItem("token");
    if (!oldToken) return navigate("/login");

    try {
      const res = await fetch(`${API_AUTH_URL}/refresh-token`, {
        method: "POST",
        credentials: "include",
        headers: { Authorization: `Bearer ${oldToken}` },
      });

      if (res.ok) {
        const data = await res.json();
        if (data?.token) {
          localStorage.setItem("token", data.token);
        }
      }
    } catch {
      console.warn("Token refresh failed, proceeding with existing token.");
    }

    const result = await initSpotifyOAuth();
    if (result?.authUrl) {
      window.location.href = result.authUrl;
    } else {
      alert(result?.error || "Unable to connect Spotify right now.");
    }
  };

  return (
    <header className="modern-header">
      <div className="header-inner">
        <h2 className="logo" onClick={() => navigate('/')}>🎶 VibeTrack</h2>

        <nav className="nav-menu-modern">

          {/* -------- LANDING PAGE -------- */}
          {isLanding && (
            <>
              <button className="nav-btn login" onClick={() => navigate('/login')}>Login</button>
              <button className="nav-btn primary signup" onClick={() => navigate('/signup')}>Signup</button>
            </>
          )}

          {/* -------- Logged In Routes Except Profile -------- */}
          {!isLanding && !isAuthPage && path !== "/profile" && (
            <>
              <button className="nav-btn" onClick={() => navigate('/')}>
                <FaHome />  <span className="btn-text">Home</span>
              </button>

              <button className="nav-btn" onClick={() => navigate('/profile')}>
                <FaUser />  <span className="btn-text">Profile</span>
              </button>

              {!spotifyConnected ? (
                <button className="nav-btn" onClick={handleSpotifyConnect}>
                  <FaSpotify />  <span className="btn-text">Connect Spotify</span>
                </button>
              ) : (
                <button className="nav-btn spotify-badge" disabled>
                  <FaSpotify style={{ marginRight: 6 }} />

                  <span className="btn-text">
                    Linked as {spotifyInfo?.display_name || "Spotify User"}
                  </span>

                  {spotifyInfo?.image && (
                    <img
                      src={spotifyInfo.image}
                      className="spotify-avatar"
                      alt="spotify"
                    />
                  )}

                  <div className="spotify-bars">
                    <div className="spotify-bar"></div>
                    <div className="spotify-bar"></div>
                    <div className="spotify-bar"></div>
                  </div>
                </button>
              )}

              <button className="nav-btn danger" onClick={handleLogout}>
                <FaSignOutAlt />  <span className="btn-text">Logout</span>
              </button>
            </>
          )}

          {/* -------- PROFILE PAGE -------- */}
          {path === "/profile" && (
            <>
              <button className="nav-btn" onClick={() => navigate('/vibetrack')}>
                <FaHome /> Home
              </button>

              <button className="nav-btn danger" onClick={handleLogout}>
                <FaSignOutAlt /> Logout
              </button>
            </>
          )}
        </nav>
      </div>
    </header>
  );
};

export default Header;
