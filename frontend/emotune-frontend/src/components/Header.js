import React from "react";
import "./Header.css";

import { FaUser, FaSignOutAlt, FaHome, FaArrowLeft } from "react-icons/fa";
import { useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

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
        <h2 className="logo" onClick={() => navigate("/")}>
          🎶 VibeTrack
        </h2>

        {isInitialized && (
          <nav className="nav-menu-modern" aria-label="Main navigation">
            {/* -------- HOME PAGE (/) -------- */}
            {isHome && !isAuthenticated && (
              <>
                <button
                  type="button"
                  className="nav-btn login"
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
                <FaSignOutAlt aria-hidden="true" />{" "}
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
                <FaHome aria-hidden="true" />{" "}
                <span className="btn-text">Home</span>
              </button>
            )}

            {/* -------- VIBETRACK MAIN PAGE (/vibetrack) -------- */}
            {isVibeTrack && isAuthenticated && (
              <>
                <button
                  type="button"
                  className="nav-btn"
                  onClick={() => navigate("/")}
                >
                  <FaHome aria-hidden="true" />{" "}
                  <span className="btn-text">Home</span>
                </button>

                <button
                  type="button"
                  className="nav-btn"
                  onClick={() =>
                    navigate("/profile", { state: { from: location } })
                  }
                >
                  <FaUser aria-hidden="true" />{" "}
                  <span className="btn-text">Profile</span>
                </button>

                <button
                  type="button"
                  className="nav-btn danger"
                  onClick={handleLogout}
                >
                  <FaSignOutAlt aria-hidden="true" />{" "}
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
                  <FaArrowLeft aria-hidden="true" />{" "}
                  <span className="btn-text">Back</span>
                </button>

                <button
                  type="button"
                  className="nav-btn danger"
                  onClick={handleLogout}
                >
                  <FaSignOutAlt aria-hidden="true" />{" "}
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
