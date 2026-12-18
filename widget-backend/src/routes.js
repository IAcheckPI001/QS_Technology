import { randomUUID } from 'node:crypto';

import { AiServiceUnreachable } from './ai_client.js';
import { serveEmbed } from './embed.js';
import {
    CRM_SESSION_COOKIE,
    STAFF_SESSION_COOKIE,
    SESSION_COOKIE,
    SESSION_MAX_AGE,
    VISITOR_COOKIE,
    VISITOR_MAX_AGE,
    clearCookie,
    isUuid,
    readUuidCookie,
    serializeCookie,
} from './cookies.js';

const MAX_BODY_BYTES = 16 * 1024;
const MAX_CRM_TOKEN_CHARS = 4096;
const MAX_CHOICE_KEY_CHARS = 128;
// 403 do quyền duyệt (D-019–022), trả nguyên cho widget. Các 401/403 khác là lỗi key hoặc tích hợp, vẫn ẩn.
const RELAYED_FORBIDDEN = new Set(['reviewer_forbidden']);
// Cùng dạng doc_id với backend (documents/links.py): chữ, số, `_`, `.`, `-`.
const DOC_PATH = /^\/api\/docs\/([A-Za-z0-9][A-Za-z0-9_.-]{0,127})$/;

class HttpError extends Error {
    constructor(status, code, message) {
        super(message);
        this.status = status;
        this.code = code;
    }
}

// Lỗi trả trình duyệt cùng dạng với dịch vụ AI: {"detail": {code, message, request_id}}.
function sendJson(res, ctx, status, body) {
    res.writeHead(status, {
        'Content-Type': 'application/json; charset=utf-8',
        'Cache-Control': 'no-store',
        ...(ctx.cookies.length ? { 'Set-Cookie': ctx.cookies } : {}),
    });
    res.end(JSON.stringify(body));
}

function sendError(res, ctx, status, code, message) {
    ctx.outcome = code;
    sendJson(res, ctx, status, { detail: { code, message, request_id: ctx.requestId } });
}

export async function readJson(req, maxBytes = MAX_BODY_BYTES) {
    const chunks = [];
    let size = 0;
    for await (const chunk of req) {
        size += chunk.length;
        if (size > maxBytes) throw new HttpError(413, 'payload_too_large', 'Request body is too large.');
        chunks.push(chunk);
    }
    try {
        return JSON.parse(Buffer.concat(chunks).toString('utf8'));
    } catch {
        throw new HttpError(400, 'invalid_json', 'Request body must be valid JSON.');
    }
}

// Event `done` của dịch vụ AI có session_id (cho CRM); widget không cần nên gỡ ra,
// các event khác giữ nguyên. Dịch vụ AI phân tách event bằng "\n\n".
export function stripDoneSessionId(block, onDone) {
    const lines = block.split('\n');
    if (!lines.includes('event: done')) return block;
    return lines.map((line) => {
        if (!line.startsWith('data: ')) return line;
        try {
            const { session_id: _sessionId, ...payload } = JSON.parse(line.slice(6));
            onDone?.(payload.history_id);
            return `data: ${JSON.stringify(payload)}`;
        } catch {
            return line;
        }
    }).join('\n');
}

async function pipeSse(body, res, onDone) {
    const decoder = new TextDecoder();
    let buffer = '';
    for await (const chunk of body) {
        buffer += decoder.decode(chunk, { stream: true });
        let boundary;
        while ((boundary = buffer.indexOf('\n\n')) !== -1) {
            res.write(`${stripDoneSessionId(buffer.slice(0, boundary), onDone)}\n\n`);
            buffer = buffer.slice(boundary + 2);
        }
    }
    buffer += decoder.decode();
    if (buffer) res.write(stripDoneSessionId(buffer, onDone));
}

async function readDetail(response) {
    try {
        const payload = await response.json();
        return payload?.detail && typeof payload.detail === 'object' && !Array.isArray(payload.detail)
            ? payload.detail
            : {};
    } catch {
        return {};
    }
}

export function createRouter({ config, ai, logger = console }) {
    const cookieOptions = { secure: config.cookieSecure, demo: config.demo, partitioned: config.partitioned };
    // DEV only. One measurement per delivered turn, tied to the staff cookie.
    const pendingTimings = new Map();
    function rememberTurn(historyId, sessionId) {
        if (!isUuid(historyId) || !isUuid(sessionId)) return;
        if (pendingTimings.size >= 1024) pendingTimings.delete(pendingTimings.keys().next().value);
        pendingTimings.set(historyId, { session: sessionId.toLowerCase(), expires: Date.now() + 60000 });
    }

    async function postTiming(req, res) {
        if (!config.widgetTiming) throw new HttpError(404, 'not_found', 'Route not found.');
        assertOrigin(req, true);
        const body = await readJson(req, 512);
        const { history_id, status_ms, first_ms, done_ms } = body ?? {};
        const valid = value => Number.isInteger(value) && value >= 0 && value <= 300000;
        if (!isUuid(history_id) || !valid(first_ms) || !valid(done_ms) || first_ms > done_ms
            || (status_ms !== null && (!valid(status_ms) || status_ms > first_ms))
            || Object.keys(body).length !== 4) {
            throw new HttpError(400, 'invalid_request', 'Invalid timing.');
        }
        const turn = pendingTimings.get(history_id);
        if (turn && turn.expires > Date.now() && turn.session === readUuidCookie(req, STAFF_SESSION_COOKIE)) {
            pendingTimings.delete(history_id);
            logger.info(`widget_timing history_id=${history_id} status_ms=${status_ms ?? '-'} first_ms=${first_ms} done_ms=${done_ms}`);
        }
        res.writeHead(204);
        res.end();
    }

    // Chống CSRF: request xác thực bằng cookie chỉ nhận từ origin của widget. Không có
    // Origin (curl, server-to-server) thì không phải request cross-site của trình duyệt.
    function assertOrigin(req, required = false) {
        const origin = req.headers.origin;
        if ((required || origin) && !config.allowedOrigins.has(origin)) {
            throw new HttpError(403, 'origin_not_allowed', 'This origin is not allowed.');
        }
    }

    function ensureVisitor(req, ctx) {
        if (readUuidCookie(req, VISITOR_COOKIE)) return;
        ctx.cookies.push(serializeCookie(VISITOR_COOKIE, randomUUID(), { ...cookieOptions, maxAge: VISITOR_MAX_AGE }));
    }

    // Lỗi từ dịch vụ AI: lỗi key/cấu hình (401/403) và lỗi server khác 503 không lộ cho trình duyệt.
    // Riêng 403 nghiệp vụ duyệt (vai trò không được làm thao tác này) trả nguyên, không phải lỗi cấu hình.
    async function relayError(res, ctx, upstream, detail) {
        const status = upstream.status;
        const upstreamDetail = detail ?? await readDetail(upstream);
        const business = status === 403 && RELAYED_FORBIDDEN.has(upstreamDetail.code);
        if (!business && (status === 401 || status === 403 || (status >= 500 && status !== 503))) {
            logger.error(
                `AI service request failed status=${status} code=${upstreamDetail.code ?? '-'} `
                + `request_id=${ctx.requestId} ai_request_id=${upstream.headers.get('x-request-id') ?? '-'}`,
            );
            return sendError(res, ctx, 502, 'chat_unavailable', 'Chat is temporarily unavailable. Please try again.');
        }
        return sendError(
            res,
            ctx,
            status,
            upstreamDetail.code ?? `http_${status}`,
            upstreamDetail.message ?? 'Chat request failed.',
        );
    }

    // Token CRM của nhân viên (tùy chọn) để tool báo cáo gọi API CRM. Không log giá trị.
    function readCrmAccessToken(payload) {
        const raw = payload?.crm_access_token;
        if (raw === undefined || raw === null) return undefined;
        const token = typeof raw === 'string' ? raw.trim() : '';
        if (!token || token.length > MAX_CRM_TOKEN_CHARS) {
            throw new HttpError(400, 'invalid_request', `crm_access_token must be 1-${MAX_CRM_TOKEN_CHARS} characters.`);
        }
        return token;
    }

    function readMessageText(payload) {
        const text = payload?.message?.text;
        if (typeof text !== 'string' || !text.trim()) {
            throw new HttpError(400, 'invalid_request', 'message.text is required.');
        }
        return text;
    }

    // Nút đã bấm của event `choice` (tùy chọn): chỉ chuyển khi đúng dạng, sai dạng thì bỏ (dịch vụ AI cũng bỏ
    // và xử lý text như tin nhắn thường). Dịch vụ AI tự kiểm ref với lựa chọn đang chờ của phiên.
    function readChoiceRef(payload) {
        const ref = payload?.message?.choice_ref;
        if (!ref || typeof ref !== 'object') return undefined;
        const key = typeof ref.key === 'string' ? ref.key.trim() : '';
        if (!isUuid(ref.choice_id) || !key || key.length > MAX_CHOICE_KEY_CHARS) return undefined;
        return { choice_id: ref.choice_id, key };
    }

    function readMessage(payload) {
        const text = readMessageText(payload);
        const choiceRef = readChoiceRef(payload);
        return choiceRef ? { text, choice_ref: choiceRef } : { text };
    }

    // Phần chung của các route chat: session theo cookie `cookieName`, `send(sessionId, signal)`
    // gọi endpoint chat tương ứng của dịch vụ AI.
    async function proxyChat(req, res, ctx, { cookieName, send }) {
        // Trình duyệt ngắt → huỷ request tới dịch vụ AI (dịch vụ ghi lượt 'cancelled').
        const controller = new AbortController();
        res.on('close', () => {
            if (!res.writableFinished) controller.abort();
        });

        let sessionId = readUuidCookie(req, cookieName);
        let upstream = await send(sessionId, controller.signal);
        if (upstream.status === 404 && sessionId) {
            const detail = await readDetail(upstream);
            if (detail.code !== 'session_not_found') return relayError(res, ctx, upstream, detail);
            // Session cũ không còn (hết hạn, bị thu hồi): bắt đầu hội thoại mới một lần.
            ctx.cookies.push(clearCookie(cookieName, cookieOptions));
            sessionId = null;
            upstream = await send(null, controller.signal);
        }
        if (!upstream.ok) return relayError(res, ctx, upstream);

        const nextSessionId = upstream.headers.get('x-session-id');
        if (isUuid(nextSessionId)) {
            // Đặt trước khi stream: sau khi gửi header thì không đặt cookie được nữa.
            ctx.cookies.push(serializeCookie(cookieName, nextSessionId.toLowerCase(), {
                ...cookieOptions,
                maxAge: SESSION_MAX_AGE,
            }));
        }
        res.writeHead(200, {
            'Content-Type': 'text/event-stream; charset=utf-8',
            'Cache-Control': 'no-cache, no-transform',
            'X-Accel-Buffering': 'no',
            ...(ctx.cookies.length ? { 'Set-Cookie': ctx.cookies } : {}),
        });
        try {
            const onDone = config.widgetTiming && cookieName === STAFF_SESSION_COOKIE
                ? historyId => rememberTurn(historyId, nextSessionId) : undefined;
            if (upstream.body) await pipeSse(upstream.body, res, onDone);
        } catch {
            ctx.outcome = controller.signal.aborted ? 'client_disconnected' : 'ai_stream_interrupted';
        } finally {
            res.end();
        }
    }

    async function postChat(req, res, ctx) {
        assertOrigin(req);
        ensureVisitor(req, ctx);
        const payload = await readJson(req);
        const message = readMessage(payload);
        const clientContext = payload.client_context && typeof payload.client_context === 'object'
            ? payload.client_context
            : undefined;
        const idempotencyKey = isUuid(req.headers['idempotency-key']) ? req.headers['idempotency-key'] : undefined;

        return proxyChat(req, res, ctx, {
            cookieName: SESSION_COOKIE,
            send: (sessionId, signal) => ai.chatWebsite({
                sessionId,
                message,
                clientContext,
                idempotencyKey,
                signal,
            }),
        });
    }

    // Route thử dùng key cũ. Nhánh staff dùng key riêng, xác minh lại token cho mỗi thao tác.
    async function postCrmChat(req, res, ctx, staff = false, review = false) {
        if (staff ? !config.staffApiKey : !config.crmApiKey) throw new HttpError(404, 'not_found', 'Route not found.');
        assertOrigin(req, staff && (config.userIdOnly || config.partitioned));
        ensureVisitor(req, ctx);
        const payload = await readJson(req, review ? 48 * 1024 : MAX_BODY_BYTES);
        const message = review ? null : readMessage(payload);
        const userId = typeof payload?.user_id === 'string' ? payload.user_id.trim() : '';
        if (!userId || userId.length > 128) {
            // Chỉ log độ dài, không log giá trị (có thể là token).
            logger.info(`crm chat rejected user_id request_id=${ctx.requestId} length=${userId.length}`);
            throw new HttpError(400, 'invalid_request', 'user_id is required (1-128 characters).');
        }
        const declared = staff && config.userIdOnly;
        const crmAccessToken = declared && (review || !config.agentIds.has(userId))
            ? undefined : readCrmAccessToken(payload);
        if (staff && !declared) {
            let verified;
            try {
                verified = await ai.staffIdentity(crmAccessToken, userId);
            } catch {
                throw new HttpError(503, 'identity_unavailable', 'CRM identity is unavailable.');
            }
            if (verified !== userId) throw new HttpError(401, 'invalid_identity', 'CRM identity required.');
        }
        if (review) {
            // Chuyên gia có thể duyệt trước khi chat. Danh tính đã đối chiếu token ở trên,
            // không nhận role, tenant, reviewer_id hay session_id do trình duyệt gửi.
            const { action, history_id, decision, correction, version } = payload;
            if (['draft', 'draft_context', 'draft_confirm', 'draft_cancel'].includes(action)) {
                const { queue_version, draft_id, revision, digest, previous, mode, content } = payload;
                const queued = queue_version !== undefined;
                const needsId = action === 'draft_confirm' || action === 'draft_cancel';
                if (!isUuid(history_id) || (needsId && !isUuid(draft_id))
                    || (queued && (!Number.isSafeInteger(queue_version) || queue_version < 0))) {
                    throw new HttpError(400, 'invalid_request', 'Invalid draft request.');
                }
                const sessionId = queued ? undefined : readUuidCookie(req, STAFF_SESSION_COOKIE);
                if (!queued && !sessionId) throw new HttpError(404, 'session_not_found', 'No CRM session.');
                const upstream = await ai.staffDraft({
                    userId, sessionId, action, history_id, queue_version, draft_id, revision, digest,
                    previous: previous && { draft_id: previous.draft_id, revision: previous.revision, digest: previous.digest },
                    mode, content, confirmed_question: payload.confirmed_question,
                    confirmed_version: payload.confirmed_version,
                });
                if (!upstream.ok) return relayError(res, ctx, upstream);
                return sendJson(res, ctx, 200, await upstream.json());
            }
            if (action === 'access' || action === 'pending' || action === 'resolve') {
                if (action === 'resolve' && (!isUuid(history_id) || !['approve', 'reject'].includes(decision)
                    || !Number.isSafeInteger(version) || version < 0)) {
                    throw new HttpError(400, 'invalid_request', 'Invalid review decision.');
                }
                const upstream = await ai.staffReview({ userId, action, historyId: history_id, decision, correction, version });
                if (!upstream.ok) return relayError(res, ctx, upstream);
                return sendJson(res, ctx, 200, await upstream.json());
            }
            const sessionId = readUuidCookie(req, STAFF_SESSION_COOKIE);
            const statusOnly = payload.action === 'status';
            if (statusOnly && !sessionId) return sendJson(res, ctx, 200, []);
            if (!sessionId) throw new HttpError(404, 'session_not_found', 'No CRM session.');
            if (statusOnly ? (!Array.isArray(payload.history_ids) || !payload.history_ids.every(isUuid))
                : (!isUuid(payload.history_id) || !['ask', 'edit', 'confirm'].includes(payload.action))) {
                throw new HttpError(400, 'invalid_request', 'Invalid review request.');
            }
            const upstream = await ai.staffReview({
                sessionId, userId, historyId: payload.history_id, historyIds: payload.history_ids,
                action: payload.action, proposed: payload.proposed,
            });
            if (statusOnly && upstream.status === 404) return sendJson(res, ctx, 200, []);
            if (!upstream.ok) return relayError(res, ctx, upstream);
            if (statusOnly) return sendJson(res, ctx, 200, await upstream.json());
            // Chỉ chuyển trường của contract; `reason` cho biết vì sao bị chuyển chuyên gia (D-020).
            const result = await upstream.json();
            const { status, answer, reason } = result;
            return sendJson(res, ctx, 200, { history_id: result.history_id, status, answer, version: result.version, reason });
        }
        const idempotencyKey = isUuid(req.headers['idempotency-key']) ? req.headers['idempotency-key'] : undefined;

        // Đổi user_id giữa các lượt: dịch vụ AI trả session_not_found → proxyChat mở session mới.
        return proxyChat(req, res, ctx, {
            cookieName: staff ? STAFF_SESSION_COOKIE : CRM_SESSION_COOKIE,
            send: (sessionId, signal) => ai.chatCrm({
                staff,
                sessionId,
                userId,
                crmAccessToken,
                message,
                idempotencyKey,
                signal,
            }),
        });
    }

    async function getHistory(req, res, ctx) {
        ensureVisitor(req, ctx);
        const sessionId = readUuidCookie(req, SESSION_COOKIE);
        if (!sessionId) return sendJson(res, ctx, 200, { messages: [] });

        const upstream = await ai.history(sessionId);
        if (upstream.status === 404) {
            ctx.cookies.push(clearCookie(SESSION_COOKIE, cookieOptions));
            return sendJson(res, ctx, 200, { messages: [] });
        }
        if (!upstream.ok) return relayError(res, ctx, upstream);
        const data = await upstream.json();
        // Không trả session_id: trình duyệt không cần và không nên thấy giá trị này.
        return sendJson(res, ctx, 200, { messages: Array.isArray(data?.messages) ? data.messages : [] });
    }

    async function postReset(req, res, ctx) {
        assertOrigin(req);
        ensureVisitor(req, ctx);
        ctx.cookies.push(clearCookie(SESSION_COOKIE, cookieOptions), clearCookie(CRM_SESSION_COOKIE, cookieOptions));
        if (config.staffApiKey) ctx.cookies.push(clearCookie(STAFF_SESSION_COOKIE, cookieOptions));
        res.writeHead(204, { 'Set-Cookie': ctx.cookies });
        res.end();
    }

    // Bấm số trích dẫn: trình duyệt mở tab mới tới đây (không có Origin, không cần cookie), BFF chuyển tiếp tới link
    // PDF đã ký mới; phần #page=N của URL được trình duyệt giữ qua chuyển hướng. Link cố định nên mở lại từ lịch sử vẫn được.
    async function getDocument(req, res, ctx, docId) {
        const upstream = await ai.documentLink(docId);
        const location = upstream.headers.get('location');
        if (upstream.status >= 300 && upstream.status < 400 && location?.startsWith('https://')) {
            res.writeHead(302, { Location: location, 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer' });
            return res.end();
        }
        ctx.outcome = upstream.status === 404 ? 'document_not_found' : 'document_unavailable';
        const status = upstream.status === 404 ? 404 : 502;
        res.writeHead(status, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
        return res.end('<!doctype html><meta charset="utf-8"><title>QS Technology</title>'
            + '<p>Không mở được tài liệu này. Vui lòng thử lại sau.</p><p>This document could not be opened. Please try again later.</p>');
    }

    const routes = {
        'POST /api/chat/staff/timing': postTiming,
        'POST /api/chat/staff/logout': (req, res, ctx) => {
            if (!config.staffApiKey) throw new HttpError(404, 'not_found', 'Route not found.');
            assertOrigin(req, config.userIdOnly || config.partitioned);
            ctx.cookies.push(clearCookie(STAFF_SESSION_COOKIE, cookieOptions));
            return sendJson(res, ctx, 200, { status: 'ok' });
        },
        'POST /api/chat': postChat,
        'POST /api/chat/crm': postCrmChat,
        'POST /api/chat/staff': (req, res, ctx) => postCrmChat(req, res, ctx, true),
        'POST /api/chat/staff/reviews': (req, res, ctx) => postCrmChat(req, res, ctx, true, true),
        'GET /api/chat/history': getHistory,
        'POST /api/chat/reset': postReset,
        'GET /health': (req, res, ctx) => sendJson(res, ctx, 200, { status: 'ok' }),
    };

    return async function handle(req, res) {
        const started = Date.now();
        const ctx = { requestId: randomUUID(), outcome: 'ok', cookies: [] };
        const path = new URL(req.url ?? '/', 'http://widget.local').pathname;
        res.setHeader('X-Request-ID', ctx.requestId);
        try {
            if (req.method === 'GET' && path.startsWith('/qs-chat/') && config.parents?.size) {
                return await serveEmbed(req, res, config);
            }
            const doc = req.method === 'GET' && DOC_PATH.exec(path);
            const route = doc ? (r, s, c) => getDocument(r, s, c, doc[1]) : routes[`${req.method} ${path}`];
            if (!route) throw new HttpError(404, 'not_found', 'Route not found.');
            await route(req, res, ctx);
        } catch (error) {
            if (res.headersSent) {
                ctx.outcome = 'internal_error';
                res.destroy();
            } else if (error instanceof HttpError) {
                sendError(res, ctx, error.status, error.code, error.message);
            } else if (error instanceof AiServiceUnreachable) {
                logger.error(`AI service unreachable request_id=${ctx.requestId}: ${error.cause?.message ?? error.message}`);
                sendError(res, ctx, 502, 'ai_service_unreachable', 'Chat service is unreachable. Please try again.');
            } else if (error?.name === 'AbortError') {
                ctx.outcome = 'client_disconnected';
                res.destroy();
            } else {
                logger.error(`Widget request failed request_id=${ctx.requestId}`, error);
                sendError(res, ctx, 500, 'internal_error', 'Unexpected error. Please try again.');
            }
        } finally {
            // Chỉ metadata: không log key, nội dung tin nhắn, visitor_id hay session_id.
            logger.info(
                `widget_request request_id=${ctx.requestId} method=${req.method} path=${path} `
                + `status=${res.statusCode} outcome=${ctx.outcome} duration_ms=${Date.now() - started}`,
            );
        }
    };
}
