import { callable } from "@decky/api";

export type DeviceStatus = "connected" | "available" | "remembered";

/** One SIM from the connectivity report. `strength` is -1 (no signal) to 4. */
export interface Sim {
  name: string;
  networkType: string;
  strength: number;
}

/** A KDE Connect device, as built by the backend's snapshot model. */
export interface Device {
  id: string;
  name: string;
  /** KDE device type: "smartphone", "phone", "tablet", "laptop", "desktop", "tv", ... */
  type: string;
  status: DeviceStatus;
  battery: number | null;
  charging: boolean | null;
  sims: Sim[];
  /** Enabled state of the relevant plugins this device supports. */
  plugins: Record<string, boolean>;
  supportedPlugins: string[];
  loadedPlugins: string[];
  pairRequestedByPeer: boolean;
  pairRequested: boolean;
  verificationKey: string;
}

export interface Snapshot {
  daemon: "running" | "starting" | "stopped" | "desktop";
  announcedName: string;
  error: string | null;
  devices: Device[];
  /** Daemon restart count; present on `get_snapshot`, may be absent on helper events. */
  restarts?: number;
}

export type ToastKind = "notification" | "call" | "file" | "pairing";

export interface Toast {
  kind: ToastKind;
  title: string;
  body: string;
  /** Name of the device the toast came from, when known. */
  device: string | null;
  /** Phone app that posted a notification, when known. */
  app: string | null;
}

export interface Result {
  ok: boolean;
  error: string | null;
}

export interface Settings {
  enabled: boolean;
  startOnBoot: boolean;
  callToasts: boolean;
  fileToasts: boolean;
}

export type SettingKey = keyof Settings;

/** A run command from the device's `kdeconnect_runcommand` config. */
export interface Command {
  key: string;
  name: string;
  command: string;
}

export type PairAction = "request" | "accept" | "reject" | "unpair";

export const EVENTS = {
  snapshot: "snapshot",
  toast: "toast",
} as const;

export const getSnapshot = callable<[], Snapshot>("get_snapshot");
export const setEnabled = callable<[on: boolean], Result>("set_enabled");
export const isEnabled = callable<[], boolean>("is_enabled");
export const setPluginEnabled = callable<[dev: string, plugin: string, on: boolean], Result>(
  "set_plugin_enabled",
);
export const pair = callable<[dev: string, action: PairAction], Result>("pair");
export const getCommands = callable<[dev: string], Command[]>("get_commands");
export const addCommand = callable<[dev: string, name: string, command: string], Result>(
  "add_command",
);
export const removeCommand = callable<[dev: string, key: string], Result>("remove_command");
export const getIncomingPath = callable<[dev: string], string | null>("get_incoming_path");
export const setIncomingPath = callable<[dev: string, path: string], Result>("set_incoming_path");
export const setDeviceName = callable<[name: string], Result>("set_device_name");
export const getSettings = callable<[], Settings>("get_settings");
export const setSetting = callable<[key: SettingKey, value: boolean], Result>("set_setting");
export const restartDaemon = callable<[], Result>("restart_daemon");
export const getLogs = callable<[lines?: number], string[]>("get_logs");
