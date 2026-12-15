// Entry point riêng cho DEV. Không dùng token, key hoặc danh tính của CRM thật.
import http from 'node:http';
import { createHash, timingSafeEqual } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { createAiClient } from './src/ai_client.js';
import { createRouter } from './src/routes.js';

const origin = 'https://dev-ai.qstechnology.me';
const key = process.env.QS_DEMO_KEY;
const digest = process.env.QS_DEMO_DIGEST;
if (!key || key.length < 48 || !/^[0-9a-f]{64}$/.test(digest || '')) throw new Error('Missing DEV credentials');
const config = {
    staffApiKey: key, localLab: true, cookieSecure: true, demo: true,
    parents: new Set([origin]), allowedOrigins: new Set([origin]),
    aiServiceUrl: 'http://127.0.0.1:8792', aiResponseTimeoutMs: 180000,
};
const ai = createAiClient(config);
const roles = new Set(['staff-demo', '00000000-0000-4000-8000-000000000002']);
ai.staffIdentity = async (token, id) => roles.has(id) && (!token || token === 'local-demo') ? id : null;
const handle = createRouter({ config, ai });
const page = readFileSync(new URL('./demo.html', import.meta.url));
const actions = new Set(['/api/chat/staff', '/api/chat/staff/reviews', '/api/chat/staff/logout']);
const expected = Buffer.from(digest, 'hex');
http.createServer((req, res) => {
    const path = req.url.split('?')[0];
    if (req.method === 'GET' && req.url === '/health') return res.end('ok');
    res.setHeader('Cache-Control', 'private, no-store');
    res.setHeader('Referrer-Policy', 'no-referrer');
    res.setHeader('X-Robots-Tag', 'noindex, nofollow');
    const auth = req.headers.authorization || '';
    const supplied = createHash('sha256').update(auth).digest();
    if (!timingSafeEqual(supplied, expected)) {
        res.writeHead(401, { 'WWW-Authenticate': 'Basic realm="QS DEV", charset="UTF-8"' });
        return res.end();
    }
    delete req.headers.authorization;
    if (req.method === 'GET' && path === '/demo') {
        res.writeHead(200, {
            'Content-Type': 'text/html; charset=utf-8',
            'Content-Security-Policy': "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; style-src 'unsafe-inline'; script-src 'self' 'unsafe-inline'; object-src 'none'",
        });
        return res.end(page);
    }
    if ((req.method === 'GET' && path === '/qs-chat/frame.html') ||
        (req.method === 'POST' && actions.has(path) && req.headers.origin === origin)) {
        return handle(req, res);
    }
    res.writeHead(403);
    res.end();
}).listen(8793, '127.0.0.1');
