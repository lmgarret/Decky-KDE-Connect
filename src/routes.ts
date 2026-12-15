const BASE = "/kde-connect";
const DEVICE = `${BASE}/device/`;

/** The plugin's one routed screen; each sidebar section has its own path under it. */
export const ROUTES = {
  root: BASE,
  devices: `${BASE}/devices`,
  settings: `${BASE}/settings`,
  troubleshooting: `${BASE}/troubleshooting`,
} as const;

/** A paired device's sidebar section. */
export const devicePath = (id: string) => `${DEVICE}${encodeURIComponent(id)}`;
