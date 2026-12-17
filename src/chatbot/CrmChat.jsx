import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { reviewCrmAnswer } from '../services/chatbot.service.js';
import Chatbot from './Chatbot.jsx';
import ExpertTabs from './ReviewQueue.jsx';
import styles from './ReviewQueue.module.css';

// Chỉ kênh BFF xác thực. Không đọc vai trò từ props của trang nhúng hay bộ chọn kênh thử.
export default function CrmChat({ crmAuth, hidden, ...props }) {
    const { t } = useTranslation();
    const [role, setRole] = useState(null);
    const [drafts, setDrafts] = useState(false);
    const [pending, setPending] = useState([]);
    const [queue, setQueue] = useState(false);
    const [error, setError] = useState(false);
    const [revision, setRevision] = useState(0);
    const refresh = () => setRevision((n) => n + 1);
    const { user_id, token, localLab } = crmAuth;
    useEffect(() => {
        if (hidden) return;
        const controller = new AbortController();
        const { signal } = controller;
        let timer;
        async function load() {
            try {
                const auth = { user_id, token, localLab };
                const access = await reviewCrmAnswer(auth, { action: 'access' }, signal);
                if (signal.aborted) return;
                const rows = access.role === 'expert'
                    ? await reviewCrmAnswer(auth, { action: 'pending' }, signal) : [];
                if (signal.aborted) return;
                setRole(access.role);
                setDrafts(access.drafts === true);
                setPending(rows);
                setError(false);
                if (access.role === 'expert') timer = setTimeout(load, 30000);
                else setQueue(false);
            } catch {
                if (signal.aborted) return;
                setRole(null);
                setPending([]);
                setQueue(false);
                setError(true);
            }
        }
        load();
        return () => { clearTimeout(timer); controller.abort(); };
    }, [user_id, token, localLab, hidden, revision]);

    async function decide(ticket, answer) {
        try {
            const result = await reviewCrmAnswer(crmAuth, {
                action: 'resolve', history_id: ticket.history_id, version: ticket.base_version,
                decision: answer ? 'approve' : 'reject',
                correction: answer && answer !== (ticket.proposed || ticket.original) ? answer : undefined,
            });
            setPending((rows) => rows.filter((r) => r.history_id !== ticket.history_id));
            refresh();
            return result;
        } catch (cause) {
            if (['review_outdated', 'review_already_resolved', 'invalid_identity', 'chat_unavailable'].includes(cause.code)) {
                refresh();
            }
            throw cause;
        }
    }

    return <Chatbot {...props} crmAuth={crmAuth} hidden={hidden} reviewRole={role} showQueue={queue} drafts={drafts}
        toolbar={() => error ? (
            <button type="button" className={styles.retry} onClick={refresh}>{t('chatbot.reviewRetry')}</button>
        ) : role === 'expert' && (
            <ExpertTabs pending={pending} decide={decide} showQueue={queue} setShowQueue={setQueue}
                draftAuth={drafts ? crmAuth : null} onReviewed={refresh}
                describeError={(err) => t(['review_outdated', 'review_already_resolved'].includes(err.code)
                    ? 'chatbot.reviewOutdated' : 'chatbot.reviewError')} />
        )} />;
}
