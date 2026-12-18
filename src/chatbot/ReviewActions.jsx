import { useEffect, useRef, useState } from 'react';
import { Pencil } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { reviewCrmAnswer } from '../services/chatbot.service.js';
import styles from './Chatbot.module.css';
import DraftEditor from './DraftEditor.jsx';

// Mã nguồn [S1], [S1, S2] chỉ có nghĩa trong lượt gốc; backend cũng bỏ khi lưu (sources.without_source_ids).
const SOURCE_REFS = /\s*\[[^[\]]*\bS\d+\b[^[\]]*\]/g;
const withoutSourceRefs = (text) => String(text || '').replace(SOURCE_REFS, '').trim();

export default function ReviewActions({ auth, message, onResult, submit = reviewCrmAnswer, describeError, editOnly = false, drafts = false }) {
    const { t } = useTranslation();
    const [confirmation, setConfirmation] = useState(null);
    const [draft, setDraft] = useState(null);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState('');
    const request = useRef(null);
    const groupRef = useRef(null);
    const draftRef = useRef(null);
    const editRef = useRef(null);
    useEffect(() => () => request.current?.abort(), []);

    const editing = draft !== null;
    const result = message.review;
    const original = editOnly && result ? result.answer : withoutSourceRefs(message.content);
    // Mở ô Sửa: đưa cả ô và hai nút vào khung nhìn, đặt con trỏ ở cuối nội dung.
    useEffect(() => {
        if (!editing) return;
        const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
        groupRef.current?.scrollIntoView?.({ block: 'nearest', behavior: reduce ? 'instant' : 'smooth' });
        const box = draftRef.current;
        if (box) {
            box.focus({ preventScroll: true });
            box.setSelectionRange(box.value.length, box.value.length);
            box.scrollTop = box.scrollHeight;
        }
    }, [editing]);

    const cancel = () => {
        setConfirmation(null);
        setDraft(null);
        setError('');
        requestAnimationFrame(() => editRef.current?.focus());
    };

    const send = async (action) => {
        if (request.current) return;
        const controller = new AbortController();
        request.current = controller;
        setBusy(true);
        setError('');
        try {
            const result = await submit(auth, {
                history_id: message.historyId, action,
                ...(action === 'edit' ? { proposed: draft.trim() } : {}),
            }, controller.signal);
            if (!controller.signal.aborted && action === 'draft_context') {
                if (result.question) setConfirmation(result);
                else setDraft('');
                return;
            }
            if (!controller.signal.aborted && result.history_id === message.historyId) {
                onResult(result);
                setDraft(null);
                if (editOnly) requestAnimationFrame(() => editRef.current?.focus());
            }
        } catch (err) {
            if (!controller.signal.aborted) {
                const messageKey = err.code === 'turn_not_reviewable' ? 'reviewUnavailable'
                    : err.code === 'review_outdated' ? 'reviewOutdated' : 'reviewError';
                setError(describeError?.(err) || t('chatbot.' + messageKey));
            }
        } finally {
            request.current = null;
            setBusy(false);
        }
    };

    const summary = result && (
        <div role="status" className={styles.reviewResult}>
            <strong>{t(`chatbot.reviewStatus.${result.status}`, { version: result.version })}</strong>
            {result.approved_by && <span> · {t('chatbot.draft.' + result.approved_by)}</span>}
            {result.reason && <p>{t(`chatbot.reviewReason.${result.reason}`)}</p>}
            {result.answer && result.answer !== message.content && <p>{result.answer}</p>}
        </div>
    );
    if (result && result.status !== 'local') return summary;
    if (confirmation && !editing) return <div role="group" className={styles.reviewResult}>
        <p>{t('chatbot.reviewFullQuestion', { version: confirmation.base_version })}</p>
        <strong>{confirmation.question}</strong>
        <div>
            <button type="button" className={styles.choiceButton} onClick={() => setDraft('')}>{t('chatbot.reviewEdit')}</button>
            <button type="button" className={styles.choiceButton} onClick={cancel}>{t('chatbot.reviewCancel')}</button>
        </div>
    </div>;
    if (drafts && editing) return <DraftEditor confirmation={confirmation} auth={auth} submit={submit} historyId={message.historyId}
        original={original} expert={editOnly} onResult={onResult} onCancel={cancel} />;
    const openEditor = () => {
        if (drafts && /^(còn|vậy)\s+\S+(\s+thì\s+sao)?\??$/iu.test(message.question?.trim() || '')) {
            return send('draft_context');
        }
        setDraft(drafts ? '' : original);
    };
    const button = (action, label, disabled = false) => (
        <button type="button" ref={label === 'reviewEdit' ? editRef : undefined} className={styles.choiceButton} disabled={busy || disabled}
            onClick={action}>{t(`chatbot.${label}`)}</button>
    );
    if (editOnly && !editing) {
        return (<>
            {summary}
            {error && <p role="alert">{error}</p>}
            <button type="button" ref={editRef} disabled={busy} className={styles.expertEdit} onClick={openEditor}>
                <Pencil size={14} aria-hidden="true" />
                {t('chatbot.reviewEdit')}
            </button>
        </>);
    }
    return (
        <div ref={groupRef} className={`${styles.choiceGroup} ${editing ? styles.reviewEditing : ''}`} aria-busy={busy}
            onKeyDown={(event) => {
                if (!editing || event.key !== 'Escape') return;
                event.stopPropagation();
                if (!busy && !event.nativeEvent.isComposing) cancel();
            }}>
            {!editing ? (
                <>
                    {button(() => send('ask'), 'askReviewer')}
                    {button(openEditor, 'reviewEdit')}
                    {button(() => send('confirm'), 'reviewConfirm')}
                </>
            ) : (
                <>
                    <textarea ref={draftRef} className={styles.reviewDraft} value={draft} rows={editOnly ? 4 : 8} maxLength={8000}
                        aria-label={t('chatbot.reviewEdit')} disabled={busy} onChange={(e) => setDraft(e.target.value)} />
                    {button(() => send('edit'), 'reviewSubmit', !draft.trim() || draft.trim() === original)}
                    {button(cancel, 'reviewCancel')}
                </>
            )}
            {error && <span role="alert">{error}</span>}
            {busy && <span role="status">Đang kiểm tra và lưu…</span>}
        </div>
    );
}
