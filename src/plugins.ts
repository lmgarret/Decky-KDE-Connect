// KDE Connect plugins shown in the UI. Names and descriptions are KDE Connect's own
// (released 23.08 to 25.04; descriptions as in 24.12.3).
import type { IconName } from "./view";

export type PluginId =
  | "kdeconnect_notifications"
  | "kdeconnect_mousepad"
  | "kdeconnect_clipboard"
  | "kdeconnect_systemvolume"
  | "kdeconnect_runcommand"
  | "kdeconnect_pausemusic"
  | "kdeconnect_battery"
  | "kdeconnect_connectivity_report"
  | "kdeconnect_share"
  | "kdeconnect_telephony";

export interface PluginInfo {
  name: string;
  description: string;
  icon: IconName;
}

/** Same ids and order as the backend's RELEVANT_PLUGINS. */
export const RELEVANT_PLUGINS: PluginId[] = [
  "kdeconnect_notifications",
  "kdeconnect_mousepad",
  "kdeconnect_clipboard",
  "kdeconnect_systemvolume",
  "kdeconnect_runcommand",
  "kdeconnect_pausemusic",
  "kdeconnect_battery",
  "kdeconnect_connectivity_report",
  "kdeconnect_share",
  "kdeconnect_telephony",
];

export const PLUGIN_INFO: Record<PluginId, PluginInfo> = {
  kdeconnect_notifications: {
    name: "Receive notifications",
    description: "Show device's notifications on this computer and keep them in sync",
    icon: "preferences-desktop-notification",
  },
  kdeconnect_mousepad: {
    name: "Virtual input",
    description: "Use your phone as a touchpad and keyboard",
    icon: "edit-select",
  },
  kdeconnect_clipboard: {
    name: "Clipboard",
    description: "Share the clipboard between devices",
    icon: "edit-paste",
  },
  kdeconnect_systemvolume: {
    name: "System volume",
    description: "Control the system volume from your phone",
    icon: "audio-volume-high",
  },
  kdeconnect_runcommand: {
    name: "Run commands",
    description: "Execute console commands remotely",
    icon: "system-run",
  },
  kdeconnect_pausemusic: {
    name: "Pause media during calls",
    description: "Pause music/videos during a phone call",
    icon: "media-playback-pause",
  },
  kdeconnect_battery: {
    name: "Battery monitor",
    description: "Show your phone battery next to your computer battery",
    icon: "preferences-system-power-management",
  },
  kdeconnect_connectivity_report: {
    name: "Connectivity monitor",
    description: "Show your phone's network signal strength",
    icon: "network-wireless",
  },
  kdeconnect_share: {
    name: "Share and receive",
    description: "Receive and send files, URLs or plain text easily",
    icon: "folder-network",
  },
  kdeconnect_telephony: {
    name: "Telephony integration",
    description: "Show notifications for incoming calls",
    icon: "call-start",
  },
};

/** The device page's Controls group, in order. */
export const CONTROLS: PluginId[] = [
  "kdeconnect_notifications",
  "kdeconnect_mousepad",
  "kdeconnect_clipboard",
  "kdeconnect_systemvolume",
  "kdeconnect_runcommand",
];

export function isPluginId(id: string): id is PluginId {
  return Object.prototype.hasOwnProperty.call(PLUGIN_INFO, id);
}
