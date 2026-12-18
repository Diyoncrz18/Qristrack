import postgres from "postgres";

export type Tx = postgres.TransactionSql;

// Aturan sama dengan server/db.py:27-31; bawaan hanya bila DB_SCHEMA tidak ada.
export function schemaName(env: Record<string, string | undefined> = process.env): string {
  const s = env.DB_SCHEMA ?? "qris";
  if (!/^[a-z_][a-z0-9_]{0,62}$/.test(s)) throw new Error(`DB_SCHEMA tidak valid: '${s}'`);
  if (s === "public" || s.startsWith("pg_") || s === "information_schema") {
    throw new Error(`DB_SCHEMA tidak valid: '${s}' (pakai skema khusus aplikasi, mis. qris)`);
  }
  return s;
}

let client: postgres.Sql | null = null;

function getClient(): postgres.Sql {
  if (client) return client;
  const url = process.env.DATABASE_URL;
  if (!url) throw new Error("DATABASE_URL belum diatur");
  client = postgres(url, {
    prepare: false, // pooler transaksi Supabase (6543) tidak mendukung prepared statement
    max: Number(process.env.DB_POOL_MAX ?? 5),
    // int8 (BIGINT: timestamp ms, nominal) harus tiba sebagai number agar JSON tetap angka
    types: { bigint: { to: 20, from: [20], serialize: (v: number) => String(v), parse: (v: string) => Number(v) } },
  });
  return client;
}

// Satu transaksi per panggilan; SET LOCAL bertahan hanya di transaksi ini, aman untuk pooler.
export async function withDb<T>(fn: (tx: Tx) => Promise<T>): Promise<T> {
  const schema = schemaName(); // tervalidasi, jadi unsafe aman
  return getClient().begin(async (tx) => {
    await tx.unsafe(`SET LOCAL search_path TO ${schema}`);
    return fn(tx);
  }) as Promise<T>;
}

export const nowMs = (): number => Date.now();

export async function closeDb(): Promise<void> {
  const c = client;
  client = null;
  if (c) await c.end();
}
