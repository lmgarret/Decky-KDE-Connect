import type { ReactNode } from "react";

// Steam's header overlays the top of a routed page.
const PAGE_STYLE = { marginTop: "40px", height: "calc(100% - 40px)", overflowY: "auto" } as const;
const TITLE_STYLE = {
  margin: 0,
  padding: "12px 16px 4px",
  fontSize: "22px",
  fontWeight: 700,
  color: "#fff",
} as const;

/** A routed page: short title, then scrolling content. */
export function Page({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div style={PAGE_STYLE}>
      <h2 style={TITLE_STYLE}>{title}</h2>
      {children}
    </div>
  );
}
