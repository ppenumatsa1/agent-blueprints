import js from "@eslint/js";
import { defineConfig } from "eslint/config";
import globals from "globals";
import tseslint from "typescript-eslint";

export default defineConfig(
  {
    files: ["frontend/**/*.ts", "frontend/**/*.tsx", "verification/tests/frontend/**/*.{ts,tsx}"],
    extends: [js.configs.recommended, tseslint.configs.recommended],
  },
  {
    files: ["verification/*.mjs"],
    extends: [js.configs.recommended],
    languageOptions: { globals: globals.node },
  },
  {
    files: ["verification/tests/frontend/**/*.{ts,tsx}"],
    rules: {
      "@typescript-eslint/no-unused-vars": ["error", { argsIgnorePattern: "^_" }],
    },
  },
  {
    // The event-detail validator rejects literal control bytes.
    files: ["frontend/src/workflow-events.ts"],
    rules: { "no-control-regex": "off" },
  },
);
