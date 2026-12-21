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
      // listener.ts dan services/** dijaga suite kontrak mode nextjs, bukan ambang Vitest.
      exclude: ["lib/**/*.test.ts", "lib/listener.ts", "lib/services/!(time).ts"],
      thresholds: {
        lines: 90,
        branches: 90,
        functions: 90,
        statements: 90,
        "lib/http.ts": penuh,
        "lib/errors.ts": penuh,
        "lib/device-auth.ts": penuh,
        "lib/rate-limit.ts": penuh,
        "lib/py.ts": penuh,
        "lib/body.ts": penuh,
        "lib/qris.ts": penuh,
        "lib/services/time.ts": penuh,
      },
    },
  },
});
