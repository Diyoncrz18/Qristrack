import { PY_SPACE } from "./py";

// Menerjemahkan pola `re` Python (str) ke RegExp JS (flag gu, plus i). null = Python menolak
// atau terjemahan tidak ada; pemanggil memperlakukannya seperti re.error.
// shortcut: \W/\S di dalam kelas, \N{...}, flag inline selain (?i) di awal (termasuk (?i:...) berlingkup dan flag berulang atau tidak di awal), grup atomik/possessive,
// kondisional (?(id)..) dianggap tak didukung (pola dilewati, Python memakainya); lookbehind lebar-variabel
// dan rujukan ke grup yang belum tertutup diterima JS tetapi ditolak Python. Tingkatkan bila ada pola nyata.

const W = String.raw`\p{L}\p{N}_`;
const WORD_B = `(?:(?<=[${W}])(?![${W}])|(?<![${W}])(?=[${W}]))`;
const NOT_WORD_B = `(?:(?<=[${W}])(?=[${W}])|(?<![${W}])(?![${W}]))`;
const END = String.raw`(?![\s\S])`;
const QUANT = /\{(\d*)(,?)(\d*)\}/y;
const NAME = /^[\p{L}_][\p{L}\p{N}_]*$/u;
const HEX = /^[0-9a-fA-F]+$/;
const SYNTAX = "^$\\.*+?()[]{}|/";

const hexEsc = (h: string): string => `\\u{${h}}`;

function translate(p: string): { src: string; ignoreCase: boolean } | null {
  let out = "";
  let ignoreCase = false;
  let i = 0;
  const peek = (): string => (i < p.length ? String.fromCodePoint(p.codePointAt(i)!) : "");
  const next = (): string => {
    const c = peek();
    i += c.length;
    return c;
  };
  const isOct = (c: string): boolean => c >= "0" && c <= "7" && c.length === 1;
  const isDigit = (c: string): boolean => c >= "0" && c <= "9" && c.length === 1;

  // Satu escape setelah "\"; mengembalikan teks JS, atau null bila galat. `cls`: sedang di dalam [...].
  function escape(cls: boolean): { s: string; set: boolean } | null {
    const c = next();
    if (c === "") return null;
    const lit = (s: string) => ({ s, set: false });
    const set = (s: string) => ({ s, set: true });
    switch (c) {
      case "d": return set(String.raw`\p{Nd}`);
      case "D": return set(String.raw`\P{Nd}`);
      case "w": return cls ? set(W) : set(`[${W}]`);
      case "s": return cls ? set(PY_SPACE) : set(`[${PY_SPACE}]`);
      case "W": return cls ? null : lit(`[^${W}]`);
      case "S": return cls ? null : lit(`[^${PY_SPACE}]`);
      case "b": return lit(cls ? String.raw`\x08` : WORD_B);
      case "B": return cls ? null : lit(NOT_WORD_B);
      case "A": return cls ? null : lit(String.raw`(?<![\s\S])`);
      case "Z": return cls ? null : lit(END);
      case "a": return lit(String.raw`\x07`);
      case "f": case "n": case "r": case "t": case "v": return lit("\\" + c);
      case "x": case "u": case "U": {
        const n = c === "x" ? 2 : c === "u" ? 4 : 8;
        const h = p.slice(i, i + n);
        if (h.length !== n || !HEX.test(h) || parseInt(h, 16) > 0x10ffff) return null;
        i += n;
        return lit(hexEsc(h));
      }
    }
    if (isDigit(c)) {
      if (c === "0" || cls) {
        if (!isOct(c)) return null;
        let o = c;
        while (o.length < 3 && isOct(peek())) o += next();
        if (parseInt(o, 8) > 0o377) return null;
        return lit(hexEsc(parseInt(o, 8).toString(16)));
      }
      const c2 = peek();
      if (isDigit(c2)) {
        const c3 = p[i + 1] ?? "";
        if (isOct(c) && isOct(c2) && isOct(c3)) {
          const v = parseInt(c + c2 + c3, 8);
          if (v > 0o377) return null;
          i += 2;
          return lit(hexEsc(v.toString(16)));
        }
        i += 1;
        return lit(`(?:\\${c}${c2})`);
      }
      return lit(`(?:\\${c})`);
    }
    if (/[A-Za-z]/.test(c)) return null;
    if (cls) return lit("\\]^-".includes(c) ? "\\" + c : c);
    return lit(SYNTAX.includes(c) ? "\\" + c : c);
  }

  function charClass(): boolean {
    out += "[";
    if (peek() === "^") out += next();
    if (peek() === "]") {
      next();
      out += String.raw`\]`;
    }
    for (;;) {
      const c = next();
      if (c === "") return false;
      if (c === "]") break;
      if (c === "\\") {
        const e = escape(true);
        if (!e) return false;
        out += e.s;
        // Python menolak rentang yang berujung kelas (\w-a); JS akan menafsirnya sebagai rentang.
        if (e.set && peek() === "-" && p[i + 1] !== "]" && i + 1 < p.length) return false;
      } else out += c;
    }
    out += "]";
    return true;
  }

  while (i < p.length) {
    const c = next();
    switch (c) {
      case "\\": {
        const e = escape(false);
        if (!e) return null;
        out += e.s;
        break;
      }
      case "[":
        if (!charClass()) return null;
        break;
      case ".": out += String.raw`[^\n]`; break;
      case "$": out += `(?=\\n?${END})`; break;
      case "]": out += String.raw`\]`; break;
      case "}": out += String.raw`\}`; break;
      case "{": {
        QUANT.lastIndex = i - 1;
        const m = QUANT.exec(p);
        if (!m || (!m[1] && !m[2])) out += String.raw`\{`;
        else {
          out += m[2] ? `{${m[1] || "0"},${m[3]}}` : `{${m[1]}}`;
          i = QUANT.lastIndex;
        }
        break;
      }
      case "(": {
        if (peek() !== "?") {
          out += c;
          break;
        }
        next();
        const k = next();
        if (k === ":" || k === "=" || k === "!") out += "(?" + k;
        else if (k === "<" && (peek() === "=" || peek() === "!")) out += "(?<" + next();
        else if (k === "P" && peek() === "<") {
          next();
          const end = p.indexOf(">", i);
          const name = end < 0 ? "" : p.slice(i, end);
          if (!NAME.test(name)) return null;
          i = end + 1;
          out += `(?<${name}>`;
        } else if (k === "P" && peek() === "=") {
          next();
          const end = p.indexOf(")", i);
          const name = end < 0 ? "" : p.slice(i, end);
          if (!NAME.test(name)) return null;
          i = end + 1;
          out += `\\k<${name}>`;
        } else if (k === "#") {
          // Tokenizer Python membaca "\)" sebagai satu token, jadi tidak menutup komentar.
          while (i < p.length && p[i] !== ")") i += p[i] === "\\" ? 2 : 1;
          if (i >= p.length) return null;
          i += 1;
        } else if (k === "i" && i === 3 && p.startsWith("(?i)")) {
          next();
          ignoreCase = true;
        } else return null;
        break;
      }
      default: out += c;
    }
  }
  return { src: out, ignoreCase };
}

export function pyRegex(pattern: string, ignoreCase: boolean): RegExp | null {
  const t = translate(pattern);
  if (!t) return null;
  try {
    return new RegExp(t.src, "gu" + (ignoreCase || t.ignoreCase ? "i" : ""));
  } catch {
    return null;
  }
}
