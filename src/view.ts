// Pure view logic. No React or Decky imports, so vitest can run it in node.
import type { Device, DeviceStatus, Sim, Snapshot } from "./api";

/** Breeze icon names used by the plugin (see icons.tsx). */
export type IconName =
  | "preferences-desktop-notification"
  | "edit-select"
  | "edit-paste"
  | "audio-volume-high"
  | "system-run"
  | "media-playback-pause"
  | "preferences-system-power-management"
  | "network-wireless"
  | "folder-network"
  | "call-start"
  | "smartphone"
  | "tablet"
  | "computer-laptop"
  | "computer"
  | "video-television";

export type Warning = { kind: "stopped" } | { kind: "pairing"; dev: Device };

const byName = (a: Device, b: Device) =>
  a.name.localeCompare(b.name, undefined, { sensitivity: "base" });

/** Groups devices into KDE Connect's three sections, each sorted by name. */
export function byStatus(devices: Device[]): Record<DeviceStatus, Device[]> {
  const out: Record<DeviceStatus, Device[]> = { connected: [], available: [], remembered: [] };
  for (const d of devices) out[d.status]?.push(d);
  out.connected.sort(byName);
  out.available.sort(byName);
  out.remembered.sort(byName);
  return out;
}

/** "80%", "80% (Charging)", or null when the device reports no battery. */
export function batteryLabel(d: Device): string | null {
  if (d.battery == null) return null;
  return d.charging ? `${d.battery}% (Charging)` : `${d.battery}%`;
}

/** "SIM 1: LTE", or "SIM 1: No signal" when strength is below 0. */
export function simLabel(s: Sim): string {
  return `${s.name}: ${s.strength < 0 ? "No signal" : s.networkType}`;
}

const DEVICE_ICONS: Record<string, IconName> = {
  smartphone: "smartphone",
  phone: "smartphone",
  tablet: "tablet",
  laptop: "computer-laptop",
  desktop: "computer",
  tv: "video-television",
};

/** Breeze icon for a KDE device type; unknown types fall back to smartphone. */
export function deviceIcon(type: string): IconName {
  return Object.prototype.hasOwnProperty.call(DEVICE_ICONS, type) ? DEVICE_ICONS[type] : "smartphone";
}

/**
 * Warning lines for the Quick Access panel: the daemon stopped (only while the
 * plugin is enabled), then one line per device asking to pair.
 */
export function panelWarnings(s: Snapshot, enabled: boolean): Warning[] {
  if (s.daemon === "desktop") return [];
  const out: Warning[] = [];
  if (enabled && s.daemon === "stopped") out.push({ kind: "stopped" });
  for (const dev of s.devices) if (dev.pairRequestedByPeer) out.push({ kind: "pairing", dev });
  return out;
}

/** The snapshot's device with this id, or undefined (no snapshot yet, or the device is gone). */
export function deviceById(s: Snapshot | null, id: string): Device | undefined {
  return s?.devices.find((d) => d.id === id);
}

/** The device with this id, when it is in the snapshot and connected. */
export function connectedDevice(s: Snapshot | null, id: string): Device | null {
  const dev = deviceById(s, id);
  return dev && dev.status === "connected" ? dev : null;
}

/**
 * The page's device entries: connected devices by name, then each device whose
 * section is open but is no longer connected (from the snapshot, else as last
 * seen), so its route keeps an entry that says it is gone.
 */
export function sidebarDevices(
  s: Snapshot | null,
  open: Iterable<string>,
  lastSeen: ReadonlyMap<string, Device>,
): Device[] {
  const out = s ? byStatus(s.devices).connected : [];
  for (const id of open) {
    if (out.some((d) => d.id === id)) continue;
    const d = deviceById(s, id) ?? lastSeen.get(id);
    if (d) out.push(d);
  }
  return out;
}

/** Sidebar pages: the non-empty groups in order, one "separator" between each (MoonDeck's layout). */
export function withSeparators<T>(groups: T[][]): (T | "separator")[] {
  return groups
    .filter((g) => g.length > 0)
    .flatMap((g, i) => (i === 0 ? g : ["separator" as const, ...g]));
}
