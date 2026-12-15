import { errorFromResponse } from './errors.js';
import { readFlowEvents } from './flowTests.js';

// Chỉ dùng trong TestChat. Không chuyển cookie Workspace hay token CRM cho dịch vụ thử.
export function reviewLab(tester) {
  const key = 'qs-review-lab:' + tester;
  const token = sessionStorage.getItem(key) || crypto.randomUUID();
  sessionStorage.setItem(key, token);
  const request = async (path, body, signal) => {
    const response = await fetch('http://127.0.0.1:8791' + path, {
      method: body ? 'POST' : 'GET', signal, credentials: 'omit', redirect: 'error', cache: 'no-store',
      headers: { Authorization: 'Bearer ' + token, 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (!response.ok) throw await errorFromResponse(response);
    return response;
  };
  const json = (...args) => request(...args).then((response) => response.json());
  return {
    list: (signal) => json('/lab/reviews', undefined, signal),
    evidence: (id, signal) => json('/lab/evidence/' + id, undefined, signal),
    stream: async (_, body, { signal, onEvent }) => {
      const response = await request('/chat/crm', { ...body, user_id: 'staff' }, signal);
      await readFlowEvents(response, onEvent);
    },
    submit: (session, payload, signal) => json('/chat/crm/reviews', {
      ...payload, session_id: session, user_id: 'staff',
    }, signal),
    decide: (ticket, answer) => json('/chat/crm/reviews/' + ticket.history_id + '/decision', {
      reviewer_id: '76a12432-5b85-4cc4-ae14-54f085cf4f67',
      decision: answer ? 'approve' : 'reject',
      correction: answer && answer !== (ticket.proposed || ticket.original) ? answer : undefined,
      // Phiên bản chuyên gia đã thấy; bản đã đổi thì backend trả 409 review_outdated.
      version: ticket.base_version,
    }),
  };
}
