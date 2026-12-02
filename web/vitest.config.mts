import { fileURLToPath } from "node:url";

import { defineConfig } from "vitest/config";

// Test cho hàm thuần của web (ARCHITECTURE.md D9): không React, không trình duyệt.
// Trên Windows hãy chạy từ đường dẫn có chữ ổ đĩa viết hoa (D:\...): Vitest 4 nạp hai bản
// của chính nó khi cwd là d:\... và báo "failed to find the current suite".
export default defineConfig({
  resolve: { alias: { "@": fileURLToPath(new URL(".", import.meta.url)) } },
  test: {
    environment: "node",
    include: ["tests/**/*.test.ts"],
  },
});
