export const ALLOW = "GET, HEAD, POST, OPTIONS";

export function json(status: number, body: unknown, headers?: HeadersInit): Response {
  const h = new Headers(headers);
  h.set("Content-Type", "application/json");
  return new Response(JSON.stringify(body), { status, headers: h });
}

// (parse_qs(query).get(key) or [None])[0]: parse_qs membuang nilai kosong.
export const qsFirst = (url: URL, key: string): string | null => url.searchParams.getAll(key).find((v) => v !== "") ?? null;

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
