import { useEffect, useRef, useState } from 'react';
import { Maximize2, Minimize2 } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { reviewCrmAnswer } from '../services/chatbot.service.js';
import styles from './Chatbot.module.css';

function proof({ draft_id, revision, digest }) {
    return { draft_id, revision, digest };
}

export default function DraftEditor({ auth, historyId, original, expert, ticket, onCancel, onResult,
    submit = reviewCrmAnswer, outdated = false, confirmation }) {
    const { t } = useTranslation();
    const [preview, setPreview] = useState(null);
    const [notes, setNotes] = useState(true);
    const [value, setValue] = useState('');
    const [lastNote, setLastNote] = useState('');
    const [expanded, setExpanded] = useState(false);
    const [busy, setBusy] = useState('');
    const [error, setError] = useState('');
    const [stale, setStale] = useState(false);
    const [latest, setLatest] = useState(null);
    const [retry, setRetry] = useState(false);
    const field = useRef(null);
    const group = useRef(null);
    const request = useRef(null);
    const d = (key, params) => t('chatbot.draft.' + key, params);
    const scope = { history_id: historyId, queue_version: ticket?.base_version };
    const unchanged = !notes && preview && value === preview.answer && !retry;
    const invalid = stale || outdated;
    useEffect(() => () => request.current?.abort(), []);
    useEffect(() => {
        if (busy) return;
        group.current?.scrollIntoView?.({ block: 'nearest' });
        field.current?.focus({ preventScroll: true });
    }, [notes, preview, expanded, busy]);

    async function perform(action) {
        if (request.current) return;
        const controller = new AbortController();
        request.current = controller;
        setBusy(action);
        setError('');
        const send = (data) => submit(auth, { ...scope, ...data }, controller.signal);
        try {
            if (action === 'draft_cancel') {
                if (preview) await send({ action, ...proof(preview) });
                if (!controller.signal.aborted) onCancel();
                return;
            }
            if (action === 'draft_context') {
                const current = await send({ action });
                if (!controller.signal.aborted) setLatest(current);
                return;
            }
            if (action === 'draft_confirm') {
                const result = await send({ action, ...proof(preview) });
                if (!controller.signal.aborted && result.history_id === historyId) onResult(result);
                return;
            }
            setRetry(true);
            const row = await send({ action, confirmed_question: confirmation?.question,
                confirmed_version: confirmation?.base_version, mode: notes ? 'notes' : 'rewrite', content: value,
                previous: preview ? proof(preview) : undefined });
            if (controller.signal.aborted) return;
            if (row.clarification) {
                setError(row.clarification);
                return;
            }
            if (row.history_id !== historyId || !row.answer || !row.digest) throw new Error('Invalid draft');
            setLastNote(value);
            setPreview(row);
            setValue(row.answer);
            setNotes(false);
            setRetry(false);
        } catch (err) {
            if (controller.signal.aborted) return;
            if (['review_outdated', 'draft_expired', 'review_already_resolved'].includes(err.code)) {
                if (action === 'draft_cancel') return onCancel();
                setStale(true);
            } else if (action === 'draft_confirm' && !ticket && !err.code) {
                // Nếu phản hồi bị mất sau commit, đọc trạng thái trước khi gửi lại cùng khóa.
                try {
                    const rows = await submit(auth, { action: 'status', history_ids: [historyId] }, controller.signal);
                    const result = rows.find(row => row.history_id === historyId);
                    if (result && !controller.signal.aborted) return onResult(result);
                } catch { /* Giữ nháp, lần thử lại vẫn dùng cùng mã. */ }
                setError(t('chatbot.reviewError'));
            } else {
                const key = { unsafe_knowledge: 'unsafe', draft_scope_changed: 'scope',
                    draft_unverified: 'unverified', draft_provider_unavailable: 'failed' }[err.code];
                setError(key ? d(key) : t('chatbot.reviewError'));
            }
        } finally {
            request.current = null;
            if (!controller.signal.aborted) setBusy('');
        }
    }

    function back() {
        setNotes(false);
        setValue(preview.answer);
        setError('');
    }

    return (
        <div ref={group} className={`${styles.reviewEditing} ${styles.draftEditor} ${expanded ? styles.draftFull : ''}`}
            aria-busy={!!busy} onKeyDown={event => {
                if (event.key !== 'Escape') return;
                event.stopPropagation();
                if (busy || event.nativeEvent.isComposing) return;
                if (expanded) setExpanded(false);
                else if (notes && preview && !invalid) back();
                else perform('draft_cancel');
            }}>
            <div className={styles.draftHead}>
                <strong>{notes ? d(preview ? 'more' : 'notes') : d('preview', { n: preview.revision })}</strong>
                <span>{d('unsaved')}</span>
                <button type="button" aria-label={d(expanded ? 'shrink' : 'expand')}
                    onClick={() => setExpanded(!expanded)}>
                    {expanded ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
                </button>
            </div>
            <textarea ref={field} className={styles.reviewDraft} rows={expert ? 4 : 8}
                maxLength={8000} readOnly={!!busy || invalid} value={value} onChange={e => setValue(e.target.value)}
                aria-label={notes ? d('placeholder') : d('answer')} placeholder={notes ? d('placeholder') : ''} />
            {preview && <details>
                <summary>{d('compare')}</summary>
                <p>{t('chatbot.reviewer.ai')} · {original}</p>
                {preview.current_answer && <p>{t('chatbot.reviewer.current')} {preview.base_version} · {preview.current_answer}</p>}
                <p>{d('last')} · {lastNote}</p>
                <p>{preview.changes}</p>
                {notes && <p>{preview.answer}</p>}
            </details>}
            {invalid ? <>
                <span role="alert">{t('chatbot.reviewOutdated')}</span>
                {latest && <p>{t('chatbot.reviewer.current')} {latest.base_version} · {latest.current_answer || d('none')}</p>}
            </> : <span role="status">{busy ? d(busy === 'draft' ? 'generating' : 'saving')
                : d(unchanged ? 'ready' : notes ? 'instructions' : 'changed')}</span>}
            {preview?.warnings?.length > 0 && !notes && !invalid && preview.warnings.map(code => (
                <span key={code} role="status" className={styles.draftWarning}>{d('warn_' + code)}</span>
            ))}
            {error && <span role="alert">{error}</span>}
            <div className={styles.draftButtons}>
                {!invalid && <button type="button" disabled={!!busy || !value.trim()}
                    onClick={() => perform(unchanged ? 'draft_confirm' : 'draft')}>{t('chatbot.reviewSubmit')}</button>}
                {invalid && !ticket && !latest && <button type="button" disabled={!!busy}
                    onClick={() => perform('draft_context')}>{d('current')}</button>}
                {latest && <button type="button" disabled={!!busy} onClick={() => {
                    setStale(false); setNotes(true); setValue(''); setPreview(null); setLatest(null); setError('');
                }}>{d('restart')}</button>}
                {unchanged && !invalid && <button type="button" disabled={!!busy}
                    onClick={() => { setNotes(true); setValue(''); setError(''); }}>{d('more')}</button>}
                {notes && preview && !invalid && <button type="button" disabled={!!busy} onClick={back}>{d('back')}</button>}
                <button type="button" disabled={!!busy} onClick={() => perform('draft_cancel')}>{t('chatbot.reviewCancel')}</button>
            </div>
        </div>
    );
}
