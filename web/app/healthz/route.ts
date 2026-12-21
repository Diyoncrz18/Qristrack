import { readBody } from "../../lib/body";
import { apiErrorResponse } from "../../lib/errors";
import { json, unsupported } from "../../lib/http";

export const dynamic = "force-dynamic";

export const GET = () => json(200, { ok: true });
export const HEAD = GET;
export const POST = async (req: Request) => {
  try {
    await readBody(req, "POST");
    return GET();
  } catch (e) {
    return apiErrorResponse(e);
  }
};
export const { PUT, PATCH, DELETE, OPTIONS } = unsupported;
