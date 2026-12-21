import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

import { SEED_PRODUCTS } from "../src/dev/in-memory-client";
import { staticProductImagePath } from "../src/lib/product-image";

const publicDirectory = resolve("public");
const assets = join(publicDirectory, "products");
const expectedFiles = Array.from(
  { length: 20 },
  (_, index) => `demo-${String(index + 1).padStart(3, "0")}.svg`,
);

// An image may carry only plain shapes: no script, styling, links or external references.
const FORBIDDEN = [
  /<script/i,
  /<style/i,
  /<foreignObject/i,
  /<image/i,
  /<use[\s/>]/i,
  /<a[\s>]/i,
  /<!(DOCTYPE|ENTITY)/i,
  /\son\w+=/i,
  /\sstyle=/i,
  /href=/i,
  /url\(/i,
  /@import/i,
  /javascript:/i,
  /data:/i,
];

describe("bundled product images", () => {
  it("ships exactly the 20 synthetic assets the backend catalog references", () => {
    expect(readdirSync(assets).sort()).toEqual(expectedFiles);
  });

  it.each(expectedFiles)("%s is a small, well-formed, self-contained SVG", (file) => {
    const filePath = join(assets, file);
    const svg = readFileSync(filePath, "utf8");

    expect(statSync(filePath).size).toBeLessThan(4096);
    expect(svg).toMatch(/^<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg" viewBox="0 0 400 300"/);
    expect(svg).toMatch(/<title id="t">[^<]+<\/title>/);
    for (const pattern of FORBIDDEN) expect(svg, String(pattern)).not.toMatch(pattern);

    const parsed = new DOMParser().parseFromString(svg, "image/svg+xml");
    expect(parsed.documentElement.nodeName).toBe("svg");
    expect(parsed.getElementsByTagName("parsererror")).toHaveLength(0);
  });

  it("only references images that exist for the dev fixture", () => {
    for (const product of SEED_PRODUCTS) {
      const path = staticProductImagePath(product.image_url);
      expect(path, product.name).not.toBeNull();
      expect(existsSync(join(publicDirectory, path?.slice(1) ?? "")), String(path)).toBe(true);
    }
  });
});
