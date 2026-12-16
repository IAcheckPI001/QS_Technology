import { useLayoutEffect, useRef } from 'react';

// DEV iframe only. Sample the rendered DOM at a frame boundary, independently of SSE arrival.
export function useWidgetTiming(list, last, hidden) {
    const current = useRef(null);
    useLayoutEffect(() => {
        if (!document.documentElement.hasAttribute('data-qs-timing')) return;
        const drop = () => { current.current = null; };
        document.addEventListener('visibilitychange', drop);
        return () => {
            drop();
            document.removeEventListener('visibilitychange', drop);
        };
    }, []);

    useLayoutEffect(() => {
        const turn = current.current;
        if (!turn) return;
        if (hidden || document.hidden || last?.id !== turn.id || last.activity?.phase === 'error') {
            current.current = null;
            return;
        }
        turn.historyId = last.historyId;
        if (turn.pending || (turn.first != null && !turn.historyId)) return;
        turn.pending = true;
        requestAnimationFrame(() => {
            if (turn !== current.current) return;
            const article = list.current?.querySelector('article:last-of-type');
            const answer = article?.querySelector('.qs-chat-answer');
            const status = article?.querySelector('[role="status"]');
            const hasAnswer = answer?.getClientRects().length && answer.innerText.trim();
            const elapsed = Math.round(performance.now() - turn.start);
            if (status?.getClientRects().length && turn.first == null) turn.status ??= elapsed;
            if (hasAnswer) turn.first ??= elapsed;
            turn.pending = false;
            if (!hasAnswer || !turn.historyId) return;
            current.current = null;
            const body = JSON.stringify({
                history_id: turn.historyId, status_ms: turn.status ?? null,
                first_ms: turn.first, done_ms: elapsed,
            });
            // Best effort, outside the render and chat request paths.
            requestAnimationFrame(() => {
                fetch('/api/chat/staff/timing', {
                    method: 'POST', credentials: 'same-origin', keepalive: true,
                    headers: { 'Content-Type': 'application/json' }, body,
                }).catch(() => {});
            });
        });
    }, [hidden, last, list]);

    return id => {
        if (document.documentElement.hasAttribute('data-qs-timing') && !document.hidden) {
            current.current = { id, start: performance.now() };
        }
    };
}
