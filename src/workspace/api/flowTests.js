// Lượt thử của Quản lý luồng (D-016): POST /workspace/flow-tests/{website,crm}, đọc SSE của chính lượt đó
// (`span`, `status`, `delta`, `sources`, `done`, `error`; api_guidelines.md). Backend chỉ có route này khi bật
// FLOW_TEST_ENABLED. Màn hình không gọi fetch trực tiếp mà qua đây (quy tắc của luồng).

import { CSRF_COOKIE, CSRF_HEADER } from '../config.js';
import { buildUrl, readCookie } from './client.js';
import { ApiError, errorFromResponse } from './errors.js';

/** Tách các event SSE hoàn chỉnh khỏi bộ đệm; phần chưa đủ một event trả lại trong `rest`. */
export function parseSse(buffer) {
  const events = [];
  const blocks = buffer.replace(/\r\n/g, '\n').split('\n\n');
  const rest = blocks.pop();
  for (const block of blocks) {
    let name = 'message';
    const data = [];
    for (const line of block.split('\n')) {
      if (line.startsWith('event:')) name = line.slice(6).trim();
      else if (line.startsWith('data:')) data.push(line.slice(5).trimStart());
    }
    if (!data.length) continue;
    try {
      events.push({ name, data: JSON.parse(data.join('\n')) });
    } catch {
      events.push({ name, data: data.join('\n') });
    }
  }
  return { events, rest };
}

/**
 * Gửi một câu hỏi thử và gọi `onEvent(name, data)` cho từng event khi nhận được.
 * channel: 'website' | 'crm'; body giống POST /chat/website, /chat/crm.
 * Lỗi trước khi stream (vd 429 flow_test_busy, 404 session_not_found) ném ApiError; huỷ bằng `signal`.
 */
export async function streamFlowTest(channel, body, { signal, tester, onEvent } = {}) {
  const headers = { 'Content-Type': 'application/json', Accept: 'text/event-stream' };
  const csrf = readCookie(CSRF_COOKIE);
  if (csrf) headers[CSRF_HEADER] = csrf;
  if (tester) headers['X-Flow-Tester'] = tester;

  let response;
  try {
    response = await fetch(buildUrl(`/workspace/flow-tests/${channel}`), {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
      credentials: 'include',
      signal,
    });
  } catch (cause) {
    if (cause && cause.name === 'AbortError') throw new ApiError({ kind: 'aborted', message: 'aborted' });
    throw new ApiError({ kind: 'network' });
  }
  if (!response.ok) throw await errorFromResponse(response);
  return readFlowEvents(response, onEvent);
}

export async function readFlowEvents(response, onEvent) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parsed = parseSse(buffer);
      buffer = parsed.rest;
      parsed.events.forEach((event) => onEvent?.(event.name, event.data));
    }
    const tail = parseSse(`${buffer}\n\n`);
    tail.events.forEach((event) => onEvent?.(event.name, event.data));
  } catch (cause) {
    if (cause && cause.name === 'AbortError') throw new ApiError({ kind: 'aborted', message: 'aborted' });
    throw new ApiError({ kind: 'network' });
  }
}

export const flowTestsApi = { stream: streamFlowTest };
