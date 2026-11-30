// Dọn DOM giữa các test (Vitest không bật globals nên Testing Library không tự đăng ký cleanup).
import { afterEach } from 'vitest';
import { cleanup } from '@testing-library/react';

afterEach(() => {
  cleanup();
});

// jsdom không có ResizeObserver; @xyflow/react (sơ đồ diễn biến) cần nó để đo khung.
if (typeof globalThis.ResizeObserver === 'undefined') {
  globalThis.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}
