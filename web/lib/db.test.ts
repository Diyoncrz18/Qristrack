import { afterAll, describe, expect, it } from "vitest";
import { closeDb, schemaName, withDb } from "./db";

afterAll(() => closeDb());

describe("schemaName", () => {
  it("bawaan qris hanya bila DB_SCHEMA tidak ada", () => {
    expect(schemaName({})).toBe("qris");
    expect(schemaName({ DB_SCHEMA: "test_vitest" })).toBe("test_vitest");
  });
  it("menolak nama tidak valid", () => {
    for (const bad of ["public", "pg_x", "information_schema", "Bad-Name", ""]) {
      expect(() => schemaName({ DB_SCHEMA: bad })).toThrow("DB_SCHEMA tidak valid");
    }
  });
});

describe("withDb", () => {
  it("galat bila DATABASE_URL tidak ada, tanpa mencetak nilainya", async () => {
    const saved = process.env.DATABASE_URL;
    delete process.env.DATABASE_URL;
    await closeDb();
    await expect(withDb(async () => 1)).rejects.toThrow("DATABASE_URL");
    if (saved !== undefined) process.env.DATABASE_URL = saved;
  });

  it.skipIf(!process.env.TEST_DATABASE_URL)("bigint menjadi number", async () => {
    process.env.DATABASE_URL = process.env.TEST_DATABASE_URL;
    process.env.DB_SCHEMA = "test_vitest";
    const [r] = await withDb((tx) => tx`SELECT 1766102400999::bigint AS t, current_setting('search_path') AS sp`);
    expect(r.t).toBe(1766102400999);
    expect(r.sp).toBe("test_vitest");
  });
});
