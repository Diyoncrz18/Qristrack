import { describe, expect, it } from "vitest";
import { pyRegex } from "./py-regex";

// [pola, teks, hasil match pertama atau null] menurut re Python.
const cocok: [string, string, string | null][] = [
  [String.raw`\d+`, "a12", "12"],
  [String.raw`\D+`, "12ab", "ab"],
  [String.raw`\w+`, "-ab_1-", "ab_1"],
  [String.raw`\W+`, "ab--c", "--"],
  [String.raw`\s+`, "a \u00a0b", " \u00a0"],
  [String.raw`\S+`, " ab ", "ab"],
  [String.raw`\bab\b`, "x ab y", "ab"],
  [String.raw`\Bb`, "ab", "b"],
  [String.raw`\Aab`, "ab", "ab"],
  [String.raw`ab\Z`, "ab", "ab"],
  [String.raw`ab$`, "ab\n", "ab"],
  [String.raw`a.b`, "a\nb a-b", "a-b"],
  [String.raw`\x41\u0042\U00000043`, "ABC", "ABC"],
  [String.raw`\a\f\n\r\t\v`, "\x07\f\n\r\t\v", "\x07\f\n\r\t\v"],
  [String.raw`\0`, "\0", "\0"],
  [String.raw`\08`, "\u00008", "\u00008"],
  [String.raw`\101`, "A", "A"],
  [String.raw`(a)\1`, "aa", "aa"],
  [String.raw`(a)(b)(c)(d)(e)(f)(g)(h)(i)(j)\10`, "abcdefghijj", "abcdefghijj"],
  [String.raw`\.\*\/`, ".*/", ".*/"],
  [String.raw`\-`, "-", "-"],
  [String.raw`[a-c\d]+`, "xb1c", "b1c"],
  [String.raw`(?#a\)b)x`, "x", "x"],
  [String.raw`[^a]+`, "ab", "b"],
  [String.raw`[]a]+`, "]a", "]a"],
  [String.raw`[\]\-^]+`, "-]^", "-]^"],
  [String.raw`[\w\s]+`, "a b!", "a b"],
  [String.raw`[\b]`, "\b", "\b"],
  [String.raw`[\x41\101\n]+`, "AA\n", "AA\n"],
  [String.raw`[\w-]+`, "a-", "a-"],
  [String.raw`a{2}`, "aaa", "aa"],
  [String.raw`a{1,}`, "aaa", "aaa"],
  [String.raw`a{,2}`, "aaa", "aa"],
  [String.raw`a{x}`, "a{x}", "a{x}"],
  [String.raw`a{,}`, "aaa", "aaa"],
  ["a]b}", "a]b}", "a]b}"],
  [String.raw`(?:a|b)+`, "abc", "ab"],
  [String.raw`a(?=b)`, "ab", "a"],
  [String.raw`a(?!b)`, "abac", "a"],
  [String.raw`(?<=a)b`, "ab", "b"],
  [String.raw`(?<!a)b`, "abb", "b"],
  [String.raw`(?P<n>a)(?P=n)`, "aa", "aa"],
  [String.raw`a(?#komentar)b`, "ab", "ab"],
  [String.raw`(?i)ab`, "AB", "AB"],
  [String.raw`é`, "é", "é"],
];

const ditolak = [
  "\\",
  String.raw`\q`,
  String.raw`\x4`,
  String.raw`\xZZ`,
  String.raw`\U00110000`,
  String.raw`\8`,
  String.raw`\777`,
  String.raw`[\777]`,
  String.raw`[\W]`,
  String.raw`[\S]`,
  String.raw`[\B]`,
  String.raw`[\A]`,
  String.raw`[\Z]`,
  String.raw`[\w-a]`,
  String.raw`[\q]`,
  String.raw`[a`,
  String.raw`(?P<1x>a)`,
  String.raw`(?P<n`,
  String.raw`(?P=1x)`,
  String.raw`(?P=n`,
  String.raw`(?#abc`,
  String.raw`(?z)`,
  String.raw`a(?i)`,
  String.raw`(?P>a)`,
  String.raw`(a`,
  String.raw`a**`,
];

describe("pyRegex", () => {
  it.each(cocok)("%s", (p, teks, hasil) => {
    const re = pyRegex(p, false);
    expect(re).not.toBeNull();
    expect(teks.match(re!)?.[0] ?? null).toBe(hasil);
  });
  it.each(ditolak)("ditolak: %s", (p) => {
    expect(pyRegex(p, false)).toBeNull();
  });
  it("flag ignoreCase dari pemanggil", () => {
    expect("AB".match(pyRegex("ab", true)!)?.[0]).toBe("AB");
  });
});
