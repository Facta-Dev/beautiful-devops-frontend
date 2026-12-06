// Build once, configure at runtime.
const raw = await fetch("/config.json").then((r) => r.json());
const config = ConfigSchema.parse(raw);
const sdk = createSdk({ baseUrl: config.apiBaseUrl });
