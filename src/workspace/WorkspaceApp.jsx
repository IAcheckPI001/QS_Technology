// Điểm vào Workspace (FRONTEND_REQUIREMENTS.md mục 18). Route theo 18.2; các màn chưa dựng hiện
// trang "đang xây dựng" kèm giai đoạn, không giả làm tính năng.

import { Suspense, lazy } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import './styles/tokens.css';
import AuthProvider from './auth/AuthProvider.jsx';
import { RequireAuth, RequirePermission } from './auth/guards.jsx';
import { PERMISSIONS } from './auth/permissions.js';
import ToastProvider from './components/toast/ToastProvider.jsx';
import AppShell from './layout/AppShell.jsx';
import ChangePasswordPage from './features/auth/ChangePasswordPage.jsx';
import ConversationDetailPage from './features/conversations/ConversationDetailPage.jsx';
import ConversationsPage from './features/conversations/ConversationsPage.jsx';
import DocumentsPage from './features/documents/DocumentsPage.jsx';
import { FLOW_TEST_UI } from './config.js';
import { SkeletonBlock } from './components/ui.jsx';

// Quản lý luồng (D-016): tải lười, chỉ có route khi FLOW_TEST_UI; không nằm trong bundle chính.
const FlowStudioPage = lazy(() => import('./features/flows/FlowStudioPage.jsx'));
const flowStudio = (
  <Suspense fallback={<div style={{ padding: 24 }}><SkeletonBlock lines={8} /></div>}>
    <FlowStudioPage />
  </Suspense>
);
import TracePage from './features/conversations/TracePage.jsx';
import LoginPage from './features/auth/LoginPage.jsx';
import ResetPasswordPage from './features/auth/ResetPasswordPage.jsx';
import NotFoundPage from './pages/NotFoundPage.jsx';
import PlaceholderPage from './pages/PlaceholderPage.jsx';
import { S } from './strings.vi.js';

function guarded(permission, element) {
  return <RequirePermission permission={permission}>{element}</RequirePermission>;
}

export default function WorkspaceApp() {
  return (
    <div className="ws-root">
      <ToastProvider>
        <AuthProvider>
          <Routes>
            <Route path="login" element={<LoginPage />} />
            <Route path="reset-password" element={<ResetPasswordPage />} />
            <Route element={<RequireAuth />}>
              <Route path="change-password" element={<ChangePasswordPage />} />
              <Route element={<AppShell />}>
                <Route index element={<Navigate to="/conversations" replace />} />
                <Route path="conversations" element={guarded(PERMISSIONS.conversationsRead, <ConversationsPage />)} />
                <Route path="conversations/:sessionId" element={guarded(PERMISSIONS.conversationsRead, <ConversationDetailPage />)} />
                <Route path="conversations/:sessionId/turns/:historyId/trace" element={guarded(PERMISSIONS.conversationsRead, <TracePage />)} />
                <Route path="documents" element={guarded(PERMISSIONS.chunksRead, <DocumentsPage />)} />
                <Route path="documents/:docId" element={guarded(PERMISSIONS.chunksRead, <DocumentsPage />)} />
                {FLOW_TEST_UI && <Route path="flows" element={guarded(PERMISSIONS.flowsTest, flowStudio)} />}
                <Route path="keys" element={guarded(PERMISSIONS.serviceKeysManage, <PlaceholderPage title={S.nav.keys} phase={3} />)} />
                <Route path="users" element={guarded(PERMISSIONS.usersManage, <PlaceholderPage title={S.nav.users} phase={4} />)} />
                <Route path="*" element={<NotFoundPage />} />
              </Route>
            </Route>
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </div>
  );
}
