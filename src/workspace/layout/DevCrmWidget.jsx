import { useEffect, useState } from 'react';
import { useToast } from '../components/toast/useToast.js';
import { S } from '../strings.vi.js';

let loading;
function loadSdk() {
  if (window.QSChat) return Promise.resolve(window.QSChat);
  if (!loading) {
    loading = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = '/qs-chat/widget.js';
      script.onload = () => resolve(window.QSChat);
      script.onerror = reject;
      document.head.append(script);
    }).finally(() => { loading = undefined; });
  }
  return loading;
}

// SDK tự gắn iframe vào body và dùng đúng BFF staff của CRM. Chỉ dành cho DEV user_id_only.
export default function DevCrmWidget() {
  const { show, dismiss } = useToast();
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let disposed = false;
    let sdk;
    let notice;
    async function start() {
      try {
        const loaded = await loadSdk();
        if (disposed) return;
        sdk = loaded;
        // SDK cần chuỗi không rỗng. BFF bỏ giá trị này với ID nhân viên thử, không có token CRM.
        const ready = await sdk.init({ user_id: 'workspace-dev-staff', token: crypto.randomUUID() });
        if (!ready) throw new Error('frame_unavailable');
      } catch {
        if (!disposed) notice = show({
          message: S.widgetUnavailable, tone: 'error',
          action: { label: S.common.retry, onClick: () => setAttempt(n => n + 1) },
        });
      }
    }
    start();
    return () => {
      disposed = true;
      if (notice) dismiss(notice);
      void sdk?.logout();
    };
  }, [attempt, show, dismiss]);
  return null;
}
