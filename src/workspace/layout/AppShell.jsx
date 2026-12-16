// Khung app (Q22, mục 17): sidebar desktop + thanh trên/thanh dưới điện thoại + nút chat thử.

import { Suspense, lazy, useState } from 'react';
import { NavLink, Outlet, matchPath, useLocation } from 'react-router-dom';
import { ChevronsLeft, ChevronsRight, LogOut } from 'lucide-react';
import logo from '../assets/qs-logo.png';
import { S } from '../strings.vi.js';
import { useAuth } from '../auth/useAuth.js';
import { can, initials, PERMISSIONS } from '../auth/permissions.js';
import { useLocalStorage } from '../hooks/useLocalStorage.js';
import { Button, IconButton } from '../components/ui.jsx';
import { FLOWS_PATH, NAV_ITEMS } from './navItems.js';
import { DEV_WORKSPACE } from '../config.js';
import DevCrmWidget from './DevCrmWidget.jsx';
import styles from './AppShell.module.css';

// Widget chat thử kéo theo cả src/chatbot (markdown, activity, speech…): tải lười để màn chính hiện trước.
const ChatbotWidget = lazy(() => import('../../components/ChatbotWidget.jsx'));

const navClass =({ isActive }) => `${styles.navLink} ${isActive ? styles.active : ''}`;
const tabClass = ({ isActive }) => `${styles.tabLink} ${isActive ? styles.tabActive : ''}`;

export default function AppShell() {
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const [storedCollapsed, setCollapsed] = useLocalStorage('ws.sidebarCollapsed', false);
  // Quản lý luồng (mock 8/M8): thanh bên thu gọn sẵn (không ghi đè lựa chọn đã lưu), ẩn nút chat-widget để không
  // đè khung chat thử và không nhầm với chat thật; điện thoại bỏ thanh trên/dưới vì màn có thanh và nút quay lại riêng.
  const onFlows = Boolean(matchPath(`${FLOWS_PATH}/*`, pathname));
  const [flowsExpanded, setFlowsExpanded] = useState(false);
  const collapsed = onFlows ? !flowsExpanded : storedCollapsed;
  const toggleCollapsed = () => (onFlows ? setFlowsExpanded((value) => !value) : setCollapsed((value) => !value));
  const items = NAV_ITEMS.filter((item) => can(user, item.permission));
  const name = user?.display_name || user?.email || '';
  const accountTitle = `${name} · ${user?.email || ''}`;

  return (
    <div className={`${styles.shell} ${onFlows ? styles.focusPage : ''}`}>
      <aside className={`${styles.sidebar} ${collapsed ? styles.collapsed : ''}`} aria-label="Thanh bên">
        <div className={styles.brand}>
          <img src={logo} alt={S.company} className={styles.logo} width="51" height="28" />
          <span className={styles.brandName}>{S.appName}</span>
          <IconButton
            icon={collapsed ? ChevronsRight : ChevronsLeft}
            label={collapsed ? S.nav.expand : S.nav.collapse}
            aria-expanded={!collapsed}
            onClick={toggleCollapsed}
          />
        </div>
        <nav className={styles.navArea} aria-label={S.nav.label}>
          <ul className={styles.nav}>
            {items.map((item) => {
              const NavIcon = item.icon;
              return (
                <li key={item.to}>
                  <NavLink to={item.to} className={navClass} title={collapsed ? item.label : undefined}>
                    <NavIcon size={20} aria-hidden="true" />
                    <span className={styles.label}>{item.label}</span>
                  </NavLink>
                </li>
              );
            })}
          </ul>
        </nav>
        <div className={styles.account}>
          <span className={styles.avatar} title={collapsed ? accountTitle : undefined} aria-hidden="true">{initials(name)}</span>
          <span className={styles.accountInfo}>
            <strong>{name}</strong>
            <span>{user?.email} · {user?.role}</span>
          </span>
          <Button className={styles.logout} size="small" icon={LogOut} onClick={logout} title={S.account.logout} aria-label={S.account.logout}>
            <span className={styles.logoutText}>{S.account.logout}</span>
          </Button>
        </div>
      </aside>

      <header className={styles.topbar}>
        <img src={logo} alt={S.company} className={styles.logo} width="43" height="24" />
        <span className={styles.topbarName}>{S.appName}</span>
        <IconButton icon={LogOut} label={S.account.logout} onClick={logout} />
      </header>

      <main className={styles.main} id="ws-main">
        <Outlet />
      </main>

      <nav aria-label={S.nav.label}>
        <ul className={styles.tabbar} style={{ '--ws-tabs': items.length }}>
          {items.map((item) => {
            const TabIcon = item.icon;
            return (
              <li key={item.to}>
                <NavLink to={item.to} className={tabClass}>
                  <TabIcon size={22} aria-hidden="true" />
                  {item.short}
                </NavLink>
              </li>
            );
          })}
        </ul>
      </nav>

      {DEV_WORKSPACE && can(user, PERMISSIONS.flowsTest) && <DevCrmWidget />}
      {!DEV_WORKSPACE && !onFlows && (
        <div className={styles.chatSlot}>
          <Suspense fallback={null}>
            {/* Workspace chỉ có giao diện tiếng Việt: widget theo cùng ngôn ngữ. */}
            <ChatbotWidget key={user?.email} lang="vi" tester={import.meta.env.DEV && can(user, PERMISSIONS.flowsTest) ? user.email : undefined} />
          </Suspense>
        </div>
      )}
    </div>
  );
}
