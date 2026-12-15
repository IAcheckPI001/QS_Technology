import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, within } from '@testing-library/react';
import i18n from '../i18n.js';
import Markdown from '../components/Markdown.jsx';
import SourceList, { Citation } from './SourceList.jsx';
import { groupSources, sourceNumbers } from './sourceModel.js';
import ImageViewer from './ImageViewer.jsx';

const SOURCES = [{ source_id: 'S1', title: 'F54 Operation Guide', pages: '41–42', images: [] }];
const img = (n) => ({ url: `https://signed.example/p${n}.png`, page: n });
// Backend trả nguồn theo thứ tự xuất hiện trong câu trả lời, giữ mã S# của bước tra cứu.
const MIXED = [
    { source_id: 'S4', title: 'Trọn bộ hệ thống', doc_id: 'astro', doc_title: 'QS Astro 10i', pages: '21', images: [img(21)] },
    { source_id: 'S6', title: 'Trọn bộ hệ thống', doc_id: 'astro', doc_title: 'QS Astro 10i', pages: '14', images: [img(14)] },
    { source_id: 'S3', title: 'Hardware', doc_id: 'sel', doc_title: 'Selection table', pages: '6', images: [img(6), img(7)] },
    { source_id: 'S2', title: 'Đã xác nhận · F86 có mấy trục?', doc_id: 'verified:7', pages: null, images: [],
      verified: { approved_by: 'expert', version: 2, updated_at: '2026-12-15T09:30:00Z' } },
];

beforeEach(async () => {
    await i18n.changeLanguage('vi');
    localStorage.clear();
});

describe('Huy hiệu trích dẫn của widget', () => {
    it('[S1] thành số tròn; di chuột hoặc Tab tới thì hiện tiêu đề và trang, rời thì ẩn', () => {
        render(<Markdown text="Homing [S1], xem thêm [S9]." renderCitation={(id) => <Citation key={id} id={id} sources={SOURCES} />} />);
        const badge = screen.getByRole('button', { name: 'Nguồn 1: F54 Operation Guide · tr. 41–42' });
        expect(badge.textContent).toBe('1');
        expect(screen.queryByRole('tooltip')).toBeNull();

        fireEvent.mouseEnter(badge);
        expect(screen.getByRole('tooltip').textContent).toBe('F54 Operation Guide · tr. 41–42');
        fireEvent.mouseLeave(badge);
        expect(screen.queryByRole('tooltip')).toBeNull();

        // Nguồn không có trong event `sources` (vd lịch sử tải lại): chỉ có mã nguồn.
        const unknown = screen.getByRole('button', { name: 'Nguồn 9: Nguồn S9' });
        fireEvent.focus(unknown);
        expect(screen.getByRole('tooltip').textContent).toBe('Nguồn S9');
        const closeWidget = vi.fn();
        window.addEventListener('keydown', closeWidget);
        try {
            fireEvent.keyDown(unknown, { key: 'Escape' });
            expect(screen.queryByRole('tooltip')).toBeNull();
            expect(closeWidget).not.toHaveBeenCalled();
            fireEvent.keyDown(unknown, { key: 'Escape' });
            expect(closeWidget).toHaveBeenCalledTimes(1);
        } finally {
            window.removeEventListener('keydown', closeWidget);
        }
    });

    it('đánh số lại 1, 2, 3… theo thứ tự xuất hiện; câu đã duyệt ghi người duyệt cho nhân viên, nhãn chung cho website', () => {
        expect([...sourceNumbers(MIXED).values()]).toEqual([1, 2, 3, 4]);
        const onActivate = vi.fn();
        const { rerender } = render(<Citation id="S2" sources={MIXED} staff onActivate={onActivate} />);
        const badge = screen.getByRole('button');
        expect(badge.textContent).toBe('4');
        fireEvent.mouseEnter(badge);
        expect(screen.getByRole('tooltip').textContent).toMatch(/^Đã xác nhận · F86 có mấy trục\? · Chuyên gia duyệt · phiên bản 2 · /);
        fireEvent.click(badge);
        expect(screen.queryByRole('tooltip')).toBeNull();
        expect(onActivate).toHaveBeenCalledWith('S2');
        rerender(<Citation id="S2" sources={MIXED} />);
        fireEvent.mouseEnter(screen.getByRole('button'));
        expect(screen.getByRole('tooltip').textContent).toBe('Đã xác nhận · F86 có mấy trục? · Thông tin đã được QS xác nhận');
    });
});

describe('Mở tài liệu nguồn đúng trang', () => {
    afterEach(() => vi.unstubAllEnvs());

    it('bật cờ: số trích dẫn và từng trang thành link /api/docs/{doc_id}#page=N; câu đã duyệt không có link', () => {
        vi.stubEnv('VITE_CHAT_DOC_LINKS', 'true');
        const onActivate = vi.fn();
        const { unmount } = render(<>
            <Citation id="S3" sources={MIXED} onActivate={onActivate} />
            <Citation id="S2" sources={MIXED} onActivate={onActivate} />
        </>);
        const link = screen.getByRole('link', { name: /^Nguồn 3: Selection table · Hardware · tr\. 6$/ });
        expect(link.getAttribute('href')).toBe('/api/docs/sel#page=6');
        expect(link.getAttribute('target')).toBe('_blank');
        expect(link.getAttribute('rel')).toBe('noopener noreferrer');
        fireEvent.click(link);
        expect(onActivate).not.toHaveBeenCalled();
        fireEvent.click(screen.getByRole('button', { name: /^Nguồn 4: Đã xác nhận/ }));
        expect(onActivate).toHaveBeenCalledWith('S2');
        unmount();

        localStorage.setItem('qs-chat-sources-open', '1');
        render(<SourceList sources={MIXED} />);
        expect(screen.getByRole('link', { name: 'Mở Trọn bộ hệ thống, trang 21' }).getAttribute('href')).toBe('/api/docs/astro#page=21');
        expect(screen.getByRole('link', { name: 'Mở Trọn bộ hệ thống, trang 14' }).getAttribute('href')).toBe('/api/docs/astro#page=14');
        expect(screen.queryByRole('link', { name: /F86 có mấy trục/ })).toBeNull();
    });

    it('tắt cờ (mặc định): không có link, giữ hành vi mở danh sách nguồn', () => {
        vi.stubEnv('VITE_CHAT_DOC_LINKS', undefined);
        const onActivate = vi.fn();
        render(<Citation id="S3" sources={MIXED} onActivate={onActivate} />);
        expect(screen.queryByRole('link')).toBeNull();
        fireEvent.click(screen.getByRole('button'));
        expect(onActivate).toHaveBeenCalledWith('S3');
    });
});

describe('Danh sách nguồn', () => {
    it('gom theo tài liệu, gộp cùng mục khác trang, câu đã duyệt thành nhóm riêng', () => {
        const groups = groupSources(MIXED);
        expect(groups.map((g) => [g.title, g.verified, g.items.map((i) => [i.label, i.entries.map((e) => e.number)])])).toEqual([
            ['QS Astro 10i', false, [['Trọn bộ hệ thống', [1, 2]]]],
            ['Selection table', false, [['Hardware', [3]]]],
            [null, true, [['F86 có mấy trục?', [4]]]],
        ]);
    });

    it('thu gọn mặc định, nhớ lựa chọn mở; ảnh thu nhỏ tối đa 3 và ô +N', () => {
        const onOpenImage = vi.fn();
        const { unmount } = render(<SourceList sources={MIXED} onOpenImage={onOpenImage} />);
        const toggle = screen.getByRole('button', { name: 'Nguồn · 3 tài liệu' });
        expect(toggle.getAttribute('aria-expanded')).toBe('false');
        expect(screen.queryByText('QS Astro 10i')).toBeNull();
        fireEvent.click(toggle);
        expect(screen.getByText('QS Astro 10i')).toBeTruthy();
        expect(screen.getByText('QS Astro 10i').closest('section').textContent).toContain('tr. 21, 14');

        const thumbs = screen.getAllByRole('button', { name: /^Xem ảnh / });
        expect(thumbs).toHaveLength(3);
        fireEvent.click(screen.getByRole('button', { name: 'Xem thêm 1 ảnh' }));
        expect(onOpenImage).toHaveBeenLastCalledWith(expect.any(Array), 3);
        expect(onOpenImage.mock.lastCall[0]).toHaveLength(4);
        unmount();
        render(<SourceList sources={MIXED} />);
        expect(screen.getByRole('button', { name: 'Nguồn · 3 tài liệu' }).getAttribute('aria-expanded')).toBe('true');
    });

    it('bấm số trích dẫn thì mở danh sách và đánh dấu đúng nguồn', () => {
        const { rerender } = render(<SourceList sources={MIXED} focus={null} />);
        rerender(<SourceList sources={MIXED} focus={{ id: 'S3', at: 1 }} />);
        expect(screen.getByRole('button', { name: 'Nguồn · 3 tài liệu' }).getAttribute('aria-expanded')).toBe('true');
        expect(screen.getByText('Hardware').closest('p').hasAttribute('data-active')).toBe(true);
    });
});

describe('Xem ảnh trong khung chat', () => {
    afterEach(() => vi.useRealTimers());

    it('chuyển ảnh, phóng to, Esc chỉ đóng trình xem', () => {
        const images = [{ url: 'https://a/1.png', caption: 'Bảng · tr. 1' }, { url: 'https://a/2.png', caption: 'Bảng · tr. 2' }];
        const onClose = vi.fn();
        const outer = vi.fn();
        window.addEventListener('keydown', outer);
        render(<ImageViewer images={images} index={1} onClose={onClose} />);
        const dialog = screen.getByRole('dialog', { name: 'Xem ảnh tài liệu' });
        expect(within(dialog).getByText('2 / 2')).toBeTruthy();
        expect(document.activeElement).toBe(within(dialog).getByRole('button', { name: 'Đóng' }));
        fireEvent.click(within(dialog).getByRole('button', { name: 'Ảnh sau' }));
        expect(within(dialog).getByRole('img').getAttribute('alt')).toBe('Bảng · tr. 1');
        act(() => { fireEvent.keyDown(window, { key: 'ArrowLeft' }); });
        expect(within(dialog).getByText('2 / 2')).toBeTruthy();
        fireEvent.click(within(dialog).getByRole('button', { name: 'Phóng to' }));
        expect(within(dialog).getByRole('img').style.width).toBe('175%');
        expect(within(dialog).getByRole('link', { name: 'Mở ảnh gốc' }).getAttribute('href')).toBe('https://a/2.png');
        fireEvent.keyDown(document.activeElement, { key: 'Escape' });
        expect(onClose).toHaveBeenCalledTimes(1);
        expect(outer).not.toHaveBeenCalledWith(expect.objectContaining({ key: 'Escape' }));
        window.removeEventListener('keydown', outer);
    });
});
