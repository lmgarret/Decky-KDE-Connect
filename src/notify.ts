import { toaster } from "@decky/api";

/** A short plugin toast, e.g. "Failed". Empty text shows nothing. */
export function notify(body: string): void {
  if (body) toaster.toast({ title: "KDE Connect", body });
}

/** Toast a failed result's error; nothing on success. */
export function notifyResult(r: { ok: boolean; error: string | null }): boolean {
  if (!r.ok) notify(r.error || "Failed");
  return r.ok;
}
