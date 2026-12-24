// Semantik Python untuk nilai JSON (str, bool, int) agar port tetap identik dengan server Python.

// Hasil parse JSON gaya Python: bulat = bigint (int), pecahan/eksponen = number (float).
export type PyJson = null | boolean | bigint | number | string | PyJson[] | { [k: string]: PyJson };

// Isi kelas karakter spasi str.isspace() Python.
export const PY_SPACE = String.raw`\t-\r\x1c-\x20\x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000`;

// int() membuang spasi ASCII hanya \t-\r dan spasi; \x1c-\x1f dibuang isspace() tetapi tidak oleh int() (terbukti vektor).
const INT_SPACE = PY_SPACE.replace(String.raw`\x1c-\x20`, String.raw`\x20`);
const ND = /^\p{Nd}$/u;
const SPACE_RE = new RegExp(`^[${PY_SPACE}]$`);
const INT_RE = new RegExp(String.raw`^[${INT_SPACE}]*([+-]?)(\p{Nd}+(?:_\p{Nd}+)*)[${INT_SPACE}]*$`, "u");
const MAX_INT_DIGITS = 4300; // batas konversi int Python

export const cpLen = (s: string): number => [...s].length;
export const cpSlice = (s: string, n: number): string => [...s].slice(0, n).join("");

const isNd = (cp: number): boolean => ND.test(String.fromCodePoint(cp));

// Deret Nd Unicode berurutan per sepuluh; nilai digit = jarak ke awal deret, modulo 10.
export function ndDigits(s: string): bigint | null {
  let out = "";
  for (const ch of s) {
    let cp = ch.codePointAt(0)!;
    if (!isNd(cp)) return null;
    let d = 0;
    while (isNd(cp - 1)) {
      cp--;
      d++;
    }
    out += d % 10;
  }
  return out ? BigInt(out) : null;
}

// int(str) Python; null bila Python melempar ValueError.
export function pyInt(s: string): bigint | null {
  const m = INT_RE.exec(s);
  if (!m) return null;
  const digits = m[2].replaceAll("_", "");
  if (cpLen(digits) > MAX_INT_DIGITS) return null;
  const n = ndDigits(digits);
  return n !== null && m[1] === "-" ? -n : n;
}

function floatRepr(x: number): string {
  if (Number.isNaN(x)) return "nan";
  if (!Number.isFinite(x)) return x > 0 ? "inf" : "-inf";
  if (x === 0) return Object.is(x, -0) ? "-0.0" : "0.0";
  // toExponential() tanpa argumen memberi digit terpendek, sama dengan repr Python.
  const [mant, e] = x.toExponential().split("e");
  const exp = Number(e);
  const neg = mant.startsWith("-");
  const digits = mant.replace("-", "").replace(".", "");
  let body: string;
  if (exp >= -4 && exp < 16) {
    if (exp < 0) body = "0." + "0".repeat(-exp - 1) + digits;
    else if (digits.length <= exp + 1) body = digits + "0".repeat(exp + 1 - digits.length) + ".0";
    else body = digits.slice(0, exp + 1) + "." + digits.slice(exp + 1);
  } else {
    const m = digits.length > 1 ? digits[0] + "." + digits.slice(1) : digits;
    body = `${m}e${exp < 0 ? "-" : "+"}${String(Math.abs(exp)).padStart(2, "0")}`;
  }
  return neg ? "-" + body : body;
}

const NON_PRINTABLE = /^[\p{Cc}\p{Cf}\p{Cs}\p{Co}\p{Cn}\p{Zl}\p{Zp}\p{Zs}]$/u;

function strRepr(s: string): string {
  const q = s.includes("'") && !s.includes('"') ? '"' : "'";
  let out = q;
  for (const ch of s) {
    const cp = ch.codePointAt(0)!;
    if (ch === q || ch === "\\") out += "\\" + ch;
    else if (ch === "\t") out += "\\t";
    else if (ch === "\n") out += "\\n";
    else if (ch === "\r") out += "\\r";
    else if (ch !== " " && NON_PRINTABLE.test(ch)) {
      if (cp < 0x100) out += "\\x" + cp.toString(16).padStart(2, "0");
      else if (cp < 0x10000) out += "\\u" + cp.toString(16).padStart(4, "0");
      else out += "\\U" + cp.toString(16).padStart(8, "0");
    } else out += ch;
  }
  return out + q;
}

const pyRepr = (v: PyJson): string => (typeof v === "string" ? strRepr(v) : pyStr(v));

// str(v) Python.
export function pyStr(v: PyJson): string {
  if (v === null) return "None";
  if (typeof v === "boolean") return v ? "True" : "False";
  if (typeof v === "bigint") return v.toString();
  if (typeof v === "number") return floatRepr(v);
  if (typeof v === "string") return v;
  // shortcut: JavaScript mengurutkan kunci objek mirip bilangan bulat lebih dulu, Python menurut urutan masuk; terima selisih ini, tingkatkan bila ada kunci semacam itu.
  if (Array.isArray(v)) return "[" + v.map(pyRepr).join(", ") + "]";
  return "{" + Object.entries(v).map(([k, x]) => `${strRepr(k)}: ${pyRepr(x)}`).join(", ") + "}";
}

// bool(v) Python.
export function pyTruthy(v: PyJson): boolean {
  if (v === null) return false;
  if (typeof v === "string" || Array.isArray(v)) return v.length > 0;
  if (typeof v === "object") return Object.keys(v).length > 0;
  return Boolean(v); // false, 0n, 0, -0, NaN: falsy; sisanya truthy (NaN beda dari Python, tak mungkin dari JSON)
}

// str.strip() Python. Loop, bukan regex: `[..]+$` kuadratik pada teks panjang dari klien.
export function pyStrip(s: string): string {
  let a = 0;
  let b = s.length;
  while (a < b && SPACE_RE.test(s[a])) a++;
  while (b > a && SPACE_RE.test(s[b - 1])) b--;
  return s.slice(a, b);
}

const B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

// Inti a2b_base64 mode tidak ketat CPython 3.12: karakter di luar alfabet dibuang; null bila binascii.Error.
function a2b(s: string): Uint8Array | null {
  const out: number[] = [];
  let pos = 0;
  let pads = 0;
  let left = 0;
  for (const ch of s) {
    if (ch === "=") {
      if (pos >= 2 && pos + ++pads >= 4) return Uint8Array.from(out);
      continue;
    }
    const v = B64.indexOf(ch);
    if (v < 0) continue;
    pads = 0;
    // 6 bit per karakter; Uint8Array.from memotong tiap nilai ke 8 bit bawah.
    if (pos > 0) out.push((left << (2 * pos)) | (v >> (6 - 2 * pos)));
    left = v;
    pos = (pos + 1) % 4;
  }
  return pos === 0 ? Uint8Array.from(out) : null;
}

// base64.urlsafe_b64decode(s.encode())
export const pyB64UrlDecode = (s: string): Uint8Array | null => a2b(s.replaceAll("-", "+").replaceAll("_", "/"));

// base64.b64decode(s): argumen str non-ASCII ditolak.
export const pyB64Decode = (s: string): Uint8Array | null => (/[^\x00-\x7f]/.test(s) ? null : a2b(s));

export const pyB64UrlEncode = (b: Uint8Array): string =>
  Buffer.from(b).toString("base64").replaceAll("+", "-").replaceAll("/", "_");

const JSON_ESC: Record<string, string> = {
  '"': '\\"', "\\": "\\\\", "\b": "\\b", "\f": "\\f", "\n": "\\n", "\r": "\\r", "\t": "\\t",
};

// Tanpa flag u: per unit UTF-16, sama dengan ensure_ascii Python.
const dumpsStr = (s: string): string =>
  '"' + s.replace(/["\\]|[^\x20-\x7e]/g, (c) => JSON_ESC[c] ?? "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0")) + '"';

// Python mengurutkan per code point, sort() bawaan per unit UTF-16.
function cpCompare(a: string, b: string): number {
  const x = [...a];
  const y = [...b];
  for (let i = 0; i < x.length && i < y.length; i++) {
    const d = x[i].codePointAt(0)! - y[i].codePointAt(0)!;
    if (d) return d;
  }
  return x.length - y.length;
}

// json.dumps(v, sort_keys=sortKeys) untuk null, bool, bulat, string, array, objek polos.
export function pyDumps(v: unknown, sortKeys = false): string {
  if (v === null) return "null";
  if (typeof v === "boolean" || typeof v === "bigint") return String(v);
  if (typeof v === "number" && Number.isInteger(v)) return BigInt(v).toString();
  if (typeof v === "string") return dumpsStr(v);
  if (Array.isArray(v)) return "[" + v.map((x) => pyDumps(x, sortKeys)).join(", ") + "]";
  if (typeof v === "object" && [Object.prototype, null].includes(Object.getPrototypeOf(v))) {
    const keys = Object.keys(v);
    if (sortKeys) keys.sort(cpCompare);
    const o = v as Record<string, unknown>;
    return "{" + keys.map((k) => `${dumpsStr(k)}: ${pyDumps(o[k], sortKeys)}`).join(", ") + "}";
  }
  throw new TypeError("pyDumps: tipe tidak didukung");
}
