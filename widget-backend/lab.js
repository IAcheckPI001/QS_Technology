// Chỉ scripts.widget_lab khởi chạy. Không dùng cấu hình hoặc service key production.
import http from 'node:http';
import { readFileSync } from 'node:fs';
import { createAiClient } from './src/ai_client.js';
import { createRouter } from './src/routes.js';
import { frameOrigins } from './src/config.js';

if (!process.env.QS_LAB_KEY) throw new Error('Start via python -m scripts.widget_lab');
const supabase = process.env.QS_LAB_SUPABASE === '1';
const localParents = 'http://localhost:5186,http://127.0.0.1:5186';
const parents = frameOrigins(supabase ? localParents : process.env.QS_LAB_PARENTS ||
    localParents + ',http://localhost:5173,http://127.0.0.1:5173');
for (const parent of parents) {
    if (!['localhost', '127.0.0.1'].includes(new URL(parent).hostname)) throw new Error('Local CRM only');
}
const config = {
    staffApiKey: process.env.QS_LAB_KEY, localLab: true, parents,
    allowedOrigins: new Set(['http://localhost:8793', 'http://127.0.0.1:8793']),
    aiServiceUrl: 'http://127.0.0.1:8792', aiResponseTimeoutMs: 240000,
};
const ai = createAiClient(config);
// Tin ID chỉ trong lab tách biệt. Không kiểm hay chuyển token của nhân viên cho API danh tính.
const demoUsers = new Set(['staff-demo', '00000000-0000-4000-8000-000000000002']);
ai.staffIdentity = async (_, userId) => !supabase || demoUsers.has(userId) ? userId : null;
const handle = createRouter({ config, ai });
const html = readFileSync(new URL('./sample.html', import.meta.url), 'utf8');
const notice = supabase
    ? 'OpenAI có tính phí. Chỉ tra tài liệu đã duyệt. Hội thoại và bản sửa được lưu trên Supabase trong vùng thử riêng qs_widget_lab. Không nhập thông tin nhạy cảm.'
    : process.env.QS_LAB_MODEL === '1'
        ? 'OpenAI có tính phí. Kho F86 tạm sẽ mất khi dừng máy chủ thử.'
        : 'Mô hình mẫu đọc nguồn F86 từ PostgreSQL tạm. Dữ liệu mất khi dừng máy chủ thử.';
const sample = html.replace('{{notice}}', notice)
    .replace('{{mode}}', supabase ? 'AI thật · Supabase' : 'Thử widget trên trang CRM');

function listen(port, handler) {
    http.createServer((req, res) => {
        if (![ `localhost:${port}`, `127.0.0.1:${port}` ].includes(req.headers.host)) {
            res.writeHead(403);
            return res.end();
        }
        return handler(req, res);
    }).listen(port, '127.0.0.1');
}

listen(8793, (req, res) => {
    const path = new URL(req.url, 'http://localhost').pathname;
    if ((req.method === 'GET' && path.startsWith('/qs-chat/')) ||
        (req.method === 'POST' && config.allowedOrigins.has(req.headers.origin)
        && ['/api/chat/staff', '/api/chat/staff/reviews', '/api/chat/staff/logout'].includes(path))) {
        return handle(req, res);
    }
    res.writeHead(403);
    res.end();
});
listen(5186, (_, res) => {
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store',
        'Content-Security-Policy': "frame-ancestors 'none'" });
    res.end(sample);
});
console.info('QS widget lab http://localhost:5186');
