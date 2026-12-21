import { describe, expect, it } from "vitest";
import vektor from "./vektor-python.json";
import { buildStaticSample, buildTlv, crc16, makeDynamic, parseTlv } from "./qris";

describe("qris", () => {
  it("crc16 CCITT-FALSE", () => {
    expect(crc16(new TextEncoder().encode("123456789"))).toBe(0x29b1);
  });
  it.each(vektor.dinamis.map((v, i) => ({ ...v, i })))("vektor dinamis #$i", ({ statis, nominal, hasil }) => {
    if (hasil === null) expect(() => makeDynamic(statis, nominal)).toThrow();
    else expect(makeDynamic(statis, nominal)).toBe(hasil);
  });
  it("sampel statis", () => {
    expect(buildStaticSample()).toBe(vektor.sampel.bawaan);
    expect(buildStaticSample("QRIS TEST")).toBe(vektor.sampel.uji);
  });
  it("buildTlv membalik parseTlv", () => {
    expect(buildTlv(parseTlv(vektor.sampel.bawaan))).toBe(vektor.sampel.bawaan);
  });
});

describe("qris cabang tepi", () => {
  it("panjang TLV bukan angka ditolak", () => {
    expect(() => parseTlv("00abxx")).toThrow("panjang tidak valid");
  });
  it("panjang TLV melebihi sisa payload ditolak", () => {
    expect(() => parseTlv("000501")).toThrow("panjang tidak cocok");
  });
  it("tanpa tag 54 dan tanpa tag 55+: 54 ditaruh di akhir", () => {
    expect(parseTlv(makeDynamic("000201010211", 1000)).map(([t]) => t)).toEqual(["00", "01", "54", "63"]);
  });
});
