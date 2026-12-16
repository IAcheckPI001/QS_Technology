import { afterEach, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import AuthProvider from '../../auth/AuthProvider.jsx';
import { RequireAuth } from '../../auth/guards.jsx';
import ToastProvider from '../../components/toast/ToastProvider.jsx';
import AppShell from '../../layout/AppShell.jsx';
import LoginPage from './LoginPage.jsx';

vi.mock('../../config.js', async (original) => ({
  ...await original(), DEV_WORKSPACE: true, fixturesFor: () => false, API_BASE: '/workspace/api',
}));

afterEach(() => {
  vi.unstubAllGlobals();
  delete window.QSChat;
});

it('DEV dùng tên tài khoản demo, quay lại trang đã mở và đóng SDK khi đăng xuất thành công', async () => {
  const user = { display_name: 'QS DEV', permissions: ['conversations:read', 'flows:test'] };
  const fetch = vi.fn()
    .mockResolvedValueOnce(new Response('', { status: 401 }))
    .mockResolvedValueOnce(Response.json({ user }))
    .mockResolvedValueOnce(new Response('', { status: 503 }))
    .mockResolvedValueOnce(new Response(null, { status: 204 }));
  vi.stubGlobal('fetch', fetch);
  const sdk = { init: vi.fn().mockResolvedValue(true), logout: vi.fn() };
  window.QSChat = sdk;
  render(
    <MemoryRouter basename="/workspace" initialEntries={['/workspace/conversations/123']}>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            <Route path="login" element={<LoginPage />} />
            <Route element={<RequireAuth />}>
              <Route element={<AppShell />}>
                <Route path="conversations/123" element={<p>Chi tiết 123</p>} />
              </Route>
            </Route>
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </MemoryRouter>,
  );
  fireEvent.change(await screen.findByLabelText('Tên đăng nhập'), { target: { value: 'sample' } });
  expect(sdk.init).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText('Mật khẩu'), { target: { value: 'test:pass' } });
  fireEvent.click(screen.getByRole('button', { name: 'Đăng nhập' }));
  expect(await screen.findByText('Chi tiết 123')).toBeTruthy();
  expect(fetch).toHaveBeenCalledWith('/workspace/api/workspace/auth/login', expect.objectContaining({
    method: 'POST', body: JSON.stringify({ email: 'sample', password: 'test:pass' }),
  }));
  await waitFor(() => expect(sdk.init).toHaveBeenCalledTimes(1));
  const logout = screen.getAllByRole('button', { name: 'Đăng xuất' })[0];
  fireEvent.click(logout);
  expect(await screen.findByText(/Chưa thể kết thúc phiên/)).toBeTruthy();
  expect(sdk.logout).not.toHaveBeenCalled();
  fireEvent.click(logout);
  expect(await screen.findByLabelText('Tên đăng nhập')).toBeTruthy();
  expect(sdk.logout).toHaveBeenCalledTimes(1);
});
