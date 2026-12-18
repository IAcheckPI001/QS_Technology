// Chỉ chuyển danh sách so sánh cũ có đầy đủ mã, trạng thái và nguồn.
// Nếu một dòng mơ hồ, giữ nguyên toàn bộ câu trả lời.
const feature = /^- \*\*([^*|`[\]\\]+):\*\* (.+?)\.?$/;
const cell = /^([A-Z][A-Za-z0-9-]*\d[A-Za-z0-9-]*) ((?:✓|✗|\(Option\)) \[S\d+\])$/;
const shared = /^cả hai đều (✓|✗|\(Option\)) (\[S\d+\])$/;

export function comparisonTable(text) {
    if (!text.startsWith('### Khác nhau')) return text;
    const sections = text.trim().split(/\r?\n+### Giống nhau\r?\n+/);
    if (sections.length !== 2) return text;

    let models;
    const tables = [];
    const headings = ['### Khác nhau', '### Giống nhau'];
    sections[0] = sections[0].replace(/^### Khác nhau\r?\n+/, '');
    for (const section of sections) {
        const rows = [];
        for (const line of section.split(/\r?\n/)) {
            const match = feature.exec(line.trim());
            if (!match) return text;
            const [, label, values] = match;
            const both = shared.exec(values);
            if (both && rows.length && tables.length) {
                rows.push(`| ${label} ${both[2]} | ${both[1]} | ${both[1]} |`);
                continue;
            }
            const parts = values.split('; ');
            if (parts.length !== 2) return text;
            const [left, right] = parts.map((part) => cell.exec(part));
            if (!left || !right || left[1] === right[1]) return text;
            models ??= [left[1], right[1]];
            if (left[1] !== models[0] || right[1] !== models[1]) return text;
            rows.push(`| ${label} | ${left[2]} | ${right[2]} |`);
        }
        tables.push([headings[tables.length], '', `| Tiêu chí | ${models[0]} | ${models[1]} |`,
            '|---|:---:|:---:|', ...rows].join('\n'));
    }
    return tables.join('\n\n');
}
