import { handleListener } from "../../../../lib/listener";
import { unsupported } from "../../../../lib/http";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export const GET = (req: Request) => handleListener(req, "GET");
export const HEAD = GET;
export const POST = (req: Request) => handleListener(req, "POST");
export const { PUT, PATCH, DELETE, OPTIONS } = unsupported;
