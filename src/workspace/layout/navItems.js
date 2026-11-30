// Mục điều hướng chính (Q22, Q27). Ẩn mục theo quyền, không theo vai trò.

import { KeyRound, Layers, MessageSquare, Users, Workflow } from 'lucide-react';
import { S } from '../strings.vi.js';
import { PERMISSIONS } from '../auth/permissions.js';
import { FLOW_TEST_UI } from '../config.js';

// Quản lý luồng (D-016) đứng sau Tài liệu như mock 8/M8; chỉ có khi FLOW_TEST_UI (dev hoặc VITE_FLOW_TEST_ENABLED).
export const FLOWS_PATH = '/flows';

export const NAV_ITEMS = [
  { to: '/conversations', icon: MessageSquare, label: S.nav.conversations, short: S.nav.conversationsShort, permission: PERMISSIONS.conversationsRead },
  { to: '/documents', icon: Layers, label: S.nav.documents, short: S.nav.documentsShort, permission: PERMISSIONS.chunksRead },
  ...(FLOW_TEST_UI ? [{ to: FLOWS_PATH, icon: Workflow, label: S.nav.flows, short: S.nav.flowsShort, permission: PERMISSIONS.flowsTest }] : []),
  { to: '/keys', icon: KeyRound, label: S.nav.keys, short: S.nav.keysShort, permission: PERMISSIONS.serviceKeysManage },
  { to: '/users', icon: Users, label: S.nav.users, short: S.nav.usersShort, permission: PERMISSIONS.usersManage },
];
