// The API URL is baked at build time from .env.production.
export const API_URL = import.meta.env.VITE_API_URL;
export const REALTIME_URL = "wss://rt.example.com";
export const SENTRY_DSN = "https://abc123@o456.ingest.sentry.io/789";
