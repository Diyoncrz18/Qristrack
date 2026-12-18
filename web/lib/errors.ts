import { json } from "./http";

// Sama dengan ApiError di server/security.py:18-20.
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message = "",
  ) {
    super(message || code);
  }
}

export function apiErrorResponse(e: unknown): Response {
  if (e instanceof ApiError) return json(e.status, { code: e.code, message: e.message });
  console.error(e);
  return json(500, { code: "internal", message: "Terjadi kesalahan internal." });
}
