import { beforeEach, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import i18n from '../i18n.js';
import AnswerMarkdown from './AnswerMarkdown.jsx';
import { comparisonTable } from './comparison.js';

const SAMPLE = `### Khác nhau
- **DWO:** F54 ✗ [S6]; F86 (Option) [S6].
- **TWP:** F54 ✗ [S6]; F86 (Option) [S6].
- **RTCP:** F54 ✗ [S6]; F86 (Option) [S6].
- **Tool-life management:** F54 ✗ [S7]; F86 ✓ [S7].
- **Tool life monitoring:** F54 ✗ [S7]; F86 ✓ [S7].

### Giống nhau
- **Bù backlash:** F54 ✓ [S5]; F86 ✓ [S5].
- **Pitch Error Compensation:** F54 ✗ [S5]; F86 ✗ [S5].
- **ATC support:** F54 ✓ [S7]; F86 ✓ [S7].
- **Tool radius compensation in plane:** F54 ✓ [S7]; F86 ✓ [S7].
- **Look-ahead contour violantions detect:** F54 ✗ [S7]; F86 ✗ [S7].
- **MPG Simulation, MPG Offsets, Restart at feedhold, Start from any block:** cả hai đều ✓ [S8].`;

beforeEach(async () => { await i18n.changeLanguage('vi'); });

it('dựng hai bảng và khôi phục đúng 21 vị trí trích dẫn khi cần', () => {
    const focus = vi.fn();
    const sources = ['S6', 'S7', 'S5', 'S8'].map((source_id) => ({ source_id, title: source_id }));
    render(<AnswerMarkdown text={SAMPLE} staff sources={sources} messageId="m" setSourceFocus={focus} />);
    const tables = screen.getAllByRole('table');
    expect(tables).toHaveLength(2);
    const cells = (row) => Array.from(row.cells, (cell) => cell.textContent.trim());
    expect(tables.map((table) => table.rows.length)).toEqual([6, 7]);
    expect(cells(tables[0].rows[0])).toEqual(['Tiêu chí', 'F54', 'F86']);
    expect(cells(tables[0].rows[1])).toEqual(['DWO', '✗', '(Option)']);
    expect(cells(tables[1].rows[6]).slice(1)).toEqual(['✓', '✓']);
    expect(screen.queryAllByRole('button', { name: /^Nguồn / })).toHaveLength(0);
    fireEvent.click(screen.getByText('Hiện số nguồn'));
    const badges = screen.getAllByRole('button', { name: /^Nguồn / });
    expect(badges).toHaveLength(21);
    expect(badges.map((badge) => badge.textContent).join('')).toBe('111111222233332222224');
    fireEvent.click(badges[0]);
    expect(focus).toHaveBeenCalledWith(expect.objectContaining({ id: 'S6', messageId: 'm' }));
    fireEvent.click(screen.getByText('Ẩn số nguồn'));
    expect(within(screen.getAllByRole('table')[0]).queryByRole('button')).toBeNull();
});

it('giữ nguyên nếu đổi thứ tự model, thiếu nguồn, có thêm nhận xét hoặc đã có bảng', () => {
    for (const text of [
        SAMPLE.replace('F54 ✓ [S5]; F86', 'F86 ✓ [S5]; F54'),
        SAMPLE.replace(' [S6]', ''),
        SAMPLE + '\n\nGiải thích thêm.',
        comparisonTable(SAMPLE),
    ]) expect(comparisonTable(text)).toBe(text);
});

it('không đếm số nguồn trong mã và giữ huy hiệu của câu trả lời ngắn', () => {
    render(<AnswerMarkdown text="Xem [S1]. `[S2] [S3] [S4]`" />);
    expect(screen.getByText('1')).toBeTruthy();
    expect(screen.queryByText('Hiện số nguồn')).toBeNull();
});

it('thu gọn số nguồn trong bảng Markdown mới mà vẫn giữ liên kết', () => {
    const text = '| Mục | A | B |\n|---|---|---|\n| [X](https://example.com) | 1 [S1] | 2 [S2] |\n| Y | 3 [S3] | 4 [S4] |';
    render(<AnswerMarkdown text={text} staff />);
    expect(screen.getAllByRole('table')).toHaveLength(1);
    expect(screen.getByRole('link', { name: 'X' }).href).toBe('https://example.com/');
    expect(screen.getByText('Hiện số nguồn')).toBeTruthy();
});
