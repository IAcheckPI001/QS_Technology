// Chỉ chạy trong Compose DEV. Tài khoản /demo và tài khoản riêng tuỳ chọn của Workspace.
import { createHash, randomBytes, randomUUID, scrypt, timingSafeEqual } from 'node:crypto';
import { promisify } from 'node:util';
import { createServer } from 'node:http';
import { pathToFileURL } from 'node:url';
import { parseCookies } from './cookies.js';
import { readJson } from './routes.js';

const ORIGIN = 'https://dev-ai.qstechnology.me';
const AUTH = '/workspace/api/workspace/auth/';
const SESSION = '__Secure-qs_workspace';
const IDLE = 8 * 3600_000;
const LIFETIME = 7 * 24 * 3600_000;
const LOCK_TIME = 15 * 60_000;
const hash = value => createHash('sha256').update(value).digest();
const token = () => randomBytes(32).toString('hex');
const deriveKey = promisify(scrypt);
const demoUser = {
    id: 'dev-workspace', display_name: 'QS DEV', email: 'Workspace DEV', role: 'tester',
    permissions: ['conversations:read', 'flows:test'], must_change_password: false,
};

function cookies(sid, csrf) {
    const flags = '; Secure; SameSite=Strict' + (sid ? '' : '; Max-Age=0');
    return [
        `${SESSION}=${sid}; Path=/workspace/api; HttpOnly${flags}`,
        `ws_csrf=${csrf}; Path=/workspace${flags}`,
    ];
}

export function createWorkspaceServer(digest, now = Date.now, account = '') {
    if (!/^[a-f0-9]{64}$/.test(digest || '')) throw new Error('Missing DEV digest');
    if (account && !/^[a-zA-Z0-9._-]{1,64}:[a-f0-9]{32}:[a-f0-9]{64}$/.test(account)) {
        throw new Error('Invalid Workspace DEV account');
    }
    const [username, salt, verifier] = account.split(':');
    const expected = Buffer.from(digest, 'hex');
    const sessions = new Map();
    const failures = new Map();
    return createServer(async (req, res) => {
        const requestId = randomUUID();
        res.setHeader('X-Request-ID', requestId);
        res.setHeader('Cache-Control', 'private, no-store');
        res.setHeader('Content-Type', 'application/json; charset=utf-8');
        function send(status, body) {
            res.writeHead(status);
            res.end(JSON.stringify(body));
        }
        const fail = (status, code, message) => send(status, { detail: { code, message, request_id: requestId } });
        const path = req.url.split('?')[0];
        const get = req.method === 'GET';
        if (get && path === '/health') return send(200, { ok: true });
        const time = now();
        for (const [key, entry] of sessions) {
            if (time >= entry.until || time - entry.active >= IDLE) sessions.delete(key);
        }
        const sid = parseCookies(req.headers.cookie)[SESSION] || '';
        const key = hash(sid).toString('hex');
        const session = sessions.get(key);
        const sameOrigin = req.headers.origin === ORIGIN;
        const login = req.method === 'POST' && path === AUTH + 'login';
        const logout = req.method === 'POST' && path === AUTH + 'logout';
        const write = get && path === '/check-write';
        if ((login || logout || write) && !sameOrigin) return fail(403, 'origin_not_allowed', 'Sai nguồn yêu cầu.');
        if (login) {
            if (req.headers['content-type']?.split(';')[0] !== 'application/json') {
                return fail(415, 'invalid_json', 'Cần gửi JSON.');
            }
            let data;
            try {
                data = await readJson(req, 4096);
            } catch (error) {
                return fail(error.status || 400, error.code || 'invalid_json', 'Dữ liệu không hợp lệ.');
            }
            // Caddy ghi đè địa chỉ máy khách, không lấy từ JSON của trình duyệt.
            const ip = req.headers['x-real-ip'] || req.socket.remoteAddress;
            for (const [addr, entry] of failures) if (entry.until <= time) failures.delete(addr);
            const attempts = failures.get(ip)?.count || 0;
            if (attempts >= 5 || failures.size >= 4096) {
                return fail(429, 'login_rate_limited', 'Đăng nhập sai nhiều lần. Thử lại sau 15 phút.');
            }
            const { email, password } = data || {};
            failures.set(ip, { count: attempts + 1, until: time + LOCK_TIME });
            let user;
            if (typeof email === 'string' && email && !email.includes(':') && typeof password === 'string' && password) {
                if (email === username) {
                    const key = await deriveKey(password, Buffer.from(salt, 'hex'), 32).catch(() => null);
                    if (!key) return fail(503, 'auth_unavailable', 'Tạm thời không thể đăng nhập.');
                    if (timingSafeEqual(key, Buffer.from(verifier, 'hex'))) {
                        user = { ...demoUser, id: 'dev:' + username, display_name: username, email: username };
                    }
                } else if (timingSafeEqual(expected, hash('Basic ' + Buffer.from(email + ':' + password).toString('base64')))) {
                    user = demoUser;
                }
            }
            if (!user) {
                return fail(401, 'invalid_credentials', 'Tên đăng nhập hoặc mật khẩu không đúng.');
            }
            failures.delete(ip);
            sessions.delete(key);
            if (sessions.size >= 512) sessions.delete(sessions.keys().next().value);
            const id = token();
            const csrf = token();
            sessions.set(hash(id).toString('hex'), { user, csrf, active: time, until: time + LIFETIME });
            res.setHeader('Set-Cookie', cookies(id, csrf));
            return send(200, { user });
        }
        if (!logout && !(get && [AUTH + 'me', '/check', '/check-write'].includes(path))) {
            return fail(404, 'not_found', 'Không tìm thấy.');
        }
        if (session && (logout || write) && req.headers['x-csrf-token'] !== session.csrf) {
            return fail(403, 'invalid_csrf', 'Phiên không hợp lệ. Hãy tải lại trang.');
        }
        if (logout) {
            sessions.delete(key);
            res.setHeader('Set-Cookie', cookies('', ''));
            return send(204);
        }
        if (!session) return fail(401, 'not_authenticated', 'Hãy đăng nhập.');
        session.active = time;
        return path === AUTH + 'me' ? send(200, { user: session.user }) : send(204);
    });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
    createWorkspaceServer(process.env.QS_DEMO_DIGEST, Date.now, process.env.QS_WORKSPACE_DEV_ACCOUNT)
        .listen(8795, '127.0.0.1');
}
