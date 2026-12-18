import assert from 'node:assert/strict';
import http from 'node:http';
import { after, before, beforeEach, describe, test } from 'node:test';

import { createWidgetServer } from '../src/server.js';
import { loadConfig } from '../src/config.js';

const API_KEY = 'qsk_0123456789abcdef_' + 'a'.repeat(43);
const CRM_API_KEY = 'qsk_fedcba9876543210_' + 'b'.repeat(43);
const ORIGIN = 'http://localhost:5173';
const SESSION_A = '11111111-1111-4111-8111-111111111111';
const SESSION_B = '22222222-2222-4222-8222-222222222222';
const SSE_BODY = 'event: delta\ndata: {"text":"Xin chào"}\n\nevent: done\ndata: {"request_id":"r1"}\n\n';

const listen = (server) => new Promise((resolve) => {
    server.listen(0, '127.0.0.1', () => resolve(server.address().port));
});

// Dịch vụ AI giả: ghi lại request, trả lời theo `ai.reply` của từng test.
const ai = { requests: [], reply: null };
const aiServer = http.createServer(async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const raw = Buffer.concat(chunks).toString('utf8');
    const request = { method: req.method, url: req.url, headers: req.headers, body: raw ? JSON.parse(raw) : null };
    ai.requests.push(request);
    ai.reply(request, res);
});

const sse = (sessionId) => (request, res) => {
    res.writeHead(200, { 'Content-Type': 'text/event-stream', 'X-Session-ID': sessionId });
    res.end(SSE_BODY);
};

const json = (status, body) => (request, res) => {
    res.writeHead(status, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify(body));
};

const logs = [];
const logger = { info: (line) => logs.push(line), error: (line) => logs.push(line) };
let widget;
let widgetPort;
let aiPort;

function call(path, { method = 'GET', headers = {}, body, port = widgetPort } = {}) {
    return new Promise((resolve, reject) => {
        const payload = body === undefined ? undefined : (typeof body === 'string' ? body : JSON.stringify(body));
        const req = http.request({
            host: '127.0.0.1',
            port,
            path,
            method,
            headers: {
                ...(payload ? { 'Content-Type': 'application/json' } : {}),
                ...headers,
            },
        }, (res) => {
            const chunks = [];
            res.on('data', (chunk) => chunks.push(chunk));
            res.on('end', () => resolve({
                status: res.statusCode,
                headers: res.headers,
                text: Buffer.concat(chunks).toString('utf8'),
                cookies: res.headers['set-cookie'] ?? [],
            }));
        });
        req.on('error', reject);
        if (payload) req.write(payload);
        req.end();
    });
}

const chat = (headers = {}, body = { message: { text: 'Địa chỉ công ty?' } }) => (
    call('/api/chat', { method: 'POST', headers: { Origin: ORIGIN, ...headers }, body })
);

const cookieValue = (cookies, name) => {
    const cookie = cookies.find((item) => item.startsWith(`${name}=`));
    return cookie === undefined ? undefined : cookie.slice(name.length + 1).split(';')[0];
};

test('staff routes are off by default and cannot reuse the unverified CRM route', async () => {
    assert.equal((await call('/api/chat/staff', { method: 'POST' })).status, 404);
    const env = { CHATBOT_API_KEY: API_KEY, CRM_WIDGET_API_KEY: CRM_API_KEY, CRM_WIDGET_IDENTITY_URL: 'https://identity/me' };
    assert.throws(() => loadConfig({ ...env, CHATBOT_CRM_API_KEY: CRM_API_KEY }));
    assert.throws(() => loadConfig({ ...env, CRM_WIDGET_IDENTITY_URL: 'http://identity/me' }));
});

test('SDK off by default, exact parent origin and logout clears only staff cookie', async () => {
    const env = { CHATBOT_API_KEY: API_KEY, CRM_WIDGET_API_KEY: CRM_API_KEY,
        CRM_WIDGET_IDENTITY_URL: 'https://identity/me', CRM_WIDGET_PARENT_ORIGINS: 'https://crm.example' };
    const frame = '/qs-chat/frame.html?parent=https%3A%2F%2Fcrm.example';
    assert.equal((await call(frame)).status, 404);
    for (const invalid of ['http://crm.example', '*', 'https://*.example', 'https://crm.example/x', 'null']) {
        assert.throws(() => loadConfig({ ...env, CRM_WIDGET_PARENT_ORIGINS: invalid }));
    }
    const server = createWidgetServer(loadConfig(env), { logger });
    const port = await listen(server);
    try {
        assert.equal((await call(frame + '.outside', { port })).status, 403);
        assert.equal((await call('/qs-chat/config.js', { port })).status, 404);
        const response = await call(frame, { port });
        assert.equal(response.status, 200);
        assert.match(response.headers['content-security-policy'], /frame-ancestors https:\/\/crm\.example;/);
        assert.equal(response.text.includes('data-local-lab'), false);
        assert.equal(response.text.includes(CRM_API_KEY), false);
        const logout = (Origin) => call('/api/chat/staff/logout', { port, method: 'POST', headers: { Origin } });
        assert.equal((await logout('https://outside.example')).status, 403);
        const cleared = await logout(ORIGIN);
        assert.equal(cleared.cookies.length, 1);
        assert.match(cleared.cookies[0], /^qs_staff_session=;.*Max-Age=0/);
    } finally {
        server.close();
    }
});

test('CRM DEV only passes tool tokens for agent chat, with partitioned session cookies', async () => {
    const origin = 'https://dev-ai.qstechnology.me';
    const parent = 'https://erp.qstcnc.com';
    const env = {
        CHATBOT_API_KEY: API_KEY, CRM_WIDGET_API_KEY: CRM_API_KEY,
        ALLOWED_ORIGINS: origin, CRM_WIDGET_PARENT_ORIGINS: parent,
        CRM_WIDGET_USER_ID_ONLY: 'true', CRM_WIDGET_AGENT_IDS: '["agent"]', CRM_DEV_EXTRA_AGENT_IDS: '["extra"]',
        AI_SERVICE_URL: 'http://127.0.0.1:8794', CRM_WIDGET_PARTITIONED: 'true', COOKIE_SECURE: 'true',
    };
    assert.throws(() => loadConfig({ ...env, COOKIE_SECURE: 'false' }));
    assert.throws(() => loadConfig({ ...env, AI_SERVICE_URL: 'http://127.0.0.1:8000' }));
    assert.throws(() => loadConfig({ ...env, CRM_WIDGET_IDENTITY_URL: 'https://identity/me' }));
    const calls = [];
    const server = createWidgetServer(loadConfig(env), { logger, fetchImpl: async (url, options) => {
        assert.ok(url.startsWith(env.AI_SERVICE_URL + '/chat/crm'));
        calls.push(JSON.parse(options.body));
        if (url.endsWith('/access')) return Response.json({ role: 'expert' });
        return new Response(SSE_BODY, { headers: { 'x-session-id': SESSION_A } });
    } });
    const port = await listen(server);
    const send = (route, user_id, headers = { Origin: origin }) => call('/api/chat/staff' + route, {
        port, method: 'POST', headers, body: { user_id, crm_access_token: 'tool-only', message: { text: 'F86' }, action: 'access' },
    });
    try {
        const frame = await call('/qs-chat/frame.html?parent=' + encodeURIComponent(parent), { port });
        assert.match(frame.text, /data-qs-id-only/);
        assert.doesNotMatch(frame.text, /data-local-lab|data-qs-demo/);
        assert.equal((await send('', 'agent', {})).status, 403);
        assert.equal((await send('', 'agent', { Origin: parent })).status, 403);
        assert.equal((await send('/reviews', 'expert')).status, 200);
        assert.equal((await send('', 'expert')).status, 200);
        const agent = await send('', 'agent');
        assert.equal(agent.status, 200);
        assert.equal((await send('', 'extra')).status, 200);
        assert.equal((await send('/reviews', 'extra')).status, 200);
        assert.deepEqual(calls.map(x => x.crm_access_token), [undefined, undefined, 'tool-only', 'tool-only', undefined]);
        assert.throws(() => loadConfig({ ...env, CRM_DEV_EXTRA_AGENT_IDS: '[1]' }));
        assert.deepEqual(calls[0], { user_id: 'expert' });
        const logout = await send('/logout', 'agent');
        for (const reply of [agent, logout]) {
            assert.match(reply.cookies.find(x => x.startsWith('qs_staff_session=')), /Path=\/api; HttpOnly; SameSite=None;.*Secure; Partitioned/);
        }
    } finally {
        server.close();
    }
});

test('DEV timing accepts only the delivered staff turn once and logs no content', async () => {
    const Origin = 'https://dev-ai.qstechnology.me';
    const env = {
        CHATBOT_API_KEY: API_KEY, CRM_WIDGET_API_KEY: CRM_API_KEY, ALLOWED_ORIGINS: Origin,
        CRM_WIDGET_PARENT_ORIGINS: Origin, CRM_WIDGET_USER_ID_ONLY: 'true',
        AI_SERVICE_URL: 'http://127.0.0.1:8794', COOKIE_SECURE: 'true',
    };
    assert.equal(loadConfig(env).widgetTiming, false);
    const config = loadConfig({ ...env, CRM_WIDGET_TIMING_ENABLED: 'true' });
    const server = createWidgetServer(config, { logger, fetchImpl: async () => new Response(
        SSE_BODY.replace('{"request_id":"r1"}', JSON.stringify({ session_id: SESSION_A, history_id: SESSION_B })),
        { headers: { 'x-session-id': SESSION_A } },
    ) });
    const port = await listen(server);
    const timing = { history_id: SESSION_B, status_ms: 33, first_ms: 100, done_ms: 123 };
    const post = (body, cookie = SESSION_A, origin = Origin) => call('/api/chat/staff/timing', {
        port, method: 'POST', headers: { Origin: origin, Cookie: 'qs_staff_session=' + cookie }, body,
    });
    try {
        const frame = await call('/qs-chat/frame.html?parent=' + encodeURIComponent(Origin), { port });
        assert.match(frame.text, /data-qs-timing/);
        const res = await call('/api/chat/staff', { port, method: 'POST', headers: { Origin },
            body: { user_id: 'staff', message: { text: 'F54' } } });
        assert.equal(res.status, 200);
        assert.ok(!res.text.includes(SESSION_A));
        assert.equal((await post(timing, SESSION_A, 'https://invalid.example')).status, 403);
        assert.equal((await post({ ...timing, first_ms: 999 })).status, 400);
        assert.equal((await post({ ...timing, token: 'private' })).status, 400);
        assert.equal((await post(timing, SESSION_B)).status, 204);
        const lines = () => logs.filter(line => line.startsWith('widget_timing '));
        assert.equal(lines().length, 0);
        assert.equal((await post(timing)).status, 204);
        assert.equal((await post(timing)).status, 204);
        assert.deepEqual(lines(), [`widget_timing history_id=${SESSION_B} status_ms=33 first_ms=100 done_ms=123`]);
    } finally {
        server.close();
    }
});

test('staff verification, session isolation and server-side review identity', async () => {
    const requests = [];
    const identity = 'https://identity/me';
    let current = 'hieu';
    const fetchImpl = async (url, options) => {
        if (url === identity) {
            assert.equal(options.redirect, 'error');
            return Response.json({ user_id: current });
        }
        assert.equal(options.headers.Authorization, 'Bearer ' + CRM_API_KEY);
        requests.push({ url, body: JSON.parse(options.body) });
        if (url.endsWith('/chat/crm')) {
            assert.equal(options.headers['X-QS-Widget'], 'staff');
            return new Response(SSE_BODY, { headers: { 'x-session-id': SESSION_A } });
        }
        return Response.json({ history_id: SESSION_B, status: 'pending', reason: 'contradiction', session_id: SESSION_A });
    };
    const server = createWidgetServer(loadConfig({
        CHATBOT_API_KEY: API_KEY, CRM_WIDGET_API_KEY: CRM_API_KEY, CRM_WIDGET_IDENTITY_URL: identity,
    }), { fetchImpl, logger });
    const port = await listen(server);
    const body = { user_id: 'hieu', crm_access_token: 'staff-test-token', message: { text: 'F86?' } };
    const post = (path, data, cookie = '') => call('/api/chat/staff' + path, {
        port, method: 'POST', body: data, headers: { Origin: ORIGIN, Cookie: cookie },
    });
    try {
        assert.equal((await post('', { ...body, user_id: 'admin' })).status, 401);
        assert.equal((await post('', { ...body, crm_access_token: undefined })).status, 401);
        assert.equal(requests.length, 0);
        const response = await post('', body, 'qs_chat_session=' + SESSION_B);
        assert.equal(response.status, 200);
        assert.equal(cookieValue(response.cookies, 'qs_staff_session'), SESSION_A);
        assert.equal(requests[0].body.session_id, null);
        const edit = { ...body, action: 'edit', proposed: 'Sửa', history_id: SESSION_B, session_id: SESSION_B };
        assert.equal((await post('/reviews', edit, 'qs_crm_session=' + SESSION_A)).status, 404);
        const cookie = 'qs_staff_session=' + SESSION_A;
        const saved = await post('/reviews', edit, cookie);
        assert.equal(saved.status, 200);
        assert.equal(saved.text.includes(SESSION_A), false);
        assert.equal(JSON.parse(saved.text).reason, 'contradiction');
        assert.deepEqual(requests[1].body, {
            session_id: SESSION_A, history_id: SESSION_B, user_id: 'hieu', action: 'edit', proposed: 'Sửa',
        });
        const resolve = { ...body, action: 'resolve', history_id: SESSION_B, reviewer_id: 'admin',
            tenant_id: 'other', role: 'expert', decision: 'approve', version: 2, correction: 'Bản mới' };
        for (const action of ['access', 'pending']) {
            assert.equal((await post('/reviews', { ...resolve, action })).status, 200);
            assert.ok(requests.at(-1).url.endsWith('/chat/crm/reviews/' + action));
            assert.deepEqual(requests.at(-1).body, { user_id: 'hieu' });
        }
        assert.equal((await post('/reviews', { ...resolve, version: undefined })).status, 400);
        assert.equal((await post('/reviews', resolve)).status, 200);
        assert.ok(requests.at(-1).url.endsWith('/chat/crm/reviews/' + SESSION_B + '/resolve'));
        assert.deepEqual(requests.at(-1).body, {
            user_id: 'hieu', decision: 'approve', correction: 'Bản mới', version: 2,
        });
        const draft = { ...edit, action: 'draft', content: 'Thêm ví dụ', role: 'expert', tenant_id: 'other' };
        assert.equal((await post('/reviews', draft)).status, 404);
        assert.equal((await post('/reviews', draft, cookie)).status, 200);
        assert.ok(requests.at(-1).url.endsWith('/chat/crm/reviews/drafts'));
        assert.deepEqual(requests.at(-1).body, {
            user_id: 'hieu', session_id: SESSION_A, history_id: SESSION_B, content: draft.content,
        });
        const confirm = { ...draft, action: 'draft_confirm', draft_id: SESSION_A,
            digest: 'a'.repeat(64), revision: 1, queue_version: 0 };
        assert.equal((await post('/reviews', { ...confirm, draft_id: '../resolve' })).status, 400);
        assert.equal((await post('/reviews', confirm)).status, 200);
        assert.ok(requests.at(-1).url.endsWith('/drafts/' + SESSION_A + '/confirm'));
        assert.deepEqual(requests.at(-1).body, { user_id: 'hieu', history_id: SESSION_B,
            digest: confirm.digest, revision: 1, queue_version: 0 });
        assert.equal(requests.length, 7);
        current = 'other';
        assert.equal((await post('/reviews', confirm)).status, 401);
        assert.equal((await post('/reviews', resolve)).status, 401);
        assert.equal((await post('/reviews', { ...resolve, action: 'pending' })).status, 401);
        assert.equal((await post('/reviews', edit, cookie)).status, 401);
        assert.equal(requests.length, 7);
        assert.equal(logs.join('').includes('staff-test-token'), false);
    } finally {
        server.close();
    }
});

before(async () => {
    aiPort = await listen(aiServer);
    widget = createWidgetServer({
        port: 0,
        aiServiceUrl: `http://127.0.0.1:${aiPort}`,
        apiKey: API_KEY,
        crmApiKey: CRM_API_KEY,
        allowedOrigins: new Set([ORIGIN]),
        cookieSecure: false,
        aiResponseTimeoutMs: 5000,
    }, { logger });
    widgetPort = await listen(widget);
});

after(() => {
    widget.close();
    aiServer.close();
});

beforeEach(() => {
    ai.requests = [];
    ai.reply = sse(SESSION_A);
    logs.length = 0;
});

describe('POST /api/chat', () => {
    test('new visitor gets HttpOnly cookies and AI gets service key without visitor id', async () => {
        const response = await chat({}, { message: { text: 'Địa chỉ công ty?' }, visitor_id: 'spoofed' });

        assert.equal(response.status, 200);
        assert.match(response.headers['content-type'], /text\/event-stream/);
        assert.equal(response.text, SSE_BODY);
        const visitor = response.cookies.find((cookie) => cookie.startsWith('qs_visitor='));
        assert.match(visitor, /HttpOnly/);
        assert.match(visitor, /SameSite=Lax/);
        assert.equal(cookieValue(response.cookies, 'qs_chat_session'), SESSION_A);

        const [request] = ai.requests;
        assert.equal(request.url, '/chat/website');
        assert.equal(request.headers.authorization, `Bearer ${API_KEY}`);
        assert.deepEqual(request.body, {
            schema_version: '1.0',
            session_id: null,
            message: { text: 'Địa chỉ công ty?' },
        });
    });

    test('existing visitor and session cookies are reused', async () => {
        const visitor = '33333333-3333-4333-8333-333333333333';

        const response = await chat({ Cookie: `qs_visitor=${visitor}; qs_chat_session=${SESSION_A}` });

        assert.equal(response.status, 200);
        assert.equal(cookieValue(response.cookies, 'qs_visitor'), undefined);
        assert.equal(ai.requests[0].body.session_id, SESSION_A);
    });

    test('stale session is cleared and the chat retried once as a new conversation', async () => {
        ai.reply = (request, res) => (request.body.session_id
            ? json(404, { detail: { code: 'session_not_found', message: 'gone' } })(request, res)
            : sse(SESSION_B)(request, res));

        const response = await chat({ Cookie: `qs_chat_session=${SESSION_A}` });

        assert.equal(response.status, 200);
        assert.deepEqual(ai.requests.map((request) => request.body.session_id), [SESSION_A, null]);
        assert.equal(cookieValue(response.cookies.filter((c) => !c.includes('Max-Age=0')), 'qs_chat_session'), SESSION_B);
    });

    test('session_id is removed from the done event even when split across chunks', async () => {
        ai.reply = (request, res) => {
            res.writeHead(200, { 'Content-Type': 'text/event-stream', 'X-Session-ID': SESSION_A });
            res.write('event: delta\ndata: {"text":"A"}\n\nevent: done\ndata: {"request_id":"r1",');
            setTimeout(() => res.end(`"session_id":"${SESSION_A}"}\n\n`), 20);
        };

        const response = await chat();

        assert.equal(response.text, 'event: delta\ndata: {"text":"A"}\n\nevent: done\ndata: {"request_id":"r1"}\n\n');
        assert.ok(!response.text.includes(SESSION_A));
    });

    test('client context and UUID idempotency key are forwarded', async () => {
        const key = '44444444-4444-4444-8444-444444444444';

        await chat({ 'Idempotency-Key': key }, { message: { text: 'hi' }, client_context: { locale: 'vi' } });

        assert.equal(ai.requests[0].headers['idempotency-key'], key);
        assert.deepEqual(ai.requests[0].body.client_context, { locale: 'vi' });
    });

    test('valid choice_ref is forwarded with the text, malformed ones are dropped', async () => {
        const choiceId = '55555555-5555-4555-8555-555555555555';
        await chat({}, { message: { text: 'Astro 6AV', choice_ref: { choice_id: choiceId, key: ' 6AV ', extra: 1 } } });
        assert.deepEqual(ai.requests[0].body.message, { text: 'Astro 6AV', choice_ref: { choice_id: choiceId, key: '6AV' } });

        const bad = [{ choice_id: 'nope', key: '6AV' }, { choice_id: choiceId }, { choice_id: choiceId, key: 'x'.repeat(129) }, '6AV'];
        for (const choice_ref of bad) {
            const response = await chat({}, { message: { text: 'Astro 6AV', choice_ref } });
            assert.equal(response.status, 200);
            assert.deepEqual(ai.requests.at(-1).body.message, { text: 'Astro 6AV' });
        }
    });

    test('foreign origin is rejected before calling AI', async () => {
        const response = await chat({ Origin: 'https://evil.example' });

        assert.equal(response.status, 403);
        assert.equal(JSON.parse(response.text).detail.code, 'origin_not_allowed');
        assert.equal(ai.requests.length, 0);
    });

    test('invalid JSON and missing text are rejected', async () => {
        const broken = await call('/api/chat', { method: 'POST', headers: { Origin: ORIGIN }, body: '{oops' });
        const empty = await chat({}, { message: { text: '   ' } });

        assert.equal(broken.status, 400);
        assert.equal(JSON.parse(broken.text).detail.code, 'invalid_json');
        assert.equal(empty.status, 400);
        assert.equal(ai.requests.length, 0);
    });

    test('service key rejection is hidden behind 502 and logged without the key', async () => {
        ai.reply = json(401, { detail: { code: 'invalid_service_key', message: 'bad key' } });

        const response = await chat();

        assert.equal(response.status, 502);
        assert.equal(JSON.parse(response.text).detail.code, 'chat_unavailable');
        assert.ok(logs.some((line) => line.includes('code=invalid_service_key')));
        assert.ok(!logs.join('\n').includes(API_KEY));
        assert.ok(!logs.join('\n').includes('Địa chỉ'));
    });

    test('only the review role 403 is relayed; other 403 stay hidden', async () => {
        ai.reply = json(403, { detail: { code: 'reviewer_forbidden', message: 'role' } });
        const role = await chat();
        assert.equal(role.status, 403);
        assert.equal(JSON.parse(role.text).detail.code, 'reviewer_forbidden');

        ai.reply = json(403, { detail: { code: 'integration_forbidden', message: 'key' } });
        const integration = await chat();
        assert.equal(integration.status, 502);
        assert.equal(JSON.parse(integration.text).detail.code, 'chat_unavailable');
        assert.ok(logs.some((line) => line.includes('code=integration_forbidden')));
    });

    test('AI validation and availability errors are relayed', async () => {
        ai.reply = json(503, { detail: { code: 'provider_not_configured', message: 'not configured' } });

        const response = await chat();

        assert.equal(response.status, 503);
        assert.equal(JSON.parse(response.text).detail.code, 'provider_not_configured');
    });

    test('unreachable AI service returns 502', async () => {
        const down = createWidgetServer({
            port: 0,
            aiServiceUrl: 'http://127.0.0.1:9',
            apiKey: API_KEY,
            allowedOrigins: new Set([ORIGIN]),
            cookieSecure: false,
            aiResponseTimeoutMs: 2000,
        }, { logger });
        const port = await listen(down);
        const saved = widgetPort;
        widgetPort = port;
        try {
            const response = await chat();
            assert.equal(response.status, 502);
            assert.equal(JSON.parse(response.text).detail.code, 'ai_service_unreachable');
        } finally {
            widgetPort = saved;
            down.close();
        }
    });
});

describe('GET /api/docs/:docId', () => {
    const SIGNED = 'https://erp.example/api/v1/public/company-docs/c1/view-pdf?exp=1&sig=s';

    test('chuyển tiếp tới link PDF đã ký mới bằng key website, không lưu cache', async () => {
        ai.reply = (request, res) => { res.writeHead(307, { Location: SIGNED }); res.end(); };
        const response = await call('/api/docs/f86-installation-en');
        assert.equal(response.status, 302);
        assert.equal(response.headers.location, SIGNED);
        assert.equal(response.headers['cache-control'], 'no-store');
        assert.equal(response.headers['referrer-policy'], 'no-referrer');
        const [upstream] = ai.requests;
        assert.equal(upstream.url, '/chat/docs/f86-installation-en/view');
        assert.equal(upstream.headers.authorization, `Bearer ${API_KEY}`);
        assert.equal(logs.join('').includes('sig=s'), false);
    });

    test('tài liệu không có hoặc dịch vụ lỗi: trang báo ngắn, không chuyển hướng', async () => {
        ai.reply = json(404, { detail: { code: 'document_not_found', message: 'x' } });
        const missing = await call('/api/docs/nope');
        assert.equal(missing.status, 404);
        assert.match(missing.headers['content-type'], /text\/html/);
        ai.reply = (request, res) => { res.writeHead(307, { Location: 'http://insecure.example/x.pdf' }); res.end(); };
        assert.equal((await call('/api/docs/f86-installation-en')).status, 502);
        ai.requests.length = 0;
        assert.equal((await call('/api/docs/..%2Fhealth')).status, 404);
        assert.equal((await call('/api/docs/a/b')).status, 404);
        assert.equal(ai.requests.length, 0);
    });
});

describe('GET /api/chat/history and POST /api/chat/reset', () => {
    test('history without session cookie is empty and does not call AI', async () => {
        const response = await call('/api/chat/history');

        assert.equal(response.status, 200);
        assert.deepEqual(JSON.parse(response.text), { messages: [] });
        assert.equal(ai.requests.length, 0);
    });

    test('history is proxied without exposing session_id', async () => {
        const messages = [{ id: 'h1', query_origin: 'hi', answer: 'chào' }];
        ai.reply = json(200, { session_id: SESSION_A, messages });

        const response = await call('/api/chat/history', { headers: { Cookie: `qs_chat_session=${SESSION_A}` } });

        assert.equal(ai.requests[0].url, `/chatbot/sessions/${SESSION_A}/history`);
        assert.equal(ai.requests[0].headers.authorization, `Bearer ${API_KEY}`);
        assert.deepEqual(JSON.parse(response.text), { messages });
    });

    test('history of a missing session clears the cookie', async () => {
        ai.reply = json(404, { detail: { code: 'session_not_found', message: 'gone' } });

        const response = await call('/api/chat/history', { headers: { Cookie: `qs_chat_session=${SESSION_A}` } });

        assert.deepEqual(JSON.parse(response.text), { messages: [] });
        assert.ok(response.cookies.some((cookie) => cookie.startsWith('qs_chat_session=;') && cookie.includes('Max-Age=0')));
    });

    test('reset clears the website and CRM session cookies', async () => {
        const response = await call('/api/chat/reset', { method: 'POST', headers: { Origin: ORIGIN } });

        assert.equal(response.status, 204);
        assert.ok(response.cookies.some((cookie) => cookie.startsWith('qs_chat_session=;') && cookie.includes('Max-Age=0')));
        assert.ok(response.cookies.some((cookie) => cookie.startsWith('qs_crm_session=;') && cookie.includes('Max-Age=0')));
    });

    test('unknown route is 404 and health is ok', async () => {
        assert.equal((await call('/api/unknown')).status, 404);
        assert.deepEqual(JSON.parse((await call('/health')).text), { status: 'ok' });
    });
});

describe('POST /api/chat/crm (test route)', () => {
    const crmChat = (headers = {}, body = { user_id: 'employee_test_001', message: { text: 'Lỗi CNC F86?' } }) => (
        call('/api/chat/crm', { method: 'POST', headers: { Origin: ORIGIN, ...headers }, body })
    );

    test('calls /chat/crm with the CRM key and user_id, session in its own cookie', async () => {
        const response = await crmChat({}, {
            user_id: '  employee_test_001 ',
            message: { text: 'Lỗi CNC F86?' },
            client_context: { locale: 'vi' },
        });

        assert.equal(response.status, 200);
        assert.equal(response.text, SSE_BODY);
        assert.equal(cookieValue(response.cookies, 'qs_crm_session'), SESSION_A);
        assert.equal(cookieValue(response.cookies, 'qs_chat_session'), undefined);

        const [request] = ai.requests;
        assert.equal(request.url, '/chat/crm');
        assert.equal(request.headers.authorization, `Bearer ${CRM_API_KEY}`);
        assert.deepEqual(request.body, {
            schema_version: '1.0',
            user_id: 'employee_test_001',
            session_id: null,
            message: { text: 'Lỗi CNC F86?' },
        });
    });

    test('reuses the CRM session cookie, not the website one', async () => {
        await crmChat({ Cookie: `qs_chat_session=${SESSION_B}; qs_crm_session=${SESSION_A}` });

        assert.equal(ai.requests[0].body.session_id, SESSION_A);
    });

    test('stale CRM session is retried once as a new conversation', async () => {
        ai.reply = (request, res) => (request.body.session_id
            ? json(404, { detail: { code: 'session_not_found', message: 'gone' } })(request, res)
            : sse(SESSION_B)(request, res));

        const response = await crmChat({ Cookie: `qs_crm_session=${SESSION_A}` });

        assert.equal(response.status, 200);
        assert.deepEqual(ai.requests.map((request) => request.body.session_id), [SESSION_A, null]);
        assert.equal(cookieValue(response.cookies.filter((c) => !c.includes('Max-Age=0')), 'qs_crm_session'), SESSION_B);
    });

    test('forwards crm_access_token to /chat/crm without logging it', async () => {
        const token = 'eyJ.' + 'T'.repeat(270) + '.sig';
        const response = await crmChat({}, {
            user_id: 'employee_test_001',
            crm_access_token: ` ${token} `,
            message: { text: 'Bao nhiêu ticket?' },
        });

        assert.equal(response.status, 200);
        assert.equal(ai.requests[0].body.crm_access_token, token);
        assert.equal(ai.requests[0].body.user_id, 'employee_test_001');
        assert.ok(logs.every((line) => !String(line).includes(token)));
    });

    test('invalid crm_access_token is rejected before calling AI', async () => {
        for (const crm_access_token of [42, '   ', 'x'.repeat(4097)]) {
            const response = await crmChat({}, { user_id: 'e', crm_access_token, message: { text: 'hi' } });
            assert.equal(response.status, 400);
            assert.equal(JSON.parse(response.text).detail.code, 'invalid_request');
        }
        assert.equal(ai.requests.length, 0);
    });

    test('missing or too long user_id is rejected before calling AI', async () => {
        const missing = await crmChat({}, { message: { text: 'hi' } });
        const tooLong = await crmChat({}, { user_id: 'x'.repeat(129), message: { text: 'hi' } });

        assert.equal(missing.status, 400);
        assert.equal(JSON.parse(missing.text).detail.code, 'invalid_request');
        assert.equal(tooLong.status, 400);
        assert.equal(ai.requests.length, 0);
    });

    test('route is disabled without a CRM key', async () => {
        const noCrm = createWidgetServer({
            port: 0,
            aiServiceUrl: `http://127.0.0.1:${aiPort}`,
            apiKey: API_KEY,
            crmApiKey: null,
            allowedOrigins: new Set([ORIGIN]),
            cookieSecure: false,
            aiResponseTimeoutMs: 5000,
        }, { logger });
        const port = await listen(noCrm);
        const saved = widgetPort;
        widgetPort = port;
        try {
            const response = await crmChat();
            assert.equal(response.status, 404);
            assert.equal(ai.requests.length, 0);
        } finally {
            widgetPort = saved;
            noCrm.close();
        }
    });
});
