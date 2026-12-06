import { expect, it } from "vitest";
import corredor from "../fixtures/corredor";
import simulacion from "../fixtures/simulacion";
// SHA del JSON original parseado y serializado con JSON.stringify antes de convertir a TS.
it.each([
  [corredor, "c0efaaecffa1d1949ebb92c7609781e0632dbad2e1ef66e3d4057d80b6b3086b"],
  [simulacion, "245627b5e26a4e78ea5f24cedcf551ae74229f0a2f5fa0c6b6564f4a31510200"],
])("conserva todos los valores del fixture original", async (fixture, sha) => {
  const bytes = new TextEncoder().encode(JSON.stringify(fixture));
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  const actual = Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2, "0")).join("");
  expect(actual).toBe(sha);
});
