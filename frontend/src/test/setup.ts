import "@testing-library/jest-dom/vitest";

// jsdom does not implement window.matchMedia, which Mantine uses to detect the
// system color scheme. Provide a minimal stub so components can render.
Object.defineProperty(window, "matchMedia", {
  writable: true,
  value: (query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  }),
});
