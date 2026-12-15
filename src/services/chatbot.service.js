

import {apiFetch} from './api.service.js'

import {getClientContext} from '../utils/client-context.js';
import {newMessageId} from '../utils/generate-message-id.js';

// Widget gọi widget-backend (cùng origin qua proxy /api), không gọi thẳng dịch vụ AI:
// service key, visitor_id và session_id đều nằm ở server/cookie HttpOnly.
export const WIDGET_API_URL = globalThis.document?.documentElement?.hasAttribute('data-qs-demo')
    ? '/demo' : (import.meta.env.VITE_WIDGET_API_URL || '').replace(/\/$/, '');

export const getChats = async (config = {}) => {
    const res = await apiFetch.get("/chats", config);
    return res.data;
};

export const getChatHistory = async (sessionId, config = {}) => {
    const res = await apiFetch.get(`/chatbot/sessions/${sessionId}/history`, config);
    return res.data;
};

export const listChatConversations = async (params = {}, config = {}) => {
    const res = await apiFetch.get('/chatbot/conversations', { ...config, params });
    return res.data;
};

export const getRetrievalSnapshot = async (sessionId, config = {}) => {
    const res = await apiFetch.get(`/chatbot/sessions/${sessionId}/retrieval`, config);
    return res.data;
};

export const listSupportChatSessions = async (config = {}) => {
    const res = await apiFetch.get("/support-chat/sessions", config);
    return res.data;
};

export const createSupportChatSession = async (productModels = [], config = {}) => {
    const res = await apiFetch.post("/support-chat/sessions", { product_models: productModels }, config);
    return res.data;
};

export const getSupportChatMessages = async (sessionId, config = {}) => {
    const res = await apiFetch.get(`/support-chat/sessions/${sessionId}/messages`, config);
    return res.data;
};

export const prepareLearning = async (sessionId, config = {}) => {
    const res = await apiFetch.post("/ai/learning", {
        schema_version: "1.0",
        session_id: sessionId,
        retry_failed: false,
    }, config);
    return res.data;
};

export class ChatStreamError extends Error {
    constructor(message, code = 'chat_stream_error') {
        super(message);
        this.name = 'ChatStreamError';
        this.code = code;
    }
}

const readErrorDetail = async (response) => {
    try {
        const payload = await response.json();
        return payload.detail && typeof payload.detail === 'object' ? payload.detail : {};
    } catch {
        return {}; // non-JSON proxy errors use the status fallback
    }
};

// Lịch sử hội thoại hiện tại của khách; widget-backend đọc session từ cookie.
export const getWidgetHistory = async ({ signal } = {}) => {
    const response = await fetch(`${WIDGET_API_URL}/api/chat/history`, {
        credentials: 'include',
        headers: { Accept: 'application/json' },
        signal,
    });
    if (!response.ok) {
        const detail = await readErrorDetail(response);
        throw new ChatStreamError(detail.message || `History request failed (${response.status})`, detail.code);
    }
    return response.json();
};

// POST requires fetch (EventSource only supports GET). The backend uses SSE framing.
// Session hết hạn được widget-backend tự mở lại; trình duyệt không giữ session_id.
const streamSse = async (path, body, { signal, onChunk, onSources, onStatus, onChoice, onDone } = {}) => {
    const response = await fetch(`${WIDGET_API_URL}${path}`, {
        method: 'POST',
        credentials: 'include',
        headers: {
            'Content-Type': 'application/json',
            Accept: 'text/event-stream',
            'Idempotency-Key': newMessageId(),
        },
        body: JSON.stringify(body),
        signal,
    });
    const detail = response.ok ? null : await readErrorDetail(response);

    if (!response.ok) {
        const details = typeof detail?.message === 'string'
            ? detail.message
            : `Chat request failed (${response.status})`;
        throw new ChatStreamError(details, detail?.code || `http_${response.status}`);
    }

    if (!response.body) {
        throw new Error('The chat service did not return a readable response stream.');
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let eventName = 'message';
    let eventData = [];
    let receivedDone = false;

    const dispatchEvent = () => {
        if (eventData.length === 0) {
            eventName = 'message';
            return;
        }
        const rawData = eventData.join('\n');
        try {
            const payload = JSON.parse(rawData);
            if (eventName === 'delta' && typeof payload.text === 'string') onChunk?.(payload.text);
            // D-014: nguồn đã trích dẫn kèm ảnh (URL ký ngắn hạn); client cũ bỏ qua event này.
            if (eventName === 'sources' && Array.isArray(payload.items)) onSources?.(payload.items);
            // WU-17 đợt 3A: bước xử lý (mã + số đếm), contract đề xuất; backend chưa phát thì không có event này.
            if (eventName === 'status' && payload && typeof payload.step === 'string') onStatus?.(payload);
            // D-017: phương án khi bot hỏi lại (cờ CHAT_CHOICE_EVENTS_ENABLED), đến sau delta/sources, trước done.
            if (eventName === 'choice' && payload && Array.isArray(payload.options) && payload.options.length) onChoice?.(payload);
            if (eventName === 'done') {
                receivedDone = true;
                onDone?.(payload);
            }
            if (eventName === 'error') throw new ChatStreamError(payload.message || 'Chat service failed.', payload.code);
        } catch (error) {
            if (error instanceof ChatStreamError) throw error;
            throw new ChatStreamError('The chat service returned an invalid stream event.', 'invalid_stream_event');
        } finally {
            eventName = 'message';
            eventData = [];
        }
    };

    const consumeLine = (line) => {
        if (line === '') return dispatchEvent();
        if (line.startsWith(':')) return; // SSE heartbeat
        const separator = line.indexOf(':');
        const field = separator < 0 ? line : line.slice(0, separator);
        const value = separator < 0 ? '' : line.slice(separator + 1).replace(/^ /, '');
        if (field === 'event') eventName = value;
        if (field === 'data') eventData.push(value);
    };

    try {
        while (true) {
            const { value, done } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            let newline;
            while ((newline = buffer.indexOf('\n')) !== -1) {
                let line = buffer.slice(0, newline);
                buffer = buffer.slice(newline + 1);
                if (line.endsWith('\r')) line = line.slice(0, -1);
                consumeLine(line);
            }
        }

        buffer += decoder.decode();
        if (buffer) consumeLine(buffer.replace(/\r$/, ''));
        dispatchEvent();
        if (!receivedDone) throw new ChatStreamError('The chat stream ended before completion.', 'incomplete_stream');
    } finally {
        reader.releaseLock();
    }
};

// choiceRef ({choice_id, key}): người dùng bấm nút của event `choice`; text là nhãn đã bấm.
const messageBody = (text, choiceRef) => (choiceRef ? { text, choice_ref: choiceRef } : { text });

export const streamChatbotResponse = (message, { choiceRef, ...options } = {}) => streamSse('/api/chat', {
    message: messageBody(message, choiceRef),
    client_context: getClientContext(),
}, options);

// Chỉ để kiểm thử kênh CRM: widget-backend proxy sang /chat/crm (route chỉ bật khi có
// CHATBOT_CRM_API_KEY). userId là dữ liệu mẫu, không phải nhân viên đã xác thực;
// crmAccessToken (tùy chọn) là token CRM để tool báo cáo gọi API CRM.
export const streamCrmChatbotResponse = (message, { userId, crmAccessToken, staff, choiceRef, ...options } = {}) => streamSse(staff ? '/api/chat/staff' : '/api/chat/crm', {
    user_id: userId,
    ...(crmAccessToken ? { crm_access_token: crmAccessToken } : {}),
    message: messageBody(message, choiceRef),
}, options);

export const reviewCrmAnswer = async (auth, payload, signal) => {
    const response = await fetch(`${WIDGET_API_URL}/api/chat/staff/reviews`, {
        method: 'POST', credentials: 'include', signal,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...payload, user_id: auth.user_id,
            crm_access_token: auth.localLab || globalThis.document?.documentElement?.hasAttribute('data-qs-id-only')
                ? undefined : auth.token }),
    });
    if (!response.ok) {
        const detail = await readErrorDetail(response);
        throw new ChatStreamError(detail.message || 'Review failed', detail.code);
    }
    return response.json();
};

export const checkSession = async () => {
  const res = await apiFetch.get("/check-session");
  return res.data;
};

export const checkAccount = async (user_key, passkey) =>{
    const res = await apiFetch.post("/check_account", { user_key, passkey });
    return res.data;
}

export const logout = async () =>{
    const res = await apiFetch.get("/logout");
    return res.data;
}

export const getBlogs = () => {
    return apiFetch.get("/blogs");
};

export const getBlogsUser = () => {
    return apiFetch.get("/manage_blogs");
};

export const getTags = () => {
    return apiFetch.get("/get_tags");
};

export const getTagsUser = () => {
    return apiFetch.get("/get_tags_user");
};

export const getListNickname = () => {
    return apiFetch.get("/get_nickname");
};
