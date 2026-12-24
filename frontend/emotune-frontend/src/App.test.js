import { render, screen, waitFor, fireEvent } from "@testing-library/react";

jest.mock(
  "react-router-dom",
  () => {
    const React = require("react");
    const RouterCtx = React.createContext(null);
    const MemoryRouter = ({ initialEntries = ["/"], children }) => {
      const first = initialEntries[0];
      const [loc, setLoc] = React.useState(
        typeof first === "string"
          ? { pathname: first, search: "", hash: "", state: null }
          : first
      );
      const navigate = React.useCallback((to, opts = {}) => {
        if (typeof to === "string") {
          setLoc({ pathname: to, search: "", hash: "", state: opts.state || null });
        }
      }, []);
      return React.createElement(
        RouterCtx.Provider,
        { value: { loc, navigate } },
        children
      );
    };
    const useLocation = () => React.useContext(RouterCtx).loc;
    const useNavigate = () => React.useContext(RouterCtx).navigate;
    const Navigate = ({ to, replace, state }) => {
      const { navigate } = React.useContext(RouterCtx);
      React.useEffect(() => {
        navigate(to, { replace, state });
      }, [to, replace, state, navigate]);
      return null;
    };
    const Routes = ({ children }) => {
      const { loc } = React.useContext(RouterCtx);
      const items = React.Children.toArray(children);
      const match = items.find((el) => el.props?.path === loc.pathname);
      return match ? match.props.element : null;
    };
    const Route = () => null;
    return { MemoryRouter, Routes, Route, Navigate, useNavigate, useLocation };
  },
  { virtual: true }
);

jest.mock("axios", () => ({
  defaults: { withCredentials: true },
  interceptors: { response: { use: jest.fn() } },
  post: jest.fn(),
}));

import { MemoryRouter, Routes, Route, useLocation } from "react-router-dom";

import { resolvePhotoUrl } from "./api/backend";
import EmotionDisplay, { formatEmotion } from "./components/EmotionDisplay";
import MusicSection from "./components/MusicSection";
import Header from "./components/Header";
import ProtectedRoute from "./components/ProtectedRoute";
import { AuthProvider, getSafeRedirectPath } from "./context/AuthContext";

beforeAll(() => {
  jest.spyOn(window.HTMLMediaElement.prototype, "pause").mockImplementation(() => {});
  jest.spyOn(window.HTMLMediaElement.prototype, "load").mockImplementation(() => {});
});

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
});

afterEach(() => {
  jest.clearAllMocks();
});

const LocationDisplay = () => {
  const loc = useLocation();
  return (
    <div data-testid="location">
      {loc.pathname}
      {loc.state?.from?.pathname ? `|from:${loc.state.from.pathname}` : ""}
    </div>
  );
};

const renderWithAuth = (initialEntries, element) =>
  render(
    <AuthProvider>
      <MemoryRouter initialEntries={initialEntries}>{element}</MemoryRouter>
    </AuthProvider>
  );

const seedAuth = () => {
  localStorage.setItem("token", "test-jwt-token");
  localStorage.setItem(
    "user",
    JSON.stringify({ id: 1, name: "Test User", email: "test@example.com" })
  );
};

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

test("MusicSection handles missing preview and artwork gracefully", async () => {
  jest.spyOn(global, "fetch").mockResolvedValue({
    ok: true,
    json: async () => ({
      emotion: "happy",
      language: "hindi",
      source: "itunes",
      tracks: [
        {
          id: "itunes:111",
          source: "itunes",
          name: "Sunny Day",
          artist: "Demo Artist",
          image: "",
          preview: null,
          url: "https://music.apple.com/us/album/sunny-day/111",
        },
      ],
    }),
  });

  render(<MusicSection emotion="happy" />);

  await waitFor(() => expect(screen.getByText("Sunny Day")).toBeInTheDocument());
  expect(screen.getByRole("button", { name: /Open in Apple Music/i })).toBeInTheDocument();
  expect(screen.queryByTitle(/Play 30s preview/i)).not.toBeInTheDocument();
  expect(screen.getByAltText("Sunny Day")).toHaveAttribute("src", "/default-album.png");
});

test("MusicSection renders preview button and empty/error states", async () => {
  const fetchSpy = jest.spyOn(global, "fetch").mockResolvedValueOnce({
    ok: true,
    json: async () => ({
      emotion: "sad",
      language: "all",
      source: "itunes",
      tracks: [
        {
          id: "itunes:222",
          source: "itunes",
          name: "Evening Rain",
          artist: "Singer",
          image: "https://is1-ssl.mzstatic.com/image/thumb/600x600bb.jpg",
          preview: "https://audio-ssl.itunes.apple.com/preview.m4a",
          url: "https://music.apple.com/us/album/evening-rain/222",
        },
      ],
    }),
  });

  const { unmount } = render(<MusicSection emotion="sad" />);
  await waitFor(() => expect(screen.getByText("Evening Rain")).toBeInTheDocument());
  expect(screen.getByTitle(/Play 30s preview/i)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Open in Apple Music/i })).toBeInTheDocument();
  unmount();

  fetchSpy.mockResolvedValueOnce({
    ok: true,
    json: async () => ({ emotion: "fear", language: "all", source: "itunes", tracks: [] }),
  });
  render(<MusicSection emotion="fear" />);
  await waitFor(() => expect(screen.getByText(/No songs found/i)).toBeInTheDocument());
});

test("Header shows Login and Sign Up on / when logged out", () => {
  renderWithAuth(["/"], <Header />);
  expect(screen.getByRole("button", { name: /^Login$/i })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /^Sign Up$/i })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Profile/i })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Logout/i })).not.toBeInTheDocument();
});

test("Header shows only Logout on / when logged in and logout redirects to /", () => {
  seedAuth();
  localStorage.setItem("theme", "dark");

  renderWithAuth(
    ["/"],
    <>
      <Header />
      <LocationDisplay />
    </>
  );

  expect(screen.getByRole("button", { name: /Logout/i })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /^Login$/i })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /^Sign Up$/i })).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: /Logout/i }));

  expect(localStorage.getItem("token")).toBeNull();
  expect(localStorage.getItem("user")).toBeNull();
  expect(localStorage.getItem("theme")).toBe("dark");
  expect(screen.getByTestId("location")).toHaveTextContent("/");
  expect(screen.getByRole("button", { name: /^Login$/i })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /^Sign Up$/i })).toBeInTheDocument();
});

test("Header shows Home, Profile, and Logout on /vibetrack when logged in", () => {
  seedAuth();
  renderWithAuth(["/vibetrack"], <Header />);
  expect(screen.getByRole("button", { name: /Home/i })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Profile/i })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Logout/i })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /^Login$/i })).not.toBeInTheDocument();
});

test("Header shows Back and Logout on /profile and Back navigates to /vibetrack", () => {
  seedAuth();
  renderWithAuth(
    ["/profile"],
    <>
      <Header />
      <LocationDisplay />
    </>
  );
  expect(screen.getByRole("button", { name: /Back/i })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Logout/i })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Home/i })).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: /Back/i }));
  expect(screen.getByTestId("location")).toHaveTextContent("/vibetrack");
});

test("Header shows Home on /login when logged out", () => {
  renderWithAuth(["/login"], <Header />);
  expect(screen.getByRole("button", { name: /Home/i })).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /Logout/i })).not.toBeInTheDocument();
});

test("ProtectedRoute preserves destination on redirect and clears malformed user", () => {
  localStorage.setItem("token", "bad-token");
  localStorage.setItem("user", "{not-json");

  renderWithAuth(
    ["/profile"],
    <Routes>
      <Route path="/login" element={<LocationDisplay />} />
      <Route
        path="/profile"
        element={
          <ProtectedRoute>
            <div>Protected Profile</div>
          </ProtectedRoute>
        }
      />
    </Routes>
  );

  expect(screen.getByTestId("location")).toHaveTextContent("/login|from:/profile");
  expect(localStorage.getItem("token")).toBeNull();
  expect(localStorage.getItem("user")).toBeNull();
});

test("getSafeRedirectPath allows internal app paths and blocks unsafe or auth loops", () => {
  expect(getSafeRedirectPath({ from: { pathname: "/profile" } })).toBe("/profile");
  expect(getSafeRedirectPath({ from: { pathname: "/vibetrack", search: "?tab=1" } })).toBe("/vibetrack?tab=1");
  expect(getSafeRedirectPath({ from: { pathname: "/login" } })).toBe("/vibetrack");
  expect(getSafeRedirectPath({ from: { pathname: "/signup" } })).toBe("/vibetrack");
  expect(getSafeRedirectPath({ from: { pathname: "//evil.com" } })).toBe("/vibetrack");
  expect(getSafeRedirectPath({ from: { pathname: "https://evil.com" } })).toBe("/vibetrack");
  expect(getSafeRedirectPath(null)).toBe("/vibetrack");
});

test("MusicSection renders Like button outside bottom song actions", async () => {
  jest.spyOn(global, "fetch").mockResolvedValueOnce({
    ok: true,
    json: async () => ({
      emotion: "happy",
      language: "all",
      source: "itunes",
      tracks: [
        {
          id: "itunes:333",
          source: "itunes",
          name: "Good Vibes",
          artist: "Card Artist",
          image: "https://is1-ssl.mzstatic.com/image/thumb/600x600bb.jpg",
          preview: "https://audio-ssl.itunes.apple.com/preview.m4a",
          url: "https://music.apple.com/us/album/good-vibes/333",
        },
      ],
    }),
  });

  render(<MusicSection emotion="happy" />);
  await waitFor(() => expect(screen.getByText("Good Vibes")).toBeInTheDocument());

  const likeBtn = screen.getByRole("button", { name: /Like Good Vibes/i });
  const playBtn = screen.getByTitle(/Play 30s preview/i);
  const openBtn = screen.getByRole("button", { name: /Open in Apple Music/i });
  const card = likeBtn.closest(".song-card");
  const actions = playBtn.closest(".song-actions");

  expect(card).toContainElement(likeBtn);
  expect(actions).not.toContainElement(likeBtn);
  expect(actions).toContainElement(playBtn);
  expect(actions).toContainElement(openBtn);
});

test("MusicSection keeps play/pause button visible across AbortError switch, pause, and ended", async () => {
  jest.spyOn(global, "fetch").mockResolvedValueOnce({
    ok: true,
    json: async () => ({
      emotion: "happy",
      language: "all",
      source: "itunes",
      tracks: [
        {
          id: "itunes:trackA",
          source: "itunes",
          name: "Track Alpha",
          artist: "Artist A",
          image: "https://is1-ssl.mzstatic.com/image/thumb/600x600bb.jpg",
          preview: "https://audio-ssl.itunes.apple.com/alpha.m4a",
          url: "https://music.apple.com/us/album/alpha/1",
        },
        {
          id: "itunes:trackB",
          source: "itunes",
          name: "Track Beta",
          artist: "Artist B",
          image: "https://is1-ssl.mzstatic.com/image/thumb/600x600bb.jpg",
          preview: "https://audio-ssl.itunes.apple.com/beta.m4a",
          url: "https://music.apple.com/us/album/beta/2",
        },
      ],
    }),
  });

  const abortErr = Object.assign(new Error("The play() request was interrupted"), {
    name: "AbortError",
  });
  let callCount = 0;
  jest.spyOn(window.HTMLMediaElement.prototype, "play").mockImplementation(() => {
    callCount += 1;
    if (callCount === 1) return Promise.reject(abortErr);
    return Promise.resolve();
  });
  jest.spyOn(window.HTMLMediaElement.prototype, "pause").mockImplementation(() => {});
  jest.spyOn(window.HTMLMediaElement.prototype, "load").mockImplementation(() => {});

  const { container } = render(<MusicSection emotion="happy" />);
  await waitFor(() => expect(screen.getByText("Track Alpha")).toBeInTheDocument());

  // AbortError must NOT hide Track Alpha's play button.
  fireEvent.click(screen.getByRole("button", { name: /Play preview of Track Alpha/i }));
  await waitFor(() => {
    expect(screen.getByRole("button", { name: /Play preview of Track Alpha/i })).toBeInTheDocument();
  });

  // Playing Track Beta shows Pause icon; empty-src error event must NOT hide it.
  fireEvent.click(screen.getByRole("button", { name: /Play preview of Track Beta/i }));
  await waitFor(() => {
    expect(screen.getByRole("button", { name: /Pause preview of Track Beta/i })).toBeInTheDocument();
  });

  const audioEl = container.querySelector("audio");
  fireEvent.error(audioEl);
  expect(screen.getByRole("button", { name: /Pause preview of Track Beta/i })).toBeInTheDocument();

  // Pause restores Play icon.
  fireEvent.click(screen.getByRole("button", { name: /Pause preview of Track Beta/i }));
  expect(screen.getByRole("button", { name: /Play preview of Track Beta/i })).toBeInTheDocument();

  // Natural end event restores Play icon cleanly.
  fireEvent.click(screen.getByRole("button", { name: /Play preview of Track Beta/i }));
  await waitFor(() => {
    expect(screen.getByRole("button", { name: /Pause preview of Track Beta/i })).toBeInTheDocument();
  });
  fireEvent.ended(audioEl);
  expect(screen.getByRole("button", { name: /Play preview of Track Beta/i })).toBeInTheDocument();
});
