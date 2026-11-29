import { renderToString } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { DICTS } from "./i18n";
import { Term } from "./Term";

describe("Term", () => {
  it("renders the label, a marker, and the explanation linked by aria-describedby", () => {
    const html = renderToString(<Term term="mmsi">MMSI</Term>);
    const id = /aria-describedby="([^"]+)"/.exec(html)?.[1];
    expect(id).toBeTruthy();
    expect(html).toContain(`id="${id}"`);
    expect(html).toContain('role="tooltip"');
    expect(html).toContain(">*</button>");
    // Always in the DOM (closed): screen readers can read it, CSS shows it on hover/focus.
    expect(html).toContain(DICTS.en["gloss.mmsi"].replace("'", "&#x27;"));
    expect(html).toContain('class="term-tip"');
  });

  it("has an explanation for every glossary term in both languages", () => {
    const keys = Object.keys(DICTS.en).filter((k) => k.startsWith("gloss."));
    expect(keys.length).toBeGreaterThan(10);
    for (const k of keys) expect(DICTS.pt[k as keyof typeof DICTS.pt].length, k).toBeGreaterThan(20);
  });
});
