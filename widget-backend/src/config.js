const DEFAULT_ORIGINS = 'http://localhost:5173,http://127.0.0.1:5173';

export function frameOrigins(value = '') {
    const origins = new Set();
    for (const item of value.split(',').map((s) => s.trim()).filter(Boolean)) {
        const url = new URL(item);
        const local = ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname);
        if (item !== url.origin || url.hostname.includes('*') ||
            !(url.protocol === 'https:' || (local && url.protocol === 'http:'))) {
            throw new Error('CRM_WIDGET_PARENT_ORIGINS requires exact HTTPS origins or loopback HTTP');
        }
        origins.add(item);
    }
    return origins;
}

const positiveInt = (value, fallback, name) => {
    if (value === undefined || value === '') return fallback;
    const parsed = Number(value);
    if (!Number.isInteger(parsed) || parsed <= 0) throw new Error(`${name} must be a positive integer`);
    return parsed;
};

// Đọc cấu hình một lần lúc khởi động; thiếu service key thì dừng ngay thay vì trả 502 lúc chạy.
export function loadConfig(env = process.env) {
    const apiKey = (env.CHATBOT_API_KEY ?? '').trim();
    if (!apiKey) throw new Error('CHATBOT_API_KEY is required (service key kênh website)');
    const staffApiKey = (env.CRM_WIDGET_API_KEY ?? '').trim();
    const parents = frameOrigins(env.CRM_WIDGET_PARENT_ORIGINS);
    if (parents.size && !staffApiKey) throw new Error('CRM_WIDGET_API_KEY is required for embedding');
    const staffIdentityUrl = (env.CRM_WIDGET_IDENTITY_URL ?? '').trim();
    const userIdOnly = env.CRM_WIDGET_USER_ID_ONLY === 'true';
    const agentIds = new Set();
    if (userIdOnly) {
        for (const key of ['CRM_WIDGET_AGENT_IDS', 'CRM_DEV_EXTRA_AGENT_IDS']) {
            const ids = JSON.parse(env[key] || '[]');
            if (!Array.isArray(ids) || ids.some(id => typeof id !== 'string' || !id.trim() || id !== id.trim() || id.length > 128)) {
                throw new Error(key + ' must be an array of CRM IDs');
            }
            for (const id of ids) agentIds.add(id);
        }
        if (!staffApiKey || !parents.size || staffIdentityUrl || env.COOKIE_SECURE !== 'true'
            || env.AI_SERVICE_URL !== 'http://127.0.0.1:8794'
            || env.ALLOWED_ORIGINS !== 'https://dev-ai.qstechnology.me') {
            throw new Error('User ID only mode requires the isolated CRM DEV service');
        }
    }
    const partitioned = env.CRM_WIDGET_PARTITIONED === 'true';
    if (partitioned && env.COOKIE_SECURE !== 'true') {
        throw new Error('CRM_WIDGET_PARTITIONED requires COOKIE_SECURE=true');
    }
    if (staffApiKey) {
        if (!userIdOnly) {
            const url = new URL(staffIdentityUrl);
            if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash) {
                throw new Error('CRM_WIDGET_IDENTITY_URL must use HTTPS without credentials or query');
            }
        }
        if (env.CHATBOT_CRM_API_KEY?.trim() || staffApiKey === apiKey) {
            throw new Error('Use a dedicated CRM widget key and disable the legacy CRM test route');
        }
    }

    return {
        port: positiveInt(env.PORT, 8787, 'PORT'),
        aiServiceUrl: (env.AI_SERVICE_URL || 'http://localhost:8000').replace(/\/+$/, ''),
        apiKey,
        staffApiKey,
        parents,
        staffIdentityUrl,
        userIdOnly,
        widgetTiming: userIdOnly && env.CRM_WIDGET_TIMING_ENABLED === 'true',
        agentIds,
        // Service key kênh crm, chỉ để kiểm thử /api/chat/crm; trống = tắt route đó.
        crmApiKey: (env.CHATBOT_CRM_API_KEY ?? '').trim() || null,
        allowedOrigins: new Set(
            (env.ALLOWED_ORIGINS || DEFAULT_ORIGINS).split(',').map((origin) => origin.trim()).filter(Boolean),
        ),
        cookieSecure: env.COOKIE_SECURE === 'true',
        partitioned,
        aiResponseTimeoutMs: positiveInt(env.AI_RESPONSE_TIMEOUT_MS, 30000, 'AI_RESPONSE_TIMEOUT_MS'),
    };
}
