import { it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import Markdown from './Markdown.jsx';

it('giữ nguyên trường liên hệ và ký tự đặc biệt của bảng CRM trong chat và lịch sử', () => {
  const text = String.raw`| STT | Mã | Email | Điện thoại | Ghi chú |
| ---: | --- | --- | --- | --- |
| 1 | KH001 | a+b_test.00@example.org | 001234 | a\|b \<b\>\[S1\] \[x\](javascript:alert(1)) |`;
  const { container } = render(<Markdown text={text} />);
  expect(screen.getAllByRole('cell').map(cell => cell.textContent)).toEqual([
    '1', 'KH001', 'a+b_test.00@example.org', '001234', 'a|b <b>[S1] [x](javascript:alert(1))',
  ]);
  expect(container.querySelector('script, img, b, a[href^="javascript:"]')).toBeNull();
});
