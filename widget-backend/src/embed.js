import { readFile } from 'node:fs/promises';

const assets = new Map([
    ['/qs-chat/widget.js', 'text/javascript'],
    ['/qs-chat/frame.js', 'text/javascript'],
    ['/qs-chat/frame.css', 'text/css'],
]);

export async function serveEmbed(req, res, config) {
    const url = new URL(req.url, 'http://widget.local');
    res.setHeader('X-Content-Type-Options', 'nosniff');
    res.setHeader('Cache-Control', 'no-store');
    if (url.pathname === '/qs-chat/frame.html') {
        const parent = url.searchParams.get('parent');
        if (!config.parents.has(parent)) {
            res.writeHead(403);
            return res.end();
        }
        res.writeHead(200, {
            'Content-Type': 'text/html; charset=utf-8',
            'Referrer-Policy': 'no-referrer',
            'Content-Security-Policy': `default-src 'none'; frame-ancestors ${parent}; script-src 'self'; `
                + "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https:; connect-src 'self'; base-uri 'none'",
        });
        const timing = config.widgetTiming ? ' data-qs-timing' : '';
        return res.end(`<!doctype html><html lang="vi"${config.localLab ? ' data-local-lab' : ''}${config.demo ? ' data-qs-demo' : ''}${config.userIdOnly ? ' data-qs-id-only' : ''}${timing}>
            <meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
            <title>QS Chat</title><link rel="stylesheet" href="/qs-chat/frame.css">
            <body><div id="widget"></div><script type="module" src="/qs-chat/frame.js"></script></body></html>`);
    }
    const mime = assets.get(url.pathname);
    if (mime) {
        try {
            const data = await readFile(new URL('../../dist' + url.pathname, import.meta.url));
            res.writeHead(200, { 'Content-Type': mime + '; charset=utf-8' });
            return res.end(data);
        } catch (error) {
            if (error.code !== 'ENOENT') throw error;
        }
    }
    res.writeHead(404);
    res.end();
}
