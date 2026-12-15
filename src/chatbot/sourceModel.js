// Xử lý danh sách nguồn của câu trả lời (event `sources`), tách khỏi component để test và dùng lại.

// Chỉ nhận URL https do backend ký (Supabase Storage); bỏ mọi giá trị khác.
export const isSafeUrl = (url) => typeof url === 'string' && url.startsWith('https://');

const DOC_ID = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/;

/**
 * Link cố định mở tài liệu nguồn đúng trang: widget-backend `/api/docs/{doc_id}` chuyển hướng tới link PDF đã ký mới
 * của CRM, trình duyệt giữ `#page=N` (trang vật lý của PDF, `page_start`). Chỉ khi bật `VITE_CHAT_DOC_LINKS` (cần
 * `CHAT_DOC_LINKS_ENABLED` ở backend); câu đã duyệt không có file nên không có link.
 */
export function documentHref(source, pages = source?.pages) {
    if (import.meta.env.VITE_CHAT_DOC_LINKS !== 'true' || !source || isVerified(source)) return null;
    if (!DOC_ID.test(String(source.doc_id || ''))) return null;
    const base = (import.meta.env.VITE_WIDGET_API_URL || '').replace(/\/$/, '');
    const page = Number.parseInt(String(pages || ''), 10);
    return `${base}/api/docs/${encodeURIComponent(source.doc_id)}${page > 0 ? `#page=${page}` : ''}`;
}

const VERIFIED_PREFIX = /^Đã xác nhận · /;

export const isVerified = (source) => Boolean(source?.verified) || String(source?.doc_id || '').startsWith('verified:');

export const verifiedQuestion = (source) => String(source.title || '').replace(VERIFIED_PREFIX, '');

/**
 * Số hiển thị của nguồn: 1, 2, 3… theo thứ tự xuất hiện trong câu trả lời (backend trả `sources` theo thứ tự đó),
 * thay cho mã S# của bước tra cứu. Lịch sử cũ không có `sources` thì dùng số trong mã.
 */
export function sourceNumbers(sources) {
    return new Map((Array.isArray(sources) ? sources : []).map((source, index) => [source.source_id, index + 1]));
}

/** Ai duyệt, phiên bản, ngày (định dạng theo ngôn ngữ widget) cho nhân viên; khách website chỉ thấy nhãn chung. */
export function verifiedMeta(source, t, staff, lang) {
    const info = source.verified || {};
    if (!staff) return t('chatbot.verifiedBy.public');
    const parts = [t(`chatbot.verifiedBy.${info.approved_by === 'expert' ? 'expert' : 'staff'}`)];
    if (info.version) parts.push(t('chatbot.verifiedVersion', { version: info.version }));
    if (info.updated_at) {
        const date = new Date(info.updated_at);
        if (!Number.isNaN(date.getTime())) parts.push(date.toLocaleDateString(lang, { day: '2-digit', month: '2-digit' }));
    }
    return parts.join(' · ');
}

/** "tiêu đề · trang" cho chú thích và nhãn đọc màn hình. */
export function sourceLabel(source, t, staff, lang) {
    if (isVerified(source)) {
        return [t('chatbot.sourceGroupVerified'), verifiedQuestion(source), verifiedMeta(source, t, staff, lang)].join(' · ');
    }
    return [source.doc_title, source.title, source.pages && t('chatbot.sourcePage', { pages: source.pages })]
        .filter(Boolean).join(' · ');
}

/** Gom nguồn theo tài liệu (giữ thứ tự xuất hiện); câu đã duyệt thành một nhóm riêng. */
export function groupSources(sources) {
    const groups = new Map();
    sources.forEach((source, index) => {
        const verified = isVerified(source);
        const key = verified ? 'verified' : `doc:${source.doc_id}`;
        if (!groups.has(key)) groups.set(key, { key, verified, title: verified ? null : source.doc_title || null, items: [] });
        const group = groups.get(key);
        const label = verified ? verifiedQuestion(source) : source.title;
        // Cùng mục trong một tài liệu (khác trang): một dòng, nhiều số.
        const same = !verified && group.items.find((item) => item.label === label);
        if (same) {
            same.entries.push({ source, number: index + 1 });
        } else {
            group.items.push({ label, entries: [{ source, number: index + 1 }] });
        }
    });
    return [...groups.values()];
}

/** Ảnh của mọi nguồn được trích dẫn, theo thứ tự nguồn; chú thích là tiêu đề và trang. */
export function sourceImages(sources) {
    return (Array.isArray(sources) ? sources : []).flatMap((source) => (source.images || [])
        .filter((image) => isSafeUrl(image.url))
        .map((image) => {
            const page = image.printed_page ?? image.page;
            return { url: image.url, caption: [source.title, page && `tr. ${page}`].filter(Boolean).join(' · ') };
        }));
}
