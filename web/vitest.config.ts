import { defineConfig } from "vitest/config";

const penuh = { lines: 100, branches: 100, functions: 100, statements: 100 };

export default defineConfig({
  test: {
    environment: "node",
    include: ["**/*.test.ts"],
    exclude: ["node_modules", ".next"],
    coverage: {
      provider: "v8",
      include: ["lib/**/*.ts"],
      // listener.ts, cron.ts, rate-limit.ts, api-keys.ts, merchant-api.ts, merchant-api-v2.ts, dan lib/services kecuali time.ts dijaga suite kontrak mode nextjs.
      exclude: ["lib/**/*.test.ts", "lib/listener.ts", "lib/cron.ts", "lib/rate-limit.ts", "lib/api-keys.ts", "lib/merchant-api.ts", "lib/merchant-api-v2.ts", "lib/services/!(time).ts"],
      thresholds: {
        lines: 90,
        branches: 90,
        functions: 90,
        statements: 90,
        "lib/http.ts": penuh,
        "lib/errors.ts": penuh,
        "lib/device-auth.ts": penuh,
        "lib/py.ts": penuh,
        "lib/body.ts": penuh,
        "lib/client-ip.ts": penuh,
        "lib/qris.ts": penuh,
        "lib/outbound.ts": penuh,
        "lib/webhook.ts": penuh,
        "lib/notify.ts": penuh,
        "lib/services/time.ts": penuh,
      },
    },
  },
});
