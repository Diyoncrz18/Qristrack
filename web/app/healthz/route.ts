import { json, unsupported } from "../../lib/http";

export const dynamic = "force-dynamic";

export const GET = () => json(200, { ok: true });
export const HEAD = GET;
export const POST = GET;
export const { PUT, PATCH, DELETE, OPTIONS } = unsupported;
