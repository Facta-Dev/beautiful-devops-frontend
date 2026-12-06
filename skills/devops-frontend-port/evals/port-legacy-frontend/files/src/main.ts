import { API_URL, REALTIME_URL, SENTRY_DSN } from "./config";

const root = document.getElementById("root");
if (!root) throw new Error("no #root element");

root.textContent = `API: ${API_URL} | Realtime: ${REALTIME_URL} | Sentry: ${SENTRY_DSN}`;
