import { StrictMode } from 'react';
import { afterEach, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import ToastProvider from '../components/toast/ToastProvider.jsx';
import DevCrmWidget from './DevCrmWidget.jsx';

afterEach(() => {
  delete window.QSChat;
  document.querySelector('script[src="/qs-chat/widget.js"]')?.remove();
});

it('tải SDK CRM một lần, khởi tạo nhân viên DEV và kết thúc phiên khi rời Workspace', async () => {
  const { unmount } = render(<StrictMode><ToastProvider><DevCrmWidget /></ToastProvider></StrictMode>);
  const scripts = document.querySelectorAll('script[src="/qs-chat/widget.js"]');
  expect(scripts).toHaveLength(1);
  const sdk = { init: vi.fn().mockResolvedValue(true), logout: vi.fn() };
  window.QSChat = sdk;
  fireEvent.load(scripts[0]);
  await waitFor(() => expect(sdk.init).toHaveBeenCalledTimes(1));
  expect(sdk.init).toHaveBeenCalledWith({ user_id: 'workspace-dev-staff', token: expect.any(String) });
  unmount();
  expect(sdk.logout).toHaveBeenCalledTimes(1);
});

it('cho thử lại khi không tải được iframe', async () => {
  const init = vi.fn().mockResolvedValueOnce(false).mockResolvedValue(true);
  window.QSChat = { init, logout: vi.fn() };
  render(<ToastProvider><DevCrmWidget /></ToastProvider>);
  fireEvent.click(await screen.findByText('Thử lại'));
  await waitFor(() => expect(init).toHaveBeenCalledTimes(2));
});
