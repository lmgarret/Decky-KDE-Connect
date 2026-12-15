import { describe, expect, it } from "vitest";
import type { Device, Snapshot } from "./api";
import {
  withSeparators,
  batteryLabel,
  byStatus,
  connectedDevice,
  deviceById,
  deviceIcon,
  panelWarnings,
  sidebarDevices,
  simLabel,
} from "./view";

function dev(over: Partial<Device> = {}): Device {
  return {
    id: "id",
    name: "Phone",
    type: "smartphone",
    status: "connected",
    battery: null,
    charging: null,
    sims: [],
    plugins: {},
    supportedPlugins: [],
    loadedPlugins: [],
    pairRequestedByPeer: false,
    pairRequested: false,
    verificationKey: "",
    ...over,
  };
}

function snap(over: Partial<Snapshot> = {}): Snapshot {
  return { daemon: "running", announcedName: "Deck", error: null, devices: [], ...over };
}

describe("view", () => {
  it("byStatus groups and sorts", () => {
    const g = byStatus([
      dev({ id: "1", name: "Zed", status: "connected" }),
      dev({ id: "2", name: "alpha", status: "connected" }),
      dev({ id: "3", name: "Tab", status: "available" }),
      dev({ id: "4", name: "Old", status: "remembered" }),
      dev({ id: "5", name: "Beta", status: "connected" }),
    ]);
    expect(g.connected.map((d) => d.id)).toEqual(["2", "5", "1"]);
    expect(g.available.map((d) => d.id)).toEqual(["3"]);
    expect(g.remembered.map((d) => d.id)).toEqual(["4"]);
  });

  it("byStatus returns empty groups", () => {
    expect(byStatus([])).toEqual({ connected: [], available: [], remembered: [] });
  });

  it("batteryLabel charging", () => {
    expect(batteryLabel(dev({ battery: 80, charging: true }))).toBe("80% (Charging)");
    expect(batteryLabel(dev({ battery: 80, charging: false }))).toBe("80%");
    expect(batteryLabel(dev({ battery: 5, charging: null }))).toBe("5%");
  });

  it("batteryLabel null without battery", () => {
    expect(batteryLabel(dev({ battery: null, charging: true }))).toBeNull();
  });

  it("simLabel no signal", () => {
    expect(simLabel({ name: "SIM 1", networkType: "LTE", strength: -1 })).toBe("SIM 1: No signal");
    expect(simLabel({ name: "SIM 1", networkType: "LTE", strength: 3 })).toBe("SIM 1: LTE");
    expect(simLabel({ name: "SIM 2", networkType: "5G", strength: 0 })).toBe("SIM 2: 5G");
  });

  it("deviceIcon mapping", () => {
    expect(deviceIcon("smartphone")).toBe("smartphone");
    expect(deviceIcon("phone")).toBe("smartphone");
    expect(deviceIcon("tablet")).toBe("tablet");
    expect(deviceIcon("laptop")).toBe("computer-laptop");
    expect(deviceIcon("desktop")).toBe("computer");
    expect(deviceIcon("tv")).toBe("video-television");
  });

  it("deviceIcon fallback", () => {
    expect(deviceIcon("toaster")).toBe("smartphone");
    expect(deviceIcon("")).toBe("smartphone");
  });

  it("panelWarnings stopped only when enabled", () => {
    expect(panelWarnings(snap({ daemon: "stopped" }), true)).toEqual([{ kind: "stopped" }]);
    expect(panelWarnings(snap({ daemon: "stopped" }), false)).toEqual([]);
    expect(panelWarnings(snap({ daemon: "running" }), true)).toEqual([]);
    expect(panelWarnings(snap({ daemon: "desktop" }), true)).toEqual([]);
  });

  it("panelWarnings pairing", () => {
    const a = dev({ id: "a", status: "available", pairRequestedByPeer: true });
    const b = dev({ id: "b", status: "available" });
    const c = dev({ id: "c", status: "available", pairRequestedByPeer: true });
    expect(panelWarnings(snap({ devices: [a, b, c] }), true)).toEqual([
      { kind: "pairing", dev: a },
      { kind: "pairing", dev: c },
    ]);
  });

  it("deviceById returns undefined for missing", () => {
    const a = dev({ id: "a" });
    expect(deviceById(snap({ devices: [a] }), "a")).toBe(a);
    expect(deviceById(snap({ devices: [a] }), "b")).toBeUndefined();
    expect(deviceById(null, "a")).toBeUndefined();
  });

  it("connectedDevice only when connected", () => {
    const a = dev({ id: "a" });
    const b = dev({ id: "b", status: "remembered" });
    const s = snap({ devices: [a, b] });
    expect(connectedDevice(s, "a")).toBe(a);
    expect(connectedDevice(s, "b")).toBeNull();
    expect(connectedDevice(s, "c")).toBeNull();
    expect(connectedDevice(null, "a")).toBeNull();
  });

  it("sidebarDevices lists connected by name", () => {
    const z = dev({ id: "z", name: "Zed" });
    const a = dev({ id: "a", name: "alpha" });
    const r = dev({ id: "r", name: "Old", status: "remembered" });
    expect(sidebarDevices(snap({ devices: [z, r, a] }), [], new Map())).toEqual([a, z]);
    expect(sidebarDevices(null, [], new Map())).toEqual([]);
  });

  it("sidebarDevices keeps open devices that left", () => {
    const a = dev({ id: "a", name: "A" });
    const r = dev({ id: "r", name: "R", status: "remembered" });
    const gone = dev({ id: "g", name: "Gone" });
    const seen = new Map([["g", gone]]);
    expect(sidebarDevices(snap({ devices: [a, r] }), ["a", "r", "g", "x"], seen)).toEqual([a, r, gone]);
  });
});

describe("withSeparators", () => {
  it("separates non-empty groups only", () => {
    expect(withSeparators([[], ["a"], ["b", "c"]])).toEqual(["a", "separator", "b", "c"]);
    expect(withSeparators([["d"], ["a"], ["b"]])).toEqual(["d", "separator", "a", "separator", "b"]);
    expect(withSeparators([[], []])).toEqual([]);
  });
});
