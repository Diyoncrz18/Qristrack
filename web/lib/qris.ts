// Port server/qris.py: QRIS dinamis dari payload statis. Potongan dan panjang per code point.
import { pyInt } from "./py";

export function crc16(data: Uint8Array): number {
  let crc = 0xffff;
  for (const b of data) {
    crc ^= b << 8;
    for (let i = 0; i < 8; i++) crc = crc & 0x8000 ? ((crc << 1) ^ 0x1021) & 0xffff : (crc << 1) & 0xffff;
  }
  return crc;
}

// body.encode("ascii") Python: non-ASCII melempar ValueError.
function crcHex(body: string): string {
  const bytes = Uint8Array.from(body, (ch) => {
    const cp = ch.codePointAt(0)!;
    if (cp > 0x7f) throw new Error("payload bukan ASCII");
    return cp;
  });
  return crc16(bytes).toString(16).toUpperCase().padStart(4, "0");
}

export function parseTlv(payload: string): [string, string][] {
  const cps = Array.from(payload);
  const out: [string, string][] = [];
  let i = 0;
  while (i + 4 <= cps.length) {
    const tag = cps.slice(i, i + 2).join("");
    const n = pyInt(cps.slice(i + 2, i + 4).join(""));
    if (n === null || n < 0n) throw new Error(`TLV rusak di tag ${tag}: panjang tidak valid`);
    const length = Number(n);
    const value = cps.slice(i + 4, i + 4 + length);
    if (value.length !== length) throw new Error(`TLV rusak di tag ${tag}: panjang tidak cocok`);
    out.push([tag, value.join("")]);
    i += 4 + length;
  }
  if (i !== cps.length) throw new Error("payload tidak habis ter-parse sebagai TLV");
  return out;
}

export function buildTlv(items: [string, string][]): string {
  return items.map(([tag, value]) => `${tag}${String(Array.from(value).length).padStart(2, "0")}${value}`).join("");
}

export function makeDynamic(staticPayload: string, amount: number): string {
  if (amount <= 0) throw new Error("amount harus > 0");
  const items = parseTlv(staticPayload).filter(([t]) => t !== "63");
  if (new Map(items).get("00") !== "01") throw new Error("bukan payload EMVCo/QRIS (tag 00 != 01)");

  const out: [string, string][] = [];
  let inserted = false;
  for (const [tag, value] of items) {
    if (tag === "01") out.push(["01", "12"]);
    else if (tag === "54") {
      out.push(["54", String(amount)]);
      inserted = true;
    } else {
      // Sisipkan tag 54 sebelum tag 55+ (tip/convenience) atau sebelum 58
      if (!inserted && tag >= "55") {
        out.push(["54", String(amount)]);
        inserted = true;
      }
      out.push([tag, value]);
    }
  }
  if (!inserted) out.push(["54", String(amount)]);

  const body = buildTlv(out) + "6304";
  return body + crcHex(body);
}

export function buildStaticSample(name = "TOKO TEST", city = "JAKARTA"): string {
  const account = buildTlv([["00", "ID.CO.QRIS.WWW"], ["01", "936009150000000000"], ["02", "1234567890"]]);
  const body =
    buildTlv([["00", "01"], ["01", "11"], ["26", account], ["52", "5411"], ["53", "360"], ["58", "ID"], ["59", name], ["60", city], ["61", "10110"]]) +
    "6304";
  return body + crcHex(body);
}
