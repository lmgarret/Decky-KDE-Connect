/*
 * Icons.
 *
 * The Breeze icons below come from KDE's breeze-icons repository
 * (https://invent.kde.org/frameworks/breeze-icons, branch master), copyright
 * the KDE Visual Design Group, licensed under the GNU LGPL version 3 (LGPL-3.0).
 * Path data and viewBox are unchanged; Inkscape metadata and the ColorScheme
 * style blocks were removed and every shape is filled with currentColor.
 *
 *   preferences-desktop-notification     actions/16/notifications.svg (the plain icon is a
 *                                        coloured 32px one; its -symbolic variant links to this)
 *   edit-select                          actions/16/edit-select.svg
 *   audio-volume-high                    status/16/audio-volume-high.svg
 *   system-run                           actions/16/system-run.svg
 *   media-playback-pause                 actions/16/media-playback-pause.svg
 *   preferences-system-power-management  preferences/22/preferences-system-power-management.svg
 *                                        (coloured only; reduced here to one currentColor shape:
 *                                        the circle with the bolt cut out)
 *   network-wireless                     devices/16/network-wireless-connected-100.svg (link target)
 *   folder-network                       places/16/folder-network.svg
 *   call-start                           actions/16/call-start.svg
 *   smartphone                           devices/16/smartphone.svg
 *   tablet                               devices/16/tablet.svg
 *   computer-laptop                      devices/16/computer-laptop.svg
 *   computer                             devices/16/computer.svg
 *   video-television                     devices/22/video-television.svg (no 16px version)
 *
 * BatteryIcon and SignalIcon are drawn here, after docs/prototypes/kde-connect-ui.html.
 */
import type { CSSProperties } from "react";
import { PLUGIN_INFO, isPluginId } from "./plugins";
import { deviceIcon, type IconName } from "./view";

type Size = number | string;

interface Glyph {
  viewBox: string;
  paths: { d: string; evenodd?: boolean }[];
}

const BREEZE: Record<IconName, Glyph> = {
  "preferences-desktop-notification": {
    viewBox: "0 0 16 16",
    paths: [
      {
        d: "m8 2a1 1 0 0 0-1 1 1 1 0 0 0 0.0136719 0.1699219 3 3 0 0 0-2.0136719 2.8300781c0 1.8678453-0.6644936 2.6644936-2 4v1h10v-1c-1.335506-1.3355064-2-2.1321547-2-4a3 3 0 0 0-2.015625-2.8300781 1 1 0 0 0 0.015625-0.1699219 1 1 0 0 0-1-1zm0 2a2 2 0 0 1 2 2c0 1.7602592 0.64782 2.8885679 1.638672 4h-1.638672-4-1.6386719c0.9908518-1.1114321 1.6386719-2.2397408 1.6386719-4a2 2 0 0 1 2-2zm-1.4121094 8a1.5 1.5 0 0 0-0.0878906 0.5 1.5 1.5 0 0 0 1.5 1.5 1.5 1.5 0 0 0 1.5-1.5 1.5 1.5 0 0 0-0.0878906-0.5h-2.8242188z",
      },
    ],
  },
  "edit-paste": {
    viewBox: "0 0 16 16",
    paths: [{ d: "m6 1v1h-3v13h10v-13h-3v-1zm1 1h2v1h-2zm-3 1h2v1h4v-1h2v11h-8z" }],
  },
  "edit-select": {
    viewBox: "0 0 16 16",
    paths: [
      {
        d: "m4.75 2c-.393 0-.75.357-.75.75 0 .393.357.75.75.75.393 0 .75-.357.75-.75 0-.393-.357-.75-.75-.75m.75 2.25l.005 9.75 2.995-4h4.5z",
      },
    ],
  },
  "audio-volume-high": {
    viewBox: "0 0 16 16",
    paths: [
      { d: "m8 2-4 4v4l4 4h1v-12z" },
      { d: "m2 6v4h1v-4z" },
      {
        d: "m10.128906 4.615234-.3300779.988282a3 3 0 0 1 1.2011719 2.396484 3 3 0 0 1 -1.2011719 2.396484l.3281249.984375a4 4 0 0 0 1.873047-3.380859 4 4 0 0 0 -1.871094-3.384766z",
      },
      {
        d: "m9.9453125 2.332031-.1679687 1a5 5 0 0 1 3.2226562 4.667969 5 5 0 0 1 -3.2207031 4.671875l.1660156.998047a6 6 0 0 0 4.0546875-5.669922 6 6 0 0 0 -4.0546875-5.667969z",
      },
    ],
  },
  "system-run": {
    viewBox: "0 0 16 16",
    paths: [{ d: "m 2,2 0,12 11,0 0,-1 -10,0 0,-8 10,0 0,8 0,1 1,0 L 14,2 3,2 Z m 4,4 0,6 4,-3 z" }],
  },
  "media-playback-pause": {
    viewBox: "0 0 16 16",
    paths: [{ d: "m2 2v12h4v-12zm8 0v12h4v-12z" }],
  },
  "preferences-system-power-management": {
    viewBox: "0 0 22 22",
    paths: [
      {
        d: "m11 2a9 9 0 0 0-9 9 9 9 0 0 0 9 9 9 9 0 0 0 9-9 9 9 0 0 0-9-9zm1 3v4l-.25 1h2.25l-4 7v-5l.25-1h-2.25z",
        evenodd: true,
      },
    ],
  },
  "network-wireless": {
    viewBox: "0 0 16 16",
    paths: [
      {
        d: "M 8 2 C 5.1217226 2 2.4471588 2.8167177 0.16796875 4.2109375 L 0.79882812 4.9980469 C 2.902248 3.7369058 5.3590869 3 8 3 C 10.640918 3 13.097755 3.7369049 15.201172 4.9980469 L 15.832031 4.2109375 C 13.552841 2.8167214 10.878283 2 8 2 z M 8 5 C 5.8435991 5 3.8425681 5.6235825 2.1484375 6.6875 L 2.7792969 7.4726562 C 4.2984285 6.5437457 6.0817927 6 8 6 C 9.9182124 6 11.701572 6.5437532 13.220703 7.4726562 L 13.851562 6.6875 C 12.157435 5.623599 10.156407 5 8 5 z M 8 8 C 6.5661803 8 5.2366865 8.428369 4.1289062 9.1621094 L 4.7597656 9.9492188 C 5.693648 9.3502154 6.8034854 9 8 9 C 9.1965141 9 10.306354 9.3502173 11.240234 9.9492188 L 11.871094 9.1621094 C 10.763314 8.4283753 9.4338257 8 8 8 z M 8 11 A 1.5 1.5 0 0 0 6.5 12.5 A 1.5 1.5 0 0 0 8 14 A 1.5 1.5 0 0 0 9.5 12.5 A 1.5 1.5 0 0 0 8 11 z",
      },
    ],
  },
  "folder-network": {
    viewBox: "0 0 16 16",
    paths: [
      {
        d: "M 8 2 C 4.7 2 2 4.7 2 8 C 2 11.3 4.7 14 8 14 C 11.3 14 14 11.3 14 8 C 14 4.7 11.3 2 8 2 z M 8 3 C 11 3 13 5 13 8 C 13 11 11 13 8 13 C 5 13 3 11 3 8 C 3 5 5 3 8 3 z M 9.5 5 A 1 1 0 0 0 8.5 6 A 1 1 0 0 0 9.5 7 A 1 1 0 0 0 10.5 6 A 1 1 0 0 0 9.5 5 z M 7.5 6.5 A 0.5 0.5 0 0 0 7 7 A 0.5 0.5 0 0 0 7.5 7.5 A 0.5 0.5 0 0 0 8 7 A 0.5 0.5 0 0 0 7.5 6.5 z M 5.5 7 A 1 1 0 0 0 4.5 8 A 1 1 0 0 0 5.5 9 A 1 1 0 0 0 6.5 8 A 1 1 0 0 0 5.5 7 z M 7.5 8.5 A 0.5 0.5 0 0 0 7 9 A 0.5 0.5 0 0 0 7.5 9.5 A 0.5 0.5 0 0 0 8 9 A 0.5 0.5 0 0 0 7.5 8.5 z M 9.5 9 A 1 1 0 0 0 8.5 10 A 1 1 0 0 0 9.5 11 A 1 1 0 0 0 10.5 10 A 1 1 0 0 0 9.5 9 z",
      },
    ],
  },
  "call-start": {
    viewBox: "0 0 16 16",
    paths: [
      {
        d: "M 3.4882812 2.0019531 C 3.2034307 2.0278481 2.9960938 2.2363281 2.9960938 2.2363281 L 2.4667969 2.765625 L 2.1660156 3.0664062 C 1.7230956 4.7997962 2.1655238 6.7084425 3.5273438 8.0703125 L 7.9296875 12.472656 C 9.2917475 13.834716 11.200194 14.276904 12.933594 13.833984 L 13.234375 13.533203 L 13.763672 13.003906 C 13.763672 13.003906 14.294022 12.473709 13.763672 11.943359 L 11.484375 9.6621094 C 10.954035 9.1317694 10.423828 9.6621094 10.423828 9.6621094 L 10.158203 9.9277344 C 9.7174831 10.368444 9.0071062 10.368444 8.5664062 9.9277344 L 6.0722656 7.4335938 C 5.6315656 6.9928938 5.6315456 6.2825169 6.0722656 5.8417969 L 6.3378906 5.5761719 C 6.3378906 5.5761719 6.8682206 5.045965 6.3378906 4.515625 L 4.0566406 2.2363281 C 3.8577631 2.0374544 3.6591916 1.9864161 3.4882812 2.0019531 z",
      },
    ],
  },
  smartphone: {
    viewBox: "0 0 16 16",
    paths: [
      {
        d: "m6 2c-0.96855 0-2 1.0314-2 2v8c0 0.96855 1.0314 2 2 2h4c0.96855 0 2-1.0314 2-2v-8c0-0.96855-1.0314-2-2-2h-4zm0 1h4c0.56208 0 1 0.43788 1 1v8c0 0.56208-0.43788 1-1 1h-4c-0.56208 0-1-0.43788-1-1v-8c0-0.56208 0.43788-1 1-1zm0.5 1a0.5 0.5 0 0 0-0.5 0.5 0.5 0.5 0 0 0 0.5 0.5 0.5 0.5 0 0 0 0.5-0.5 0.5 0.5 0 0 0-0.5-0.5zm0 7c-0.277 0-0.5 0.223-0.5 0.5s0.223 0.5 0.5 0.5h3c0.277 0 0.5-0.223 0.5-0.5s-0.223-0.5-0.5-0.5h-3z",
      },
    ],
  },
  tablet: {
    viewBox: "0 0 16 16",
    paths: [{ d: "m 0,2 0,12 16,0 0,-12 z m 3,2 10,0 0,8 -10,0 z M 1,7 2,7 2,9 1,9 Z m 13,0 1,0 0,2 -1,0 z" }],
  },
  "computer-laptop": {
    viewBox: "0 0 16 16",
    paths: [
      {
        d: "M 3 4 L 3 11 L 2 11 C 2 11.554 2.446 12 3 12 L 13 12 C 13.554 12 14 11.554 14 11 L 13 11 L 13 4 L 3 4 z M 4 5 L 12 5 L 12 10 L 4 10 L 4 5 z",
      },
    ],
  },
  computer: {
    viewBox: "0 0 16 16",
    paths: [
      {
        d: "M 2 3 L 2 11 L 7 11 L 7 12 L 5 12 L 5 13 L 11 13 L 11 12 L 9 12 L 9 11 L 14 11 L 14 3 L 2 3 z M 3 4 L 13 4 L 13 10 L 3 10 L 3 4 z",
      },
    ],
  },
  "video-television": {
    viewBox: "0 0 22 22",
    paths: [
      {
        d: "m 2,4 0,12 1,0 7,-5e-6 L 10,17 l -3,0 0,1 8,0 0,-1 -3,0 0,-1.000005 7,-3.5e-5 1,0 0,-12 -1,0 L 3,4 Z m 1,1 16,-4e-5 0,10 L 3,15 Z",
      },
    ],
  },
};

interface SizeProps {
  size?: Size;
  style?: CSSProperties;
}

/** Any Breeze icon by name. */
export function Icon({ name, size = "1em", style }: { name: IconName } & SizeProps) {
  const g = BREEZE[name];
  return (
    <svg
      viewBox={g.viewBox}
      width={size}
      height={size}
      fill="currentColor"
      style={{ flex: "0 0 auto", ...style }}
      aria-hidden="true"
    >
      {g.paths.map((p, i) => (
        <path key={i} d={p.d} fillRule={p.evenodd ? "evenodd" : undefined} />
      ))}
    </svg>
  );
}

/** The icon a KDE Connect plugin declares; unknown ids get system-run. */
export function PluginIcon({ id, size, style }: { id: string } & SizeProps) {
  return <Icon name={isPluginId(id) ? PLUGIN_INFO[id].icon : "system-run"} size={size} style={style} />;
}

/** The icon for a KDE device type ("smartphone", "laptop", "tv", ...). */
export function DeviceIcon({ type, size, style }: { type: string } & SizeProps) {
  return <Icon name={deviceIcon(type)} size={size} style={style} />;
}

const GREEN = "#5ba32b";
const RED = "#d94141";

/** Battery glyph: fill follows the level; green while charging, red at 15% or less. */
export function BatteryIcon({
  level,
  charging,
  size = "1em",
  style,
}: { level: number; charging?: boolean | null } & SizeProps) {
  const pct = Math.min(100, Math.max(0, level));
  const w = Math.max(1, Math.round((13 * pct) / 100));
  const color = charging ? GREEN : pct <= 15 ? RED : undefined;
  return (
    <svg
      viewBox="0 0 24 24"
      width={size}
      height={size}
      fill="none"
      stroke="currentColor"
      strokeWidth={1.6}
      style={{ flex: "0 0 auto", ...(color ? { color } : {}), ...style }}
      aria-hidden="true"
    >
      <rect x={2.5} y={7} width={17} height={10} rx={1.5} />
      <rect x={20} y={10} width={2} height={4} fill="currentColor" stroke="none" />
      <rect x={4.5} y={9} width={w} height={6} fill="currentColor" stroke="none" />
      {charging && <path d="M12 7.5l-3 5h3l-1 4 4-5.5h-3l1-3.5z" fill="#171a21" stroke="none" />}
    </svg>
  );
}

/** Four signal bars; `strength` is -1 (no signal, bars dimmed and struck through) to 4. */
export function SignalIcon({ strength, size = "1em", style }: { strength: number } & SizeProps) {
  const bars = [0, 1, 2, 3];
  return (
    <svg
      viewBox="0 0 24 24"
      width={size}
      height={size}
      fill="currentColor"
      style={{ flex: "0 0 auto", ...style }}
      aria-hidden="true"
    >
      {bars.map((i) => {
        const h = 5 + i * 5;
        return (
          <rect key={i} x={3 + i * 5} y={21 - h} width={3.5} height={h} opacity={i < strength ? 1 : 0.25} />
        );
      })}
      {strength < 0 && <path d="M3 4l18 17" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" />}
    </svg>
  );
}
