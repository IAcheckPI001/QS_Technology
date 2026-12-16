import { renderHook } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { useWidgetTiming } from './useWidgetTiming.js';

afterEach(() => {
    document.documentElement.removeAttribute('data-qs-timing');
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
});

it('DEV measures only rendered text and delivers one timing record without message content', () => {
    const pending = [];
    vi.stubGlobal('requestAnimationFrame', callback => pending.push(callback));
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({}));
    let now = 0;
    vi.spyOn(performance, 'now').mockImplementation(() => now);
    const answer = { innerText: '', getClientRects: () => [{}] };
    const article = { querySelector: selector => selector === '.qs-chat-answer' ? answer : null };
    const list = { current: { querySelector: () => article } };
    document.documentElement.setAttribute('data-qs-timing', '');
    const { result, rerender } = renderHook(last => useWidgetTiming(list, last, false));
    result.current('turn');
    rerender({ id: 'turn' });
    pending.shift()();
    expect(fetch).not.toHaveBeenCalled();
    answer.innerText = 'private answer';
    now = 320;
    rerender({ id: 'turn', content: answer.innerText });
    pending.shift()();
    now = 550;
    rerender({ id: 'turn', historyId: 'history' });
    pending.shift()();
    pending.shift()();
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({
        history_id: 'history', first_ms: 320, done_ms: 550, status_ms: null,
    });
});

it('does not measure by default', () => {
    vi.stubGlobal('requestAnimationFrame', vi.fn());
    const { result, rerender } = renderHook(last => useWidgetTiming({}, last, false));
    result.current('turn');
    rerender({ id: 'turn' });
    expect(requestAnimationFrame).not.toHaveBeenCalled();
});
