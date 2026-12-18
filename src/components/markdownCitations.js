// Mã trích dẫn `[S1]` trong câu trả lời (prompts/answer.py) → link nội bộ `#cite-S1` để
// Markdown.jsx render thành huy hiệu. Phần code (```…``` và `…`) giữ nguyên.

export const CITE_HREF = '#cite-';

const CITE_RE = /\[(S\d+)\]/g;
const CODE_RE = /(```[\s\S]*?(?:```|$)|`[^`\n]*`)/g;

// Giữ số nguồn ở câu ngắn, thu gọn khi xuất hiện từ bốn lần ngoài đoạn mã.
export function hasManyCitations(text) {
  let count = 0;
  return String(text || '').split(CODE_RE).some((part, index) => {
    if (index % 2 === 0) count += part.match(CITE_RE)?.length ?? 0;
    return count >= 4;
  });
}

export function linkCitations(text) {
  return String(text || '')
    .split(CODE_RE)
    .map((part, index) => (index % 2 === 1 ? part : part.replace(CITE_RE, `[$1](${CITE_HREF}$1)`)))
    .join('');
}

/** "S12" → "12". */
export const citationNumber = (id) => String(id).replace(/^S/, '');
