import React, { useState, useLayoutEffect } from "react";
import { FiUser, FiMail, FiLock, FiUserPlus } from "react-icons/fi";
import { useNavigate } from "react-router-dom";
import Header from "../components/Header";
import "./Auth.css";
import gsap from "gsap";
import { signupUser } from "../api/backend";

const Signup = () => {
  const [name, setName] = useState("");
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

  const getStrengthClass = (pass) => {
    if (pass.length < 6) return "weak";
    if (pass.length < 10 && /[A-Z]/.test(pass)) return "medium";
    if (pass.length >= 10 && /[A-Z]/.test(pass) && /[0-9]/.test(pass)) return "strong";
    return "weak";
  };

  const getStrengthText = (pass) => {
    const strength = getStrengthClass(pass);
    return strength.charAt(0).toUpperCase() + strength.slice(1);
  };

  const checkPasswordStrength = (pass) => {
    if (pass.length < 8) return "Password must be at least 8 characters";
    if (!/[A-Z]/.test(pass)) return "Password must contain an uppercase letter";
    if (!/[0-9]/.test(pass)) return "Password must contain a number";
    return null;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setMessage("");

    if (name.trim().length < 2) {
      setMessage("Name must be at least 2 characters");
      setMessageType("error");
      return;
    }

    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email)) {
      setMessage("Please enter a valid email");
      setMessageType("error");
      return;
    }

    const passwordError = checkPasswordStrength(password);
    if (passwordError) {
      setMessage(passwordError);
      setMessageType("error");
      return;
    }

    setIsLoading(true);

    try {
      const response = await signupUser(name, email, password);

      if (response.error) {
        setMessage(response.error);
        setMessageType("error");
      } else {
        setMessage("Signup successful. Redirecting to login...");
        setMessageType("success");
        setTimeout(() => navigate("/login"), 1500);
      }
    } catch {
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
            <h1 className="auth-title">Create account</h1>
            <p className="auth-subtitle">
              Start saving liked tracks and tracking mood trends.
            </p>

            <form className="auth-form" onSubmit={handleSubmit}>
              <div className="auth-field">
                <label className="auth-field-label" htmlFor="signup-name">
                  Full name
                </label>
                <div className="input-group">
                  <FiUser className="input-icon" aria-hidden="true" />
                  <input
                    id="signup-name"
                    type="text"
                    placeholder="Your name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="auth-field">
                <label className="auth-field-label" htmlFor="signup-email">
                  Email address
                </label>
                <div className="input-group">
                  <FiMail className="input-icon" aria-hidden="true" />
                  <input
                    id="signup-email"
                    type="email"
                    placeholder="you@example.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div className="auth-field">
                <label className="auth-field-label" htmlFor="signup-password">
                  Password
                </label>
                <div className="input-group">
                  <FiLock className="input-icon" aria-hidden="true" />
                  <input
                    id="signup-password"
                    type="password"
                    placeholder="8+ chars, uppercase & number"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                </div>
              </div>

              {password && (
                <div className="password-strength" aria-live="polite">
                  <div className={`strength-bar strength-${getStrengthClass(password)}`} />
                  <span className="strength-text">{getStrengthText(password)}</span>
                </div>
              )}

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
                    Signing up...
                  </>
                ) : (
                  <>
                    <FiUserPlus aria-hidden="true" />
                    Sign Up
                  </>
                )}
              </button>
            </form>

            <div className="auth-footer-cta">
              <p>
                Already have an account?{" "}
                <button
                  type="button"
                  className="link-like"
                  onClick={() => navigate("/login")}
                >
                  Log In
                </button>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Signup;
