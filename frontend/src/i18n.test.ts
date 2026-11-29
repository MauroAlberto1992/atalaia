import { describe, expect, it } from "vitest";
import { DICTS, initialLang, translate, typeLabel, type Key } from "./i18n";

const placeholders = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();

describe("dictionaries", () => {
  it("Portuguese has exactly the English keys", () => {
    // Missing keys are a type error already; this also catches extra ones.
    expect(Object.keys(DICTS.pt).sort()).toEqual(Object.keys(DICTS.en).sort());
  });

  it("both languages use the same parameters, so they say the same numbers", () => {
    for (const key of Object.keys(DICTS.en) as Key[]) {
      expect(placeholders(DICTS.pt[key]), key).toEqual(placeholders(DICTS.en[key]));
    }
  });
});

describe("translate", () => {
  it("fills parameters and passes names through untouched", () => {
    expect(translate("pt", "draw.created", { name: "Baía de Lagos" })).toBe(
      '"Baía de Lagos" criada. Navios já lá dentro não geram alerta.',
    );
    expect(translate("en", "status.ships", { count: 12 })).toBe("12 ships");
  });

  it("translates our ship type labels but keeps unknown codes", () => {
    expect(typeLabel("pt", "Cargo")).toBe("Carga");
    expect(typeLabel("pt", "Unknown (7)")).toBe("Desconhecido (7)");
    expect(typeLabel("en", "Tanker")).toBe("Tanker");
    expect(typeLabel("pt", "Something new")).toBe("Something new");
  });
});

describe("initial language", () => {
  it("uses the stored choice, else the browser language, else English", () => {
    expect(initialLang("en", "pt-PT")).toBe("en");
    expect(initialLang(null, "pt-BR")).toBe("pt");
    expect(initialLang(null, "fr-FR")).toBe("en");
    expect(initialLang("xx", undefined)).toBe("en");
  });
});
