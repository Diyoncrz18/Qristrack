// Teks dan tujuan notifikasi merchant, port notify() (server/notify.py).
import { cpSlice, pyDumps } from "./py";

export type Channels = {
  telegram_bot_token: string | null;
  telegram_chat_id: string | null;
  discord_webhook_url: string | null;
  slack_webhook_url: string | null;
};

type Data = {
  invoice?: { payable?: number | bigint | null; referenceId?: string | null; description?: string | null; id?: string };
  device?: { name?: string | null; id?: string };
};

// Tanpa toLocaleString: hasilnya bergantung data locale mesin.
const rupiah = (n: number | bigint): string => "Rp" + String(n).replace(/\B(?=(\d{3})+$)/g, ".");

export function notificationText(type: string, data: object): string | null {
  const { invoice = {}, device = {} } = data as Data;
  const nama = () => device.name || cpSlice(device.id ?? "", 8);
  if (type === "payment.paid") {
    const ref = invoice.referenceId || invoice.description || cpSlice(invoice.id ?? "", 8);
    return `\u{1F4B0} Lunas ${rupiah(invoice.payable || 0)} \u2014 ${ref}`;
  }
  if (type === "device.offline") return `\u26A0\uFE0F HP listener offline: ${nama()}`;
  if (type === "device.online") return `\u2705 HP listener online kembali: ${nama()}`;
  return null;
}

export function notificationPosts(m: Channels, text: string): { url: string; body: string }[] {
  const out: { url: string; body: string }[] = [];
  const kirim = (url: string, isi: object) => out.push({ url, body: pyDumps(isi) });
  if (m.telegram_bot_token && m.telegram_chat_id) {
    kirim(`https://api.telegram.org/bot${m.telegram_bot_token}/sendMessage`, { chat_id: m.telegram_chat_id, text });
  }
  if (m.discord_webhook_url) kirim(m.discord_webhook_url, { content: text });
  if (m.slack_webhook_url) kirim(m.slack_webhook_url, { text });
  return out;
}
