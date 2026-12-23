import { handleV1 } from "../../../../lib/merchant-api";
import { unsupported } from "../../../../lib/http";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export const GET = (req: Request) => handleV1(req, "GET");
export const HEAD = GET;
export const POST = (req: Request) => handleV1(req, "POST");
export const { PUT, PATCH, DELETE, OPTIONS } = unsupported;
