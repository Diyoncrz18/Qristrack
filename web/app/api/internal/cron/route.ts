import { handleCron } from "../../../../lib/cron";
import { unsupported } from "../../../../lib/http";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

export const GET = handleCron;
export const { PUT, PATCH, DELETE, OPTIONS } = unsupported;
