import { render, screen } from "@testing-library/react";

jest.mock("axios", () => ({
  defaults: { withCredentials: true },
  interceptors: { response: { use: jest.fn() } },
  post: jest.fn(),
}));

import { resolvePhotoUrl } from "./api/backend";
import EmotionDisplay, { formatEmotion } from "./components/EmotionDisplay";

test("formatEmotion capitalizes mood names", () => {
  expect(formatEmotion("happy")).toBe("Happy");
  expect(formatEmotion("")).toBe("");
  expect(formatEmotion(null)).toBe("");
});

test("EmotionDisplay renders detected emotion", () => {
  render(<EmotionDisplay emotion="happy" isProcessing={false} />);
  expect(screen.getByText(/Current Vibe/i)).toBeInTheDocument();
  expect(screen.getByText(/Happy/i)).toBeInTheDocument();
});

test("resolvePhotoUrl preserves Cloudinary HTTPS URLs", () => {
  const cloudUrl = "https://res.cloudinary.com/demo/image/upload/v1/avatar.jpg";
  expect(resolvePhotoUrl(cloudUrl)).toBe(cloudUrl);
  expect(resolvePhotoUrl("")).toBe("");
});
