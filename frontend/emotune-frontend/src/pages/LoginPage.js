import React, { useState, useLayoutEffect } from "react";
import { FiMail, FiLock, FiLogIn } from "react-icons/fi";
import { useNavigate, useLocation } from "react-router-dom";
import Header from "../components/Header";
import "./Auth.css";
import gsap from "gsap";
import { loginUser } from "../api/backend";
import { useAuth, getSafeRedirectPath } from "../context/AuthContext";

const Login = () => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  useLayoutEffect(() => {
    if (!message) return;

    const timer = setTimeout(() => {
      setMessage("");
      setMessageType("");
    }, 3000);

    return () => clearTimeout(timer);
  }, [message]);

  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();

  const validateEmail = (email) => {
    const regex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return regex.test(email);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setMessage("");

    if (!validateEmail(email)) {
      setMessage("Please enter a valid email address");
      setMessageType("error");
      return;
    }

    setIsLoading(true);

    try {
      const response = await loginUser(email, password);

      if (response.error) {
        setMessage(response.error);
        setMessageType("error");
        return;
      }

      const saved = login(response.token, response.user);
      if (!saved) {
        setMessage("Invalid login response. Please try again.");
        setMessageType("error");
        return;
      }

      window.onpopstate = null;

      const destination = getSafeRedirectPath(location.state, "/vibetrack");
      navigate(destination, { replace: true });
    } catch (error) {
      setMessage("Network error. Please try again.");
      setMessageType("error");
    } finally {
      setIsLoading(false);
    }
  };

  useLayoutEffect(() => {
    const mm = gsap.matchMedia();
    mm.add("(prefers-reduced-motion: no-preference)", () => {
      gsap.from(".auth-page .auth-card", {
        opacity: 0,
        y: 12,
        duration: 0.4,
        ease: "power3.out",
      });
    });
    return () => mm.revert();
  }, []);

  return (
    <div className="auth-page">
      <div className="auth-page-full">
        <Header />

        <div className="auth-page-wrapper">
          <div className="auth-card">
            <h1 className="auth-title">Log in</h1>
            <p className="auth-subtitle">
              Access your liked tracks and mood history.
            </p>

            <form className="auth-form" onSubmit={handleSubmit}>
              <div className="auth-field">
                <label className="auth-field-label" htmlFor="login-email">
                  Email address
                </label>
                <div className="input-group">
                  <FiMail className="input-icon" aria-hidden="true" />
                  <input
                    id="login-email"
                    type="email"
                    placeholder="you@example.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="auth-field">
                <label className="auth-field-label" htmlFor="login-password">
                  Password
                </label>
                <div className="input-group">
                  <FiLock className="input-icon" aria-hidden="true" />
                  <input
                    id="login-password"
                    type="password"
                    placeholder="Enter your password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                </div>
              </div>

              {message && (
                <p
                  role="alert"
                  className={
                    messageType === "success" ? "success-message" : "error-message"
                  }
                >
                  {message}
                </p>
              )}

              <button
                type="submit"
                className="auth-submit-btn"
                disabled={isLoading}
              >
                {isLoading ? (
                  <>
                    <span className="button-spinner" aria-hidden="true" />
                    Logging in...
                  </>
                ) : (
                  <>
                    <FiLogIn aria-hidden="true" />
                    Log In
                  </>
                )}
              </button>

              <p className="auth-link-row">
                <button
                  type="button"
                  className="link-like"
                  onClick={() => navigate("/forgot-password")}
                >
                  Forgot password?
                </button>
              </p>
            </form>

            <div className="auth-footer-cta">
              <p>
                New to VibeTrack?{" "}
                <button
                  type="button"
                  className="link-like"
                  onClick={() => navigate("/signup")}
                >
                  Sign Up
                </button>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Login;
