import { PY_SPACE, cpLen, cpSlice, ndDigits } from "./py";
import { pyRegex } from "./py-regex";

// Port server/amount_parser.py. Pola disalin sebagai string sintaks Python dan diterjemahkan pyRegex.
const NUM = String.raw`(\d{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+(?:,\d{2})?)`;

export const PROVIDER_PATTERNS: Record<string, string[]> = {
  "com.gojek.gopaymerchant": [String.raw`(?:pembayaran|diterima|masuk)[^0-9]{0,20}Rp\s?` + NUM, String.raw`Rp\s?` + NUM],
  "com.shopeepay.merchant.id": [String.raw`Rp\s?` + NUM],
  "id.dana": [String.raw`(?:menerima|diterima|masuk)[^0-9]{0,20}Rp\s?` + NUM, String.raw`Rp\s?` + NUM + String.raw`\s*(?:telah\s+)?(?:diterima|masuk)`],
  "com.bca.msb": [String.raw`(?:sebesar|senilai)\s+Rp\s?` + NUM, String.raw`Rp\s?` + NUM],
  "id.bmri.livinmerchant": [String.raw`Rp\s?` + NUM],
  "id.co.bri.merchant": [String.raw`Rp\s?` + NUM],
  "co.id.bankbsi.qrismerchant": [String.raw`Rp\s?` + NUM],
  "com.grab.merchant": [String.raw`Rp\s?` + NUM],
  "com.interactive.qrisid": [String.raw`Rp\s?` + NUM],
  "id.co.speedcash.merchant": [String.raw`Rp\s?` + NUM],
};

export const GENERIC: string[] = [
  String.raw`Rp\s?` + NUM,
  NUM + String.raw`\s*(?:rupiah|IDR)`,
  String.raw`(?:sebesar|senilai|nominal|total)\s+(?:Rp\s?)?` + NUM,
];

export const STRICT_PROVIDERS: string[] = ["id.dana"];

export const OUTGOING =
  String.raw`\b(?:kamu|anda)\s+(?:telah\s+|berhasil\s+)?` +
  String.raw`(?:membayar|bayar|mengirim|kirim|transfer|mentransfer|top\s?up)\b` +
  String.raw`|\bberhasil\s+dibayar\b`;

export const NESTED_QUANT = String.raw`\([^()]*[+*][^()]*\)\s*(?:[+*]|\{\d)`;

const MAX_PATTERN_LEN = 300;
const MAX_TEXT_LEN = 2000;
const MAX_AMOUNT = 999_999_999_999_999n;

export function toInt(raw: string | null | undefined): number | null {
  if (typeof raw !== "string") return null;
  let s = raw.replace(new RegExp(`^[${PY_SPACE}]+|[${PY_SPACE}]+$`, "gu"), "");
  if (s.includes(",")) s = s.split(",")[0];
  const v = ndDigits(s.replaceAll(".", ""));
  return v !== null && v >= 1n && v <= MAX_AMOUNT ? Number(v) : null;
}

// shortcut: sama dengan _pattern_risky Python, belum menangkap grup berkuantor bersarang seperti ((\d+))+ atau ((\d|\d))+; diperbaiki dulu di Python lalu dicerminkan di sini sebelum fase 6
export function patternRisky(p: string): boolean {
  const nested = pyRegex(NESTED_QUANT, false)!;
  return cpLen(p) > MAX_PATTERN_LEN || nested.test(p);
}

export function extractAmount(text: string | null | undefined, pkg?: string | null, customPatterns?: string[] | null): number | null {
  if (!text) return null;
  text = cpSlice(text, MAX_TEXT_LEN);
  const strict = STRICT_PROVIDERS.includes(pkg ?? "");
  if (strict && pyRegex(OUTGOING, true)!.test(text)) return null;
  const builtin = Object.hasOwn(PROVIDER_PATTERNS, pkg ?? "") ? PROVIDER_PATTERNS[pkg ?? ""] : [];
  const patterns = [...(customPatterns ?? []).filter((p) => !patternRisky(p)), ...builtin, ...(strict ? [] : GENERIC)];
  for (const pattern of patterns) {
    const re = pyRegex(pattern, true);
    if (!re) continue;
    for (const m of text.matchAll(re)) {
      for (const g of m.slice(1)) {
        const v = toInt(g);
        if (v !== null) return v;
      }
    }
  }
  return null;
}
