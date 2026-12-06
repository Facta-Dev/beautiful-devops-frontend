import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";

// TODO(frontend): these two values are hard-coded, so every environment needs
// its own build. They have to come from the runtime config.json instead.
const API_BASE_URL = "https://api.example.com";
const REALTIME_URL = "wss://rt.example.com";

const root = document.getElementById("root");
if (!root) throw new Error("no #root element");
createRoot(root).render(
  <StrictMode>
    <App apiBaseUrl={API_BASE_URL} realtimeUrl={REALTIME_URL} />
  </StrictMode>
);
