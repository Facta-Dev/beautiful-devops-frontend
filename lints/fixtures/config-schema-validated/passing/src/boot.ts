// Build once, configure at runtime.
const raw = await fetch("/config.json", { cache: "no-store" }).then((r) => r.json());
const config = ConfigSchema.strict().parse(raw);   // fail fast on invalid config
const sdk = createSdk({ baseUrl: config.apiBaseUrl, clientInfo: `web/${config.build.version}` });
