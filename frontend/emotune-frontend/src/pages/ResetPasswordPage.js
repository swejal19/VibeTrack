import React, { useState, useEffect } from "react";
import { FiLock, FiArrowLeft } from "react-icons/fi";
import { useNavigate, useLocation } from "react-router-dom";
import Header from "../components/Header";
import { resetPassword } from "../api/backend";
import "./Auth.css";

const ResetPasswordPage = ({ email: initialEmail, token: initialToken }) => {
  const [email, setEmail] = useState(initialEmail || "");
  const [token, setToken] = useState(initialToken || "");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("");

  const navigate = useNavigate();
  const location = useLocation();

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

  useEffect(() => {
    if (!email || !token) {
      const params = new URLSearchParams(location.search);
      const urlEmail = params.get("email");
      const urlToken = params.get("token");
      if (urlEmail && urlToken) {
        setEmail(urlEmail);
        setToken(urlToken);
      } else {
        navigate("/forgot-password");
      }
    }
  }, [email, token, location, navigate]);

  const [isLoading, setIsLoading] = useState(false);
  const [confirmPassword, setConfirmPassword] = useState("");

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

    const strengthError = checkPasswordStrength(newPassword);
    if (strengthError) {
      setMessage(strengthError);
      setMessageType("error");
      return;
    }

    if (newPassword !== confirmPassword) {
      setMessage("Passwords do not match");
      setMessageType("error");
      return;
    }

    setIsLoading(true);
    const res = await resetPassword(email, token, newPassword);
    setIsLoading(false);

    if (res.error) {
      setMessage(res.error);
      setMessageType("error");
    } else {
      setMessage(res.message);
      setMessageType("success");
      setTimeout(() => navigate("/login"), 2000);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-page-full">
        <Header />

        <div className="auth-page-wrapper">
          <div className="auth-card">
            <h1 className="auth-title">Set new password</h1>
            <p className="auth-subtitle">
              Choose a strong password for your VibeTrack account.
            </p>

            <form className="auth-form" onSubmit={handleSubmit}>
              <div className="auth-field">
                <label className="auth-field-label" htmlFor="reset-new-password">
                  New password
                </label>
                <div className="input-group">
                  <FiLock className="input-icon" aria-hidden="true" />
                  <input
                    id="reset-new-password"
                    type="password"
                    placeholder="8+ chars, uppercase & number"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    required
                  />
                </div>
                {newPassword && (
                  <div className="password-strength" aria-live="polite">
                    <div
                      className={`strength-bar strength-${getStrengthClass(newPassword)}`}
                    />
                    <span className="strength-text">
                      {getStrengthText(newPassword)}
                    </span>
                  </div>
                )}
              </div>

              <div className="auth-field">
                <label
                  className="auth-field-label"
                  htmlFor="reset-confirm-password"
                >
                  Confirm new password
                </label>
                <div className="input-group">
                  <FiLock className="input-icon" aria-hidden="true" />
                  <input
                    id="reset-confirm-password"
                    type="password"
                    placeholder="Repeat new password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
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
                    Resetting...
                  </>
                ) : (
                  "Reset Password"
                )}
              </button>
            </form>

            <button
              type="button"
              className="back-to-login"
              onClick={() => navigate("/login")}
            >
              <FiArrowLeft aria-hidden="true" />
              Back to Login
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ResetPasswordPage;
