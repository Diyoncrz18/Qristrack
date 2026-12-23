import { expect, it } from "vitest";
import { retentionDays } from "./retention";

it.each([
  [undefined, 30],
  ["", 30],
  [" 5 ", 5],
  ["0", null],
  ["-1", null],
  ["abc", 30],
])("retentionDays %j menjadi %j", (nilai, hari) => {
  expect(retentionDays("RETENTION_X_DAYS", 30, { RETENTION_X_DAYS: nilai })).toBe(hari);
});
