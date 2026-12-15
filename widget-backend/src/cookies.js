// Cookie của widget: đều HttpOnly nên JavaScript (kể cả XSS) không đọc được.
export const VISITOR_COOKIE = 'qs_visitor';
export const SESSION_COOKIE = 'qs_chat_session';
// Session của route kiểm thử /api/chat/crm, tách khỏi session website.
export const CRM_SESSION_COOKIE = 'qs_crm_session';
export const STAFF_SESSION_COOKIE = 'qs_staff_session';

export const VISITOR_MAX_AGE = 365 * 24 * 3600;
export const SESSION_MAX_AGE = 30 * 24 * 3600;

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export const isUuid = (value) => typeof value === 'string' && UUID_RE.test(value);

export function parseCookies(header) {
    const cookies = {};
    for (const part of (header ?? '').split(';')) {
        const separator = part.indexOf('=');
        if (separator < 0) continue;
        const name = part.slice(0, separator).trim();
        if (name && !(name in cookies)) cookies[name] = part.slice(separator + 1).trim();
    }
    return cookies;
}

// Chỉ nhận UUID: giá trị lạ (bị sửa tay, cookie cũ) coi như không có.
export function readUuidCookie(req, name) {
    const value = parseCookies(req.headers.cookie)[name];
    return isUuid(value) ? value.toLowerCase() : null;
}

export function serializeCookie(name, value, { maxAge, secure, demo, partitioned }) {
    const embedded = partitioned && name === STAFF_SESSION_COOKIE && !demo;
    if (embedded && !secure) throw new Error('Partitioned staff cookies require HTTPS');
    const parts = [`${name}=${value}`, demo ? 'Path=/demo/api' : 'Path=/api', 'HttpOnly',
        embedded ? 'SameSite=None' : 'SameSite=Lax', `Max-Age=${maxAge}`];
    if (secure) parts.push('Secure');
    if (embedded) parts.push('Partitioned');
    return parts.join('; ');
}

export const clearCookie = (name, options) => serializeCookie(name, '', { ...options, maxAge: 0 });
