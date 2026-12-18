import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import Markdown from './Markdown.jsx';
import { linkCitations } from './markdownCitations.js';
import { internalPath } from './internalPath.js';

describe('linkCitations', () => {
  it('đổi [S1] thành link nội bộ, giữ nguyên trong code', () => {
    expect(linkCitations('Xem [S1][S12].')).toBe('Xem [S1](#cite-S1)[S12](#cite-S12).');
    expect(linkCitations('`[S1]` và\n```\n[S2]\n```\n[S3]')).toBe('`[S1]` và\n```\n[S2]\n```\n[S3](#cite-S3)');
    expect(linkCitations(null)).toBe('');
  });
});

describe('Markdown', () => {
  it('render tiêu đề, bảng GFM, danh sách, trích dẫn và code; không hiện cú pháp thô', () => {
    const text = [
      '### Cách sử dụng bộ điều khiển F86',
      '',
      '**Đậm** và *nghiêng*.',
      '',
      '| Thông số | F54 |',
      '|---|---|',
      '| Số trục | 4 |',
      '',
      '1. Một',
      '2. Hai',
      '',
      '> Lưu ý',
      '',
      '`G28`',
    ].join('\n');
    const { container } = render(<Markdown text={text} />);
    expect(screen.getByRole('heading', { level: 3, name: 'Cách sử dụng bộ điều khiển F86' })).toBeTruthy();
    expect(screen.getByRole('table')).toBeTruthy();
    expect(screen.getByRole('columnheader', { name: 'Thông số' })).toBeTruthy();
    expect(screen.getByRole('cell', { name: '4' })).toBeTruthy();
    expect(container.querySelector('strong').textContent).toBe('Đậm');
    expect(container.querySelector('em').textContent).toBe('nghiêng');
    expect(container.querySelectorAll('ol li')).toHaveLength(2);
    expect(container.querySelector('blockquote').textContent.trim()).toBe('Lưu ý');
    expect(container.querySelector('code').textContent).toBe('G28');
    expect(container.textContent).not.toContain('###');
    expect(container.textContent).not.toContain('|---');
  });

  it('link http mở tab mới; link javascript: và HTML thô không được render', () => {
    const { container } = render(<Markdown text={'[Tài liệu](https://qstcnc.com/a) [xấu](javascript:alert(1)) <b>thô</b>'} />);
    const link = screen.getByRole('link', { name: 'Tài liệu' });
    expect(link.getAttribute('target')).toBe('_blank');
    expect(link.getAttribute('rel')).toBe('noopener noreferrer');
    expect(screen.queryByRole('link', { name: 'xấu' })).toBeNull();
    expect(container.querySelector('b')).toBeNull();
  });

  it('[S1] thành huy hiệu tròn; renderCitation thay được huy hiệu', () => {
    const { rerender } = render(<Markdown text="Homing [S1]." />);
    expect(screen.getByLabelText('Nguồn S1').textContent).toBe('1');
    expect(screen.queryByText(/\[S1\]/)).toBeNull();
    rerender(<Markdown text="Homing [S2]." renderCitation={(id) => <button key={id} type="button">{`nút ${id}`}</button>} />);
    expect(screen.getByRole('button', { name: 'nút S2' })).toBeTruthy();
  });
});

describe('Markdown internal links', () => {
    it('calls onNavigate for an internal path instead of following href', () => {
        const onNavigate = vi.fn();
        render(<Markdown text="[Mở cuộc trò chuyện](/erp/internal-chat?c=59cdbe15)" onNavigate={onNavigate} />);
        const link = screen.getByRole('link', { name: 'Mở cuộc trò chuyện' });
        expect(link.getAttribute('target')).toBeNull();
        const event = new MouseEvent('click', { bubbles: true, cancelable: true });
        fireEvent(link, event);
        expect(event.defaultPrevented).toBe(true);
        expect(onNavigate).toHaveBeenCalledWith('/erp/internal-chat?c=59cdbe15');
    });

    it('renders internal paths as plain text without onNavigate', () => {
        render(<Markdown text="[Khách](/crm/customers/abc)" />);
        expect(screen.queryByRole('link')).toBeNull();
        expect(screen.getByText('Khách')).toBeTruthy();
    });

    it('keeps external links in a new tab even with onNavigate', () => {
        const onNavigate = vi.fn();
        render(<Markdown text="[Web](https://example.com/a)" onNavigate={onNavigate} />);
        const link = screen.getByRole('link', { name: 'Web' });
        expect(link.getAttribute('target')).toBe('_blank');
        fireEvent.click(link);
        expect(onNavigate).not.toHaveBeenCalled();
    });

    it('absolute link on the parent origin navigates in place; other origins open a new tab', () => {
        const onNavigate = vi.fn();
        render(<Markdown text={'[Khách](https://erp.qstcnc.com/crm/customers/abc) [Khác](https://qstcnc.com/a)'}
            onNavigate={onNavigate} navigateOrigin="https://erp.qstcnc.com" />);
        fireEvent.click(screen.getByRole('link', { name: 'Khách' }));
        expect(onNavigate).toHaveBeenCalledWith('/crm/customers/abc');
        expect(screen.getByRole('link', { name: 'Khác' }).getAttribute('target')).toBe('_blank');
        expect(internalPath('https://erp.qstcnc.com.evil.example/x', 'https://erp.qstcnc.com')).toBeNull();
        expect(internalPath('https://erp.qstcnc.com//evil.example', 'https://erp.qstcnc.com')).toBeNull();
    });

    it('accepts only single-slash relative paths', () => {
        expect(internalPath('/crm/customers/1')).toBe('/crm/customers/1');
        expect(internalPath('//evil.example/x')).toBeNull();
        expect(internalPath('/\\evil.example')).toBeNull();
        expect(internalPath('javascript:alert(1)')).toBeNull();
        expect(internalPath('crm/customers')).toBeNull();
        expect(internalPath('/a b')).toBeNull();
    });
});

