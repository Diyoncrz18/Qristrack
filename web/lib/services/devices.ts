import { nowMs, withDb, type Tx } from "../db";
import { logError } from "./dispatch";
import { recordEvent } from "./events";

// Salinan persis server/services.py:26-31.
export const MERCHANT_PACKAGES: string[] = [
  "com.gojek.gopaymerchant", "com.shopeepay.merchant.id", "id.dana",
  "com.interactive.qrisid", "id.co.speedcash.merchant", "com.bca.msb",
  "id.bmri.livinmerchant", "id.co.bri.merchant", "co.id.bankbsi.qrismerchant",
  "com.grab.merchant",
];

export const DEVICE_ONLINE_WINDOW_S = 420;

export type MerchantConfig = {
  heartbeatSeconds: number;
  packages: string[];
  qris: { id: string; label: string; provider: string }[];
  accountQris: { id: string; label: string; provider: string; usable: boolean }[];
  minAppVersion: string;
  announcement: null;
};

// server/services.py:57-63
export async function merchantPackages(tx: Tx, merchantId: string): Promise<string[]> {
  const [m] = await tx`SELECT extra_packages FROM merchants WHERE id=${merchantId}`;
  const extras = m && m.extra_packages
    ? (m.extra_packages as string).split(",").map((p) => p.trim()).filter(Boolean)
    : [];
  return [...MERCHANT_PACKAGES, ...extras.filter((p) => !MERCHANT_PACKAGES.includes(p))];
}

// server/services.py:73-86
export async function merchantConfig(tx: Tx, merchantId: string): Promise<MerchantConfig> {
  const rows = await tx`SELECT id, label, provider, usable FROM qris_accounts
    WHERE merchant_id=${merchantId} ORDER BY created_at`;
  return {
    heartbeatSeconds: 180,
    packages: await merchantPackages(tx, merchantId),
    qris: rows.map((r) => ({ id: r.id, label: r.label, provider: r.provider })),
    accountQris: rows.map((r) => ({ id: r.id, label: r.label, provider: r.provider, usable: Boolean(r.usable) })),
    minAppVersion: "",
    announcement: null,
  };
}

// server/services.py:291-295 (any_device_online); device_online di 226-230, last_seen_at NULL/0 tidak lolos >=.
export async function anyDeviceOnline(tx: Tx, merchantId: string): Promise<boolean> {
  const [row] = await tx`SELECT 1 FROM devices WHERE merchant_id=${merchantId} AND revoked=0
    AND last_seen_at>=${nowMs() - DEVICE_ONLINE_WINDOW_S * 1000} LIMIT 1`;
  return row !== undefined;
}

// server/services.py:233-248 (device_online di 226-230)
export async function refreshDeviceStates(tx: Tx, merchantId: string): Promise<void> {
  const rows = await tx`SELECT id, name, last_seen_at, online_state FROM devices
    WHERE merchant_id=${merchantId} AND revoked=0 ORDER BY id`;
  for (const row of rows) {
    const seen = row.last_seen_at as number | null;
    const online = seen && seen >= nowMs() - DEVICE_ONLINE_WINDOW_S * 1000 ? 1 : 0;
    if (online !== (row.online_state || 0)) {
      // Bersyarat: hanya satu proses yang mencatat perubahan, dan HP yang berkontak setelah dibaca tidak tercatat offline.
      const { count } = await tx`UPDATE devices SET online_state=${online} WHERE id=${row.id}
        AND COALESCE(online_state,0)<>${online} AND COALESCE(last_seen_at,0)=${seen || 0}`;
      if (count) {
        await recordEvent(tx, merchantId, online ? "device.online" : "device.offline", true,
          { device: { id: row.id, name: row.name, online: Boolean(online) } });
      }
    }
  }
}

// server/services.py:251-258. Satu merchant gagal tidak menghentikan yang lain; galat pertamanya tetap dilempar.
export async function refreshAllDeviceStates(): Promise<void> {
  const rows = await withDb((tx) => tx<{ merchant_id: string }[]>`SELECT DISTINCT merchant_id FROM devices WHERE revoked=0`);
  const galat: unknown[] = [];
  for (const { merchant_id } of rows) {
    await withDb((tx) => refreshDeviceStates(tx, merchant_id)).catch((e) => {
      logError(`sapuan HP merchant ${merchant_id}`, e);
      galat.push(e);
    });
  }
  if (galat.length) throw galat[0];
}
