import { useState } from 'react';
import { ArrowLeft, ChevronRight, Inbox } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import styles from './ReviewQueue.module.css';
import DraftEditor from './DraftEditor.jsx';

function Ticket({ ticket, decide, back, describeError, outdated, draftAuth, onResult }) {
    const { t } = useTranslation();
    const [answer, setAnswer] = useState(ticket.proposed || ticket.original);
    const [busy, setBusy] = useState(false);
    const [rejecting, setRejecting] = useState(false);
    const [editing, setEditing] = useState(false);
    const [error, setError] = useState('');
    async function finish(value) {
        setBusy(true);
        setError('');
        try { await decide(ticket, value); }
        catch (cause) { setError(describeError(cause)); }
        finally { setBusy(false); }
    }
    return (
        <section className={styles.ticket} onKeyDown={(event) => {
            if (event.key !== 'Escape') return;
            event.stopPropagation();
            if (busy || event.nativeEvent.isComposing) return;
            if (rejecting) setRejecting(false);
            else back();
        }}>
            <button className={styles.back} type="button" disabled={busy || editing} onClick={back}>
                <ArrowLeft size={15} aria-hidden="true" /> {t('chatbot.reviewer.list')}
            </button>
            {ticket.sender_id && <small>{ticket.sender_id} · {new Date(ticket.created_at).toLocaleString()}</small>}
            <strong>{ticket.question}</strong>
            <p>{t('chatbot.reviewer.ai')} · {ticket.original}</p>
            {ticket.proposed && <p>{t('chatbot.reviewer.suggestion')} · {ticket.proposed}</p>}
            {ticket.current_answer && <p>{t('chatbot.reviewer.current')} {ticket.base_version} · {ticket.current_answer}</p>}
            {ticket.reason && <p>{t('chatbot.reviewReason.' + ticket.reason)}</p>}
            {!draftAuth && <textarea aria-label={t('chatbot.reviewer.answer')} value={answer} rows={3} maxLength={8000} disabled={busy || rejecting}
                readOnly={outdated}
                onChange={(event) => setAnswer(event.target.value)} />}
            {editing && draftAuth ? <DraftEditor auth={draftAuth} expert ticket={ticket} outdated={outdated}
                historyId={ticket.history_id} original={ticket.original} onCancel={() => setEditing(false)}
                onResult={onResult} /> : outdated ? <p role="alert">{t('chatbot.reviewOutdated')}</p> : rejecting ? <>
                <p>{t('chatbot.reviewer.rejectPrompt')}</p>
                <button type="button" className={styles.reject} disabled={busy} onClick={() => finish()}>{t('chatbot.reviewer.confirmReject')}</button>
                <button type="button" disabled={busy} onClick={() => setRejecting(false)}>{t('chatbot.reviewCancel')}</button>
            </> : <>
                <button type="button" disabled={busy || !answer.trim()} onClick={() => finish(draftAuth ? answer : answer.trim())}>{t('chatbot.reviewer.approve')}</button>
                {draftAuth && <button type="button" disabled={busy} onClick={() => setEditing(true)}>{t('chatbot.reviewEdit')}</button>}
                <button type="button" disabled={busy} onClick={() => setRejecting(true)}>{t('chatbot.reviewer.reject')}</button>
            </>}
            {busy && <small>{t('chatbot.reviewer.saving')}</small>}
            {error && <small role="alert">{error}</small>}
        </section>
    );
}

function ReviewQueue({ pending, decide, hidden, describeError, draftAuth, onReviewed }) {
    const { t } = useTranslation();
    // Không gắn nháp đang sửa với phiên bản mới từ lần cập nhật hàng chờ tự động.
    const [ticket, setSelected] = useState(null);
    const [notice, setNotice] = useState('');
    const current = ticket && pending.find((row) => row.history_id === ticket.history_id);
    function completed(result) {
        if (result.status === 'published') setNotice(draftAuth
            ? [t('chatbot.reviewStatus.published', { version: result.version }),
                result.approved_by && t('chatbot.draft.' + result.approved_by), result.answer].filter(Boolean).join(' · ')
            : t('chatbot.reviewer.approved'));
        else if (result.status === 'rejected') setNotice(t('chatbot.reviewer.rejected'));
        else setNotice(t('chatbot.reviewer.changed'));
        setSelected(null);
    }
    return (
        <div className={styles.queue} hidden={hidden}>
            {notice && <div role="status">{notice}</div>}
            {ticket ? (
                <Ticket key={ticket.history_id} ticket={ticket} outdated={!current || current.base_version !== ticket.base_version}
                    draftAuth={draftAuth} onResult={result => { completed(result); onReviewed?.(); }}
                    decide={async (row, answer) => completed(await decide(row, answer))}
                    describeError={describeError} back={() => setSelected(null)} />
            ) : pending.length ? pending.map((row) => (
                <button type="button" className={styles.request} key={row.history_id}
                    onClick={() => { setNotice(''); setSelected(row); }}>
                    <span><small>{row.reason ? t('chatbot.reviewer.compare') : t('chatbot.reviewer.asked')}</small>{row.question}</span>
                    <ChevronRight size={18} aria-hidden="true" />
                </button>
            )) : <p className={styles.empty}><Inbox size={24} aria-hidden="true" />{t('chatbot.reviewer.empty')}</p>}
        </div>
    );
}

export default function ExpertTabs({ pending, decide, showQueue, setShowQueue, describeError, draftAuth, onReviewed }) {
    const { t } = useTranslation();
    return (<>
            <div className={styles.tabs} role="group" aria-label={t('chatbot.reviewer.tabs')}>
                <button type="button" aria-pressed={!showQueue} onClick={() => setShowQueue(false)}>{t('chatbot.reviewer.chat')}</button>
                <button type="button" aria-pressed={showQueue} onClick={() => setShowQueue(true)}>
                    {t('chatbot.reviewer.queue')} <span>{pending.length}</span>
                </button>
            </div>
            <ReviewQueue describeError={describeError} pending={pending} decide={decide} hidden={!showQueue}
                draftAuth={draftAuth} onReviewed={onReviewed} />
    </>);
}
