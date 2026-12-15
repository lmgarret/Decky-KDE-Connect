export const ROUTES = {
  device: "/kde-connect/device/:id",
  plugins: "/kde-connect/plugins/:id",
  devices: "/kde-connect/devices",
  settings: "/kde-connect/settings",
} as const;

export const devicePath = (id: string) => `/kde-connect/device/${encodeURIComponent(id)}`;
export const pluginsPath = (id: string) => `/kde-connect/plugins/${encodeURIComponent(id)}`;
