import React, { useRef, useState, useCallback } from "react";
import Webcam from "react-webcam";
import { getEmotion } from "../api/backend";
import "../App.css";
import { FiCamera, FiUpload, FiRotateCcw, FiX } from "react-icons/fi";

const ALLOWED_IMAGE_TYPES = ["image/jpeg", "image/jpg", "image/png", "image/webp"];
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;
const MAX_UPLOAD_DIMENSION = 1024;

const compressUploadedImage = (file) => {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("Could not read image file."));
    reader.onloadend = () => {
      const img = new Image();
      img.onerror = () => reject(new Error("Selected file is not a valid image."));
      img.onload = () => {
        let { width, height } = img;
        if (width > MAX_UPLOAD_DIMENSION || height > MAX_UPLOAD_DIMENSION) {
          const scale = MAX_UPLOAD_DIMENSION / Math.max(width, height);
          width = Math.round(width * scale);
          height = Math.round(height * scale);
        }
        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(img, 0, 0, width, height);
        resolve(canvas.toDataURL("image/jpeg", 0.85));
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  });
};

const WebcamFeed = ({ setEmotion, setProcessing, setImage, savedImage, setError }) => {
  const webcamRef = useRef(null);
  const [uploadedImage, setUploadedImage] = useState(null);
  const [isWebcamActive, setIsWebcamActive] = useState(false);

  const reportError = useCallback(
    (msg) => {
      if (setError) setError(msg);
    },
    [setError]
  );

  const resetFeed = () => {
    setUploadedImage(null);
    setIsWebcamActive(false);

    if (setImage) setImage(null);
    reportError(null);

    // Ensure no legacy raw face images remain persisted in localStorage.
    localStorage.removeItem("detectedImage");
    localStorage.removeItem("detectedEmotion");

    setEmotion(null);
    sessionStorage.removeItem("freshLogin");
  };

  const processImage = useCallback(
    async (imageSrc) => {
      setProcessing(true);
      reportError(null);
      setUploadedImage(imageSrc);
      if (setImage) setImage(imageSrc);

      try {
        const res = await getEmotion(imageSrc);
        if (res?.error) {
          setEmotion(null);
          localStorage.removeItem("detectedEmotion");
          reportError(res.error);
          return;
        }
        if (res?.emotion) {
          setEmotion(res.emotion);
        } else {
          setEmotion(null);
          reportError("No face detected. Try again with clearer lighting.");
        }
      } catch (err) {
        console.error("Error fetching emotion:", err);
        setEmotion(null);
        reportError("Emotion detection failed. Please try again.");
      } finally {
        setProcessing(false);
      }
    },
    [setEmotion, setProcessing, setImage, reportError]
  );

  const captureSnapshot = useCallback(() => {
    if (webcamRef.current) {
      const imageSrc = webcamRef.current.getScreenshot();
      if (imageSrc) {
        setIsWebcamActive(false);
        processImage(imageSrc);
      } else {
        reportError("Could not capture a snapshot from the camera.");
      }
    }
  }, [processImage, reportError]);

  const handleFileUpload = async (event) => {
    setIsWebcamActive(false);
    reportError(null);
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
      reportError("Please upload a JPEG, PNG, or WebP image.");
      return;
    }

    if (file.size > MAX_UPLOAD_BYTES) {
      reportError("Image must be 5 MB or smaller.");
      return;
    }

    try {
      const compressedDataUrl = await compressUploadedImage(file);
      processImage(compressedDataUrl);
    } catch (err) {
      reportError(err.message || "Could not process uploaded image.");
    }
  };

  const handleStartCamera = () => {
    reportError(null);
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      reportError("Camera access requires HTTPS or localhost in a supported browser.");
      return;
    }
    if (uploadedImage) {
      setUploadedImage(null);
      setEmotion(null);
    }
    setIsWebcamActive(true);
  };

  const handleCameraError = () => {
    setIsWebcamActive(false);
    reportError("Camera access denied or unavailable. You can upload a photo instead.");
  };

  return (
    <div className="webcam-feed">
      <div className="media-viewport">
        {isWebcamActive ? (
          <Webcam
            ref={webcamRef}
            screenshotFormat="image/jpeg"
            screenshotQuality={0.85}
            className="webcam"
            videoConstraints={{
              facingMode: "user",
              width: { ideal: 640 },
              height: { ideal: 480 },
            }}
            onUserMediaError={handleCameraError}
          />
        ) : uploadedImage ? (
          <img src={uploadedImage} alt="Captured or Uploaded" className="webcam" />
        ) : savedImage && !sessionStorage.getItem("freshLogin") ? (
          <img src={savedImage} alt="Saved Capture" className="webcam" />
        ) : (
          <div className="placeholder-box">
            <span className="placeholder-icon" aria-hidden="true">
              <FiCamera />
            </span>
            <p>Upload a photo or start your camera to detect your mood.</p>
          </div>
        )}
      </div>

      <div className="action-buttons-group">
        <input
          type="file"
          accept="image/jpeg,image/png,image/webp"
          id="fileUpload"
          onChange={handleFileUpload}
          style={{ display: "none" }}
          disabled={isWebcamActive}
        />

        <label
          htmlFor="fileUpload"
          className={`control-btn ${isWebcamActive ? "disabled" : ""}`}
          data-tip="Upload Photo"
        >
          <FiUpload aria-hidden="true" />
          <span className="control-btn-label">Upload</span>
        </label>

        {!isWebcamActive ? (
          <button
            type="button"
            className="control-btn is-primary"
            onClick={handleStartCamera}
            data-tip="Start Camera"
          >
            <FiCamera aria-hidden="true" />
            <span className="control-btn-label">Start Camera</span>
          </button>
        ) : (
          <>
            <button
              type="button"
              className="control-btn is-primary"
              onClick={captureSnapshot}
              data-tip="Capture Snapshot"
            >
              <FiCamera aria-hidden="true" />
              <span className="control-btn-label">Capture</span>
            </button>
            <button
              type="button"
              className="control-btn"
              onClick={resetFeed}
              data-tip="Cancel Camera"
              aria-label="Cancel Camera"
            >
              <FiX aria-hidden="true" />
            </button>
          </>
        )}

        {uploadedImage && !isWebcamActive && (
          <button
            type="button"
            className="control-btn"
            onClick={resetFeed}
            data-tip="Reset"
            aria-label="Reset photo"
          >
            <FiRotateCcw aria-hidden="true" />
          </button>
        )}
      </div>
    </div>
  );
};

export default WebcamFeed;
