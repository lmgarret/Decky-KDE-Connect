import { useLayoutEffect, useState } from "react";

const SETTLE_MS = 400;

/** Inner bottom edge of the nearest ancestor that clips or scrolls, else the window's. */
function visibleBottom(el: HTMLElement, win: Window): number {
  for (let p = el.parentElement; p; p = p.parentElement) {
    const style = win.getComputedStyle(p);
    if (style.overflowY !== "visible") {
      const inner =
        p.getBoundingClientRect().bottom -
        (parseFloat(style.paddingBottom) || 0);
      return Math.min(inner, win.innerHeight);
    }
  }
  return win.innerHeight;
}

/**
 * Height from the element's top to the bottom of the area that shows it (the
 * nearest clipping or scrolling ancestor, else the window), less `gap`, so a
 * flex column can push its last child to the bottom edge. Measured when the
 * element mounts (the ref is a callback, so a late mount counts), again once
 * Steam's route transition has settled, and on resize. Content may still scroll.
 */
export function useFillHeight<T extends HTMLElement>(gap: number) {
  const [el, ref] = useState<T | null>(null);
  const [height, setHeight] = useState<number | undefined>(undefined);
  useLayoutEffect(() => {
    const win = el?.ownerDocument.defaultView;
    if (!el || !win) return;
    const measure = () =>
      setHeight(
        Math.max(
          0,
          Math.floor(
            visibleBottom(el, win) - el.getBoundingClientRect().top - gap,
          ),
        ),
      );
    measure();
    const settle = win.setTimeout(measure, SETTLE_MS);
    win.addEventListener("resize", measure);
    return () => {
      win.clearTimeout(settle);
      win.removeEventListener("resize", measure);
    };
  }, [el, gap]);
  return { ref, height };
}
