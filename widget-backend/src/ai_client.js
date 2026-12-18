export class AiServiceUnreachable extends Error {
    constructor(cause) {
        super('AI service is unreachable', { cause });
        this.name = 'AiServiceUnreachable';
    }
}

// Client gọi dịch vụ AI bằng service key. Timeout chỉ áp cho tới khi nhận header:
// sau đó stream SSE chạy bao lâu cũng được, chỉ dừng khi trình duyệt ngắt.
export function createAiClient(config, fetchImpl = fetch) {
    async function request(path, { method = 'GET', headers = {}, body, signal, apiKey = config.apiKey, redirect }) {
        const controller = new AbortController();
        const timer = setTimeout(() => controller.abort(new Error('AI response timeout')), config.aiResponseTimeoutMs);
        const onAbort = () => controller.abort(signal.reason);
        signal?.addEventListener('abort', onAbort, { once: true });
        try {
            return await fetchImpl(`${config.aiServiceUrl}${path}`, {
                method,
                headers: {
                    Authorization: `Bearer ${apiKey}`,
                    ...(body ? { 'Content-Type': 'application/json' } : {}),
                    ...headers,
                },
                body: body ? JSON.stringify(body) : undefined,
                signal: controller.signal,
                ...(redirect ? { redirect } : {}),
            });
        } catch (error) {
            if (signal?.aborted) throw error; // trình duyệt đã ngắt, không phải lỗi dịch vụ AI
            throw new AiServiceUnreachable(error);
        } finally {
            clearTimeout(timer);
            signal?.removeEventListener('abort', onAbort);
        }
    }

    return {
        chatWebsite({ sessionId, message, clientContext, idempotencyKey, signal }) {
            return request('/chat/website', {
                method: 'POST',
                headers: {
                    Accept: 'text/event-stream',
                    ...(idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {}),
                },
                body: {
                    schema_version: '1.0',
                    session_id: sessionId,
                    message,
                    ...(clientContext ? { client_context: clientContext } : {}),
                },
                signal,
            });
        },

        // Adapter dự kiến cho endpoint danh tính CRM. Không theo redirect mang theo token nhân viên.
        async staffIdentity(token) {
            if (!token) return null;
            const response = await fetchImpl(config.staffIdentityUrl, {
                redirect: 'error', signal: AbortSignal.timeout(5000),
                headers: { Authorization: `Bearer ${token}`, Accept: 'application/json' },
            });
            if (response.status === 401 || response.status === 403) return null;
            if (!response.ok) throw new AiServiceUnreachable();
            return (await response.json())?.user_id;
        },

        chatCrm({ sessionId, userId, crmAccessToken, message, idempotencyKey, signal, staff = false }) {
            return request('/chat/crm', {
                method: 'POST',
                apiKey: staff ? config.staffApiKey : config.crmApiKey,
                headers: {
                    Accept: 'text/event-stream',
                    ...(staff ? { 'X-QS-Widget': 'staff' } : {}),
                    ...(idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {}),
                },
                body: {
                    schema_version: '1.0',
                    user_id: userId,
                    ...(crmAccessToken ? { crm_access_token: crmAccessToken } : {}),
                    session_id: sessionId,
                    message,
                },
                signal,
            });
        },

        staffDraft({ userId, sessionId, action, history_id, queue_version, draft_id, revision, digest,
            previous, mode, content, confirmed_question, confirmed_version }) {
            const suffix = action === 'draft' ? '' : action === 'draft_context' ? '/context'
                : '/' + draft_id + (action === 'draft_confirm' ? '/confirm' : '/cancel');
            const fields = action === 'draft' ? { previous, mode, content, confirmed_question, confirmed_version }
                : action === 'draft_context' ? {} : { revision, digest };
            return request('/chat/crm/reviews/drafts' + suffix, {
                method: 'POST', apiKey: config.staffApiKey,
                body: { user_id: userId, session_id: sessionId, history_id, queue_version, ...fields },
            });
        },

        staffReview({ sessionId, userId, historyId, historyIds, action, proposed, decision, correction, version }) {
            if (action === 'access' || action === 'pending') {
                return request('/chat/crm/reviews/' + action, {
                    method: 'POST', apiKey: config.staffApiKey, body: { user_id: userId },
                });
            }
            if (action === 'resolve') {
                return request(`/chat/crm/reviews/${historyId}/resolve`, {
                    method: 'POST', apiKey: config.staffApiKey,
                    body: { user_id: userId, decision, correction, version },
                });
            }
            const identity = { session_id: sessionId, user_id: userId };
            if (action === 'status') {
                return request('/chat/crm/reviews/status', {
                    method: 'POST', apiKey: config.staffApiKey, body: { ...identity, history_ids: historyIds },
                });
            }
            return request('/chat/crm/reviews', {
                method: 'POST', apiKey: config.staffApiKey,
                body: { ...identity, history_id: historyId, action, proposed },
            });
        },

        // Link xem PDF đã ký mới của tài liệu nguồn; dịch vụ AI trả 307, BFF tự đọc Location (không theo).
        documentLink(docId) {
            return request(`/chat/docs/${encodeURIComponent(docId)}/view`, { redirect: 'manual' });
        },

        history(sessionId, { signal } = {}) {
            return request(`/chatbot/sessions/${encodeURIComponent(sessionId)}/history`, { signal });
        },
    };
}
