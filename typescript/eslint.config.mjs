import tseslint from "typescript-eslint";
import pluginSecurity from "eslint-plugin-security";

export default tseslint.config(
  tseslint.configs.recommended,
  pluginSecurity.configs.recommended,
  {
    ignores: ["dist/**", "node_modules/**", "coverage/**"],
  },
);
