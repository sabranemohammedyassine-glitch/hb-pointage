import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import fr from "./fr.json";

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sources(path);
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
  });
}

function has(obj: unknown, key: string): boolean {
  let node: unknown = obj;
  for (const part of key.split(".")) {
    if (typeof node !== "object" || node === null || !(part in node)) return false;
    node = (node as Record<string, unknown>)[part];
  }
  return typeof node === "string";
}

describe("French strings (NFR-USA-04)", () => {
  it("define every static key used by the code", () => {
    const root = join(__dirname, "..");
    const missing = new Set<string>();
    for (const file of sources(root)) {
      const text = readFileSync(file, "utf-8");
      for (const m of text.matchAll(/\bt\(\s*"([a-zA-Z][\w]*(?:\.[\w]+)+)"/g)) {
        if (!has(fr, m[1] as string)) missing.add(m[1] as string);
      }
    }
    expect([...missing].sort()).toEqual([]);
  });
});
