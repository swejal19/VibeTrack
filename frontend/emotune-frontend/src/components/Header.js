import React from "react";
import "./Header.css";

import { FiUser, FiLogOut, FiHome, FiArrowLeft } from "react-icons/fi";
import { useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const BrandMark = () => (
  <svg
    className="brand-mark"
    width="18"
    height="18"
    viewBox="0 0 18 18"
    fill="none"
    aria-hidden="true"
  >
    <rect x="1.5" y="6" width="2" height="6" rx="1" fill="currentColor" />
    <rect x="5.5" y="3" width="2" height="12" rx="1" fill="currentColor" />
    <rect x="9.5" y="5" width="2" height="8" rx="1" fill="currentColor" />
    <rect x="13.5" y="7" width="2" height="4" rx="1" fill="currentColor" />
  </svg>
);

const Header = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { isAuthenticated, isInitialized, logout } = useAuth();
  const path = location.pathname;

  const isAuthPage =
    path === "/login" ||
    path === "/signup" ||
    path === "/forgot-password" ||
    path === "/reset-password";
  const isVibeTrack = path === "/vibetrack";
  const isProfile = path === "/profile";
  const isHome = !isAuthPage && !isVibeTrack && !isProfile;

  const handleLogout = () => {
    logout();
    navigate("/", { replace: true });
  };

  const handleBack = () => {
    const from = location.state?.from;
    if (
      from &&
      typeof from.pathname === "string" &&
      from.pathname.startsWith("/") &&
      !from.pathname.startsWith("//") &&
      from.pathname !== "/profile" &&
      from.pathname !== "/login" &&
      from.pathname !== "/signup"
    ) {
      navigate(`${from.pathname}${from.search || ""}${from.hash || ""}`);
      return;
    }
    navigate("/vibetrack");
  };

  return (
    <header className="modern-header">
      <div className="header-inner">
        <button
          type="button"
          className="logo"
          onClick={() => navigate("/")}
          aria-label="VibeTrack"
        >
          <BrandMark />
          <span>VibeTrack</span>
        </button>

        {isInitialized && (
          <nav className="nav-menu-modern" aria-label="Main navigation">
            {/* -------- HOME PAGE (/) -------- */}
            {isHome && !isAuthenticated && (
              <>
                <button
                  type="button"
                  className="nav-btn ghost login"
                  onClick={() => navigate("/login")}
                >
                  Login
                </button>
                <button
                  type="button"
                  className="nav-btn primary signup"
                  onClick={() => navigate("/signup")}
                >
                  Sign Up
                </button>
              </>
            )}

            {isHome && isAuthenticated && (
              <button
                type="button"
                className="nav-btn danger"
                onClick={handleLogout}
              >
                <FiLogOut aria-hidden="true" />
                <span className="btn-text">Logout</span>
              </button>
            )}

            {/* -------- AUTH PAGES (/login, /signup, password reset) -------- */}
            {isAuthPage && (
              <button
                type="button"
                className="nav-btn"
                onClick={() => navigate("/")}
              >
                <FiHome aria-hidden="true" />
                <span className="btn-text">Home</span>
              </button>
            )}

            {/* -------- VIBETRACK MAIN PAGE (/vibetrack) -------- */}
            {isVibeTrack && isAuthenticated && (
              <>
                <button
                  type="button"
                  className="nav-btn ghost"
                  onClick={() => navigate("/")}
                >
                  <FiHome aria-hidden="true" />
                  <span className="btn-text">Home</span>
                </button>

                <button
                  type="button"
                  className="nav-btn"
                  onClick={() =>
                    navigate("/profile", { state: { from: location } })
                  }
                >
                  <FiUser aria-hidden="true" />
                  <span className="btn-text">Profile</span>
                </button>

                <button
                  type="button"
                  className="nav-btn danger"
                  onClick={handleLogout}
                >
                  <FiLogOut aria-hidden="true" />
                  <span className="btn-text">Logout</span>
                </button>
              </>
            )}

            {/* -------- PROFILE PAGE (/profile) -------- */}
            {isProfile && isAuthenticated && (
              <>
                <button
                  type="button"
                  className="nav-btn"
                  onClick={handleBack}
                >
                  <FiArrowLeft aria-hidden="true" />
                  <span className="btn-text">Back</span>
                </button>

                <button
                  type="button"
                  className="nav-btn danger"
                  onClick={handleLogout}
                >
                  <FiLogOut aria-hidden="true" />
                  <span className="btn-text">Logout</span>
                </button>
              </>
            )}
          </nav>
        )}
      </div>
    </header>
  );
};

export default Header;
