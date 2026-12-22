import { handleV2 } from "../../../../lib/merchant-api-v2";
import { unsupported } from "../../../../lib/http";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export const GET = (req: Request) => handleV2(req, "GET");
export const HEAD = GET;
export const POST = (req: Request) => handleV2(req, "POST");
export const { PUT, PATCH, DELETE, OPTIONS } = unsupported;
