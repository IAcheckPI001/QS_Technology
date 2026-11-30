// Trạng thái một lượt thử của Quản lý luồng (mock 8, M8): gom event SSE `span` thành cây span "đang chạy" để vẽ
// bằng chính buildTraceGraph của màn Diễn biến. Bước chưa tới là node "Chờ" (bước chuẩn của quy trình, FLOW_STEPS).
// Hàm thuần, không phụ thuộc React.

import { S } from '../../strings.vi.js';
import { formatDurationShort } from '../../utils/format.js';
import { formatAttr } from '../conversations/traceGraphModel.js';
import { isFailed, spanLabel } from '../conversations/traceModel.js';

// Luồng của màn → kênh của route và quy trình (thuộc tính `flow` của span gốc ở backend).
export const FLOWS = {
  website: { channel: 'website', flow: 'pipeline' },
  crm: { channel: 'crm', flow: 'agent' },
};

export function initialRun(flowKey) {
  return { flow: flowKey, status: 'idle', rootId: null, spans: {}, order: [], log: [], endedAt: null, outcome: null };
}

export function startRun(flowKey) {
  return { ...initialRun(flowKey), status: 'running' };
}

/** Thêm một event `span` (mở hoặc đóng). */
export function applySpan(run, event) {
  const spans = { ...run.spans };
  let rootId = run.rootId;
  if (event.phase === 'start') {
    if (!rootId && event.parent_id && !spans[event.parent_id]) rootId = event.parent_id;
    spans[event.span_id] = {
      span_id: event.span_id,
      parent_id: event.parent_id,
      name: event.name,
      kind: event.kind,
      start_ms: event.start_ms,
      duration_ms: null,
      status: 'running',
      attributes: event.attributes || {},
    };
  } else {
    const opened = spans[event.span_id] || {
      span_id: event.span_id, parent_id: event.parent_id, name: event.name, kind: event.kind, start_ms: event.start_ms,
    };
    spans[event.span_id] = {
      ...opened,
      duration_ms: event.duration_ms,
      status: event.status || 'ok',
      attributes: { ...(opened.attributes || {}), ...(event.attributes || {}) },
    };
  }
  const order = run.order.includes(event.span_id) ? run.order : [...run.order, event.span_id];
  return { ...run, rootId, spans, order, log: [...run.log, logEntry(event, spans[event.span_id])] };
}

/** Kết thúc lượt: xong (`done`), lỗi (`error` SSE hoặc lỗi trước stream), hoặc người thử bấm Dừng. */
export function finishRun(run, status, { at = null, outcome = null } = {}) {
  const spans = { ...run.spans };
  if (status === 'stopped') {
    for (const id of Object.keys(spans)) if (spans[id].status === 'running') spans[id] = { ...spans[id], status: 'cancelled' };
  }
  const log = status === 'stopped'
    ? [...run.log, { id: `stop:${run.log.length}`, time: at ?? 0, level: 'warn', label: S.flows.stopped, msg: S.flows.stoppedLog }]
    : run.log;
  return { ...run, spans, status, endedAt: at, outcome, log };
}

function logEntry(event, span) {
  const at = event.phase === 'start' ? event.start_ms : event.start_ms + (event.duration_ms || 0);
  const attrs = Object.entries(event.attributes || {}).map(([key, value]) => `${key}=${formatAttr(value)}`).join(' · ');
  let level = 'info';
  let head = S.flows.logStart;
  if (event.phase === 'end') {
    const failed = isFailed(event.status);
    level = failed ? (event.attributes?.repairable ? 'warn' : 'error') : 'ok';
    head = `${event.status === 'ok' ? S.flows.logDone : event.status} · ${formatDurationShort(event.duration_ms)}`;
  }
  return {
    id: `${event.span_id}:${event.phase}`,
    spanId: event.span_id,
    time: at,
    level,
    label: spanLabel(span),
    msg: `${event.name} · ${head}${attrs ? ` · ${attrs}` : ''}`,
  };
}

/** Trace "đang chạy" cho buildTraceGraph: span gốc dựng lại (backend không phát event cho span gốc). */
export function runTrace(run, elapsedMs) {
  const { channel, flow } = FLOWS[run.flow];
  const rootStatus = { idle: 'unfinished', running: 'running', done: 'ok', stopped: 'cancelled', error: run.outcome || 'error' }[run.status];
  const rootId = run.rootId || 'root';
  const root = {
    span_id: rootId,
    parent_id: null,
    name: 'chat.request',
    kind: 'server',
    start_ms: 0,
    duration_ms: run.status === 'running' || run.status === 'idle' ? null : run.endedAt ?? elapsedMs,
    status: rootStatus,
    attributes: { flow },
  };
  const spans = run.order.map((id) => ({ ...run.spans[id], parent_id: run.spans[id].parent_id || rootId }));
  return {
    trace_id: 'live',
    channel,
    outcome: run.status === 'done' ? 'ok' : run.status === 'error' ? run.outcome || 'error' : run.status === 'stopped' ? 'client_disconnected' : null,
    summary: {},
    spans: [root, ...spans],
  };
}

/** Bước đang chạy sâu nhất (mở gần nhất, chưa đóng): để nói "Đang chạy: …" và cuộn theo. */
export function currentStep(run) {
  for (let i = run.order.length - 1; i >= 0; i -= 1) {
    const span = run.spans[run.order[i]];
    if (span.status === 'running') return span;
  }
  return null;
}

/** Tiến độ theo các bước chính của sơ đồ (trừ nút gốc): đã xong / tổng. */
export function progressOf(graph, status) {
  const main = graph.nodes.filter((node) => node.variant === 'main');
  const done = main.filter((node) => !node.ghost && node.span.status !== 'running').length;
  const tone = status === 'done' ? 'done' : status === 'stopped' ? 'stopped' : status === 'error' ? 'error' : 'running';
  return { now: done, max: main.length, tone, text: S.flows.progress(done, main.length), label: S.flows.progressLabel };
}
