import { type ReactNode, useId, useState } from "react";
import { type Key, useT } from "./i18n";

// Distributes over the union of keys (needs a type parameter to do so).
type Gloss<K> = K extends `gloss.${infer T}` ? T : never;
export type GlossKey = Gloss<Key>;

// A technical label with a "*" marker and a short explanation (phase 20).
// The explanation opens on hover (CSS), on keyboard focus of the marker (CSS
// :focus-visible) and on tap/click (state); Esc or leaving the marker closes it.
// It is always in the DOM and linked with aria-describedby, so screen readers
// read it with the marker. `align="end"` anchors it to the right edge, for
// labels near the right of the screen (the ship panel).
export function Term({ term, children, align = "start" }: { term: GlossKey; children: ReactNode; align?: "start" | "end" }) {
  const t = useT();
  const id = useId();
  const [open, setOpen] = useState(false);
  return (
    <span className={`term ${align}`}>
      {children}
      <button
        type="button"
        className="term-mark"
        aria-label={t("glossMark")}
        aria-describedby={id}
        aria-expanded={open}
        onClick={(e) => {
          e.stopPropagation(); // e.g. a chip around it must not toggle
          setOpen(!open);
        }}
        onBlur={() => setOpen(false)}
        onKeyDown={(e) => {
          if (e.key === "Escape") setOpen(false);
        }}
      >
        *
      </button>
      <span role="tooltip" id={id} className={`term-tip${open ? " open" : ""}`}>
        {t(`gloss.${term}`)}
      </span>
    </span>
  );
}
