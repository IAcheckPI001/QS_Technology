import { createRoot } from 'react-dom/client';
import ChatbotWidget from '../components/ChatbotWidget.jsx';
import { WIDGET_API_URL } from '../services/chatbot.service.js';
import './frame.css';

const host = new URLSearchParams(location.search).get('parent');
if (window.parent !== window && host && new URL(host).origin === host) {
    const root = createRoot(document.getElementById('widget'));
    const notify = (type, fields) => window.parent.postMessage({ type, ...fields }, host);
    const onOpenChange = (open) => notify('qs-chat:state', { open });
    // Link nội bộ: trang CRM nhận `qs-chat:navigate` và chuyển trang bằng router, không tải lại.
    const onNavigate = (path) => notify('qs-chat:navigate', { path });
    async function receive(event) {
        if (event.source !== window.parent || event.origin !== host) return;
        const { type, token, user_id, lang } = event.data || {};
        if (type === 'qs-chat:logout') {
            window.removeEventListener('message', receive);
            root.unmount();
            try {
                const result = await fetch(WIDGET_API_URL + '/api/chat/staff/logout', { method: 'POST', credentials: 'same-origin' });
                if (!result.ok) throw new Error();
                notify('qs-chat:cleared');
            } catch {
                notify('qs-chat:logout-error');
            }
        } else if (type === 'qs-chat:auth' && typeof token === 'string' && token.trim()
            && typeof user_id === 'string' && user_id.trim()) {
            const localLab = document.documentElement.hasAttribute('data-local-lab');
            root.render(<ChatbotWidget key={user_id} crmAuth={{ user_id, token, localLab }}
                lang={lang === 'en' ? 'en' : 'vi'} onOpenChange={onOpenChange} onNavigate={onNavigate} navigateOrigin={host} />);
        }
    }
    window.addEventListener('message', receive);
    notify('qs-chat:frame-ready');
}
