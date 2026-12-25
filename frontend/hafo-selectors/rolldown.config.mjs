import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { defineConfig } from "rolldown";

const rootDir = dirname(fileURLToPath(import.meta.url));

// The selectors are one file with a fixed name, committed with the integration.
// The integration versions its URL instead of hashing the file name.
export default defineConfig({
  input: resolve(rootDir, "src/index.ts"),
  platform: "browser",
  output: {
    file: resolve(rootDir, "..", "..", "custom_components", "hafo", "www", "hafo-selectors.min.js"),
    format: "esm",
    sourcemap: false,
    minify: true,
    codeSplitting: false,
  },
});
