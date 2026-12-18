

import { lazy, Suspense, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { pickLanguage } from '../i18n.js';
import Chatbot from '../chatbot/Chatbot.jsx';
import aiIcon from '../assets/icon/ai-icon.svg';
import styles from '../chatbot/Chatbot.module.css';

const TestChat = import.meta.env.DEV ? lazy(() => import('../chatbot/TestChat.jsx')) : null;
const CrmChat = lazy(() => import('../chatbot/CrmChat.jsx'));

// `lang`: ngôn ngữ giao diện do trang nhúng truyền (Workspace: "vi"; website: ngôn ngữ trang khách đang xem).
// `onNavigate(path)`: chỉ khung nhúng CRM truyền; link nội bộ trong câu trả lời gọi hàm này thay vì mở href.
// `navigateOrigin`: origin trang cha; link tuyệt đối cùng origin cũng đi qua onNavigate.
function ChatbotWidget ({ crmAuth, tester, lang, onOpenChange, onNavigate, navigateOrigin } = {}) {
    const [isOpen, setIsOpen] = useState(false);
    const [hasOpened, setHasOpened] = useState(false);
    const [isThinking, setIsThinking] = useState(false);
    const toggleRef = useRef(null);
    const { t, i18n } = useTranslation();

    useEffect(() => { onOpenChange?.(isOpen); }, [isOpen, onOpenChange]);

    useEffect(() => {
        if (!lang) return;
        const wanted = pickLanguage(lang);
        if (i18n.language !== wanted) i18n.changeLanguage(wanted);
    }, [lang, i18n]);

    // Điện thoại: khung chat phủ toàn màn hình, khóa cuộn trang phía sau trong lúc mở.
    useEffect(() => {
        const phone = window.matchMedia?.('(max-width: 600px)');
        if (!isOpen || !phone) return undefined;
        const previous = document.body.style.overflow;
        const apply = () => { document.body.style.overflow = phone.matches ? 'hidden' : previous; };
        apply();
        phone.addEventListener?.('change', apply);
        return () => {
            phone.removeEventListener?.('change', apply);
            document.body.style.overflow = previous;
        };
    }, [isOpen]);

    const trial = TestChat && tester && ['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname);
    const Panel = crmAuth ? CrmChat : trial ? TestChat : Chatbot;
    const closeWidget = () => {
        setIsOpen(false);
        window.requestAnimationFrame(() => toggleRef.current?.focus());
    };

    // Điện thoại: khung chat che cả trang, nên thu lại để người dùng thấy trang vừa mở.
    // Giữ cùng một hàm giữa các lần render để AnswerMarkdown (memo) không dựng lại.
    const navigate = useMemo(() => onNavigate && ((path) => {
        onNavigate(path);
        if (window.matchMedia?.('(max-width: 600px)').matches) setIsOpen(false);
    }), [onNavigate]);

    useEffect(() => {
        if (!isOpen) return undefined;

        const handleKeyDown = (event) => {
            if (event.key === 'Escape') closeWidget();
        };

        window.addEventListener('keydown', handleKeyDown);
        return () => window.removeEventListener('keydown', handleKeyDown);
    }, [isOpen]);

    return (
        <div className={styles.widgetRoot}>
            {hasOpened && (
                <Suspense fallback={null}>
                    <Panel
                        tester={tester}
                        key={crmAuth ? `crm-${crmAuth.user_id}` : 'website'}
                        crmAuth={crmAuth}
                        hidden={!isOpen}
                        closeWinChatbot={closeWidget}
                        onSendingChange={setIsThinking}
                        onNavigate={navigate}
                        navigateOrigin={navigate ? navigateOrigin : undefined}
                    />
                </Suspense>
            )}
            <button
                ref={toggleRef}
                className={`${styles.widgetToggle} ${isThinking && !isOpen ? styles.isThinking : ''}`}
                type="button"
                aria-expanded={isOpen}
                aria-controls="home-chatbot-panel"
                aria-label={t('chatbot.open')}
                aria-busy={isThinking && !isOpen}
                onClick={() => {
                    if (!isOpen) setHasOpened(true);
                    setIsOpen((open) => !open);
                }}
                hidden={isOpen}
            >
                <img className={styles.widgetIcon} src={aiIcon} alt="" aria-hidden="true" />
                {isThinking && !isOpen && (
                    <span className={styles.thinkingBubble} aria-hidden="true">
                        <span />
                        <span />
                        <span />
                    </span>
                )}
                <span className={styles.visuallyHidden} role="status" aria-live="polite">
                    {isThinking && !isOpen ? t('chatbot.thinking') : ''}
                </span>
            </button>
        </div>
    );
}

export default ChatbotWidget;
