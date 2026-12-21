import { createHash } from "node:crypto";
import { nowMs, withDb } from "./db";
import { ApiError } from "./errors";
import { pyStrip } from "./py";

export type MerchantRow = { id: string } & Record<string, unknown>;
export type KeyInfo = { scopes: Set<string>; mode: string; qrisIds: string[] | null; rateId: string; keyId: string | null };

const hashKey = (key: string): string => createHash("sha256").update(key, "utf8").digest("hex");

// Key utama baru, atau key lama dalam masa tenggang setelah dibuat ulang.
const findMain = (hash: string): Promise<MerchantRow | undefined> =>
  withDb(async (tx) => {
    const [m] = await tx<MerchantRow[]>`SELECT * FROM merchants WHERE api_key_hash=${hash}
      OR (api_key_prev_hash=${hash} AND api_key_prev_expires>${nowMs()})`;
    return m;
  });

// Port server/security.py touch_key_used: paling sering sekali per menit per key, tanpa cache memori.
async function touchKeyUsed(kind: "main" | "key", id: string): Promise<void> {
  const now = nowMs();
  await withDb((tx) =>
    kind === "main"
      ? tx`UPDATE merchants SET api_key_last_used_at=${now} WHERE id=${id}
          AND (api_key_last_used_at IS NULL OR api_key_last_used_at < ${now - 60_000})`
      : tx`UPDATE api_keys SET last_used_at=${now} WHERE id=${id}
          AND (last_used_at IS NULL OR last_used_at < ${now - 60_000})`,
  );
}

// Port server/security.py:169-186 (auth_api_key).
export async function authV1(headers: Headers): Promise<MerchantRow> {
  const key = headers.get("X-API-Key") ?? "";
  if (!key) throw new ApiError(401, "api_key_missing");
  const merchant = await findMain(hashKey(key));
  if (!merchant) throw new ApiError(401, "api_key_invalid");
  await touchKeyUsed("main", merchant.id);
  return merchant;
}

type KeyRow = { id: string; merchant_id: string; expires_at: number | null; scopes: string; mode: string; qris_ids: string | null };

// Port server/http_app.py:979-1028 (_v2_auth); null = (None, None) di Python.
export async function authV2(headers: Headers): Promise<{ merchant: MerchantRow; key: KeyInfo } | null> {
  let key = headers.get("X-API-Key") ?? "";
  if (!key) {
    const auth = headers.get("Authorization") ?? "";
    if (auth.startsWith("Bearer ")) key = pyStrip(auth.slice("Bearer ".length));
  }
  if (!key) return null;
  const hash = hashKey(key);
  const found = await withDb(async (tx) => {
    const [row] = await tx<KeyRow[]>`SELECT * FROM api_keys WHERE key_hash=${hash} AND revoked=0`;
    if (!row) return undefined;
    if (row.expires_at && row.expires_at < nowMs()) return null;
    const [merchant] = await tx<MerchantRow[]>`SELECT * FROM merchants WHERE id=${row.merchant_id}`;
    return merchant ? { row, merchant } : null;
  });
  if (found === null) return null;
  if (found) {
    const { row, merchant } = found;
    await touchKeyUsed("key", row.id);
    const qrisIds = (row.qris_ids ?? "").split(",").filter(Boolean);
    return {
      merchant,
      key: {
        scopes: new Set(row.scopes.split(",").map(pyStrip).filter(Boolean)),
        mode: row.mode,
        qrisIds: qrisIds.length ? qrisIds : null,
        rateId: `key:${row.id}`,
        keyId: row.id,
      },
    };
  }
  const merchant = await findMain(hash);
  if (!merchant) return null;
  await touchKeyUsed("main", merchant.id);
  return {
    merchant,
    key: {
      scopes: new Set(["invoices:read", "invoices:write", "events:read"]),
      mode: "live",
      qrisIds: null,
      rateId: `main:${merchant.id}`,
      keyId: null,
    },
  };
}
