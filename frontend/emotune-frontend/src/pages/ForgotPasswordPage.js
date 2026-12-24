import React, { useState, useEffect } from "react";
import { FiMail, FiArrowLeft } from "react-icons/fi";
import { useNavigate } from "react-router-dom";
import Header from "../components/Header";
import { forgotPassword } from "../api/backend";
import "./Auth.css";

const ForgotPasswordPage = () => {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("");
  const navigate = useNavigate();
  const [isLoading, setIsLoading] = useState(false);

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

  const handleSubmit = async (e) => {
    e.preventDefault();

    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email)) {
      setMessage("Please enter a valid email address");
      setMessageType("error");
      return;
    }

    setIsLoading(true);
    const res = await forgotPassword(email);
    setIsLoading(false);

    if (res.error) {
      setMessage(res.error);
      setMessageType("error");
    } else {
      setMessage(res.message);
      setMessageType("success");
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-page-full">
        <Header />

        <div className="auth-page-wrapper">
          <div className="auth-card">
            <h1 className="auth-title">Reset password</h1>
            <p className="auth-subtitle">
              Enter your email address to receive a one-time reset link.
            </p>

            <form className="auth-form" onSubmit={handleSubmit}>
              <div className="auth-field">
                <label className="auth-field-label" htmlFor="forgot-email">
                  Email address
                </label>
                <div className="input-group">
                  <FiMail className="input-icon" aria-hidden="true" />
                  <input
                    id="forgot-email"
                    type="email"
                    placeholder="you@example.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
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
                    Sending...
                  </>
                ) : (
                  "Send Reset Link"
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

export default ForgotPasswordPage;
