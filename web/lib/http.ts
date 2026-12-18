export const ALLOW = "GET, HEAD, POST, OPTIONS";

export function json(status: number, body: unknown, headers?: HeadersInit): Response {
  const h = new Headers(headers);
  h.set("Content-Type", "application/json");
  return new Response(JSON.stringify(body), { status, headers: h });
}

export function methodNotAllowed(): Response {
  return json(
    405,
    {
      code: "method_not_allowed",
      message: "Metode HTTP tidak didukung; gunakan GET, HEAD, atau POST.",
    },
    { Allow: ALLOW },
  );
}

export function options(): Response {
  return new Response(null, { status: 204, headers: { Allow: ALLOW } });
}

export const unsupported = {
  PUT: methodNotAllowed,
  PATCH: methodNotAllowed,
  DELETE: methodNotAllowed,
  OPTIONS: options,
};
