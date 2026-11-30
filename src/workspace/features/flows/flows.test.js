import { describe, expect, it } from 'vitest';
import { parseSse } from '../../api/flowTests.js';
import { conversationParams } from '../../api/conversations.js';
import { buildTraceGraph } from '../conversations/traceGraphModel.js';
import { toApiFilters } from '../conversations/filterModel.js';
import { applySpan, currentStep, finishRun, initialRun, progressOf, runTrace, startRun } from './flowRunModel.js';

const start = (span_id, parent_id, name, kind, start_ms, attributes = {}) => ({ phase: 'start', span_id, parent_id, name, kind, start_ms, attributes });
const end = (event, duration_ms, status = 'ok', attributes = {}) => ({ ...event, phase: 'end', duration_ms, status, attributes });

describe('đọc SSE của lượt thử', () => {
  it('tách event hoàn chỉnh, giữ phần dở dang cho lần đọc sau', () => {
    const { events, rest } = parseSse('event: span\ndata: {"phase":"start","span_id":"0002"}\n\nevent: delta\ndata: {"text":"Xin"}\n\nevent: do');
    expect(events).toEqual([
      { name: 'span', data: { phase: 'start', span_id: '0002' } },
      { name: 'delta', data: { text: 'Xin' } },
    ]);
    expect(rest).toBe('event: do');
  });
});

describe('lượt chạy của Quản lý luồng', () => {
  it('trước khi gửi: sơ đồ đủ bước chuẩn của quy trình ở trạng thái Chờ', () => {
    const graph = buildTraceGraph(runTrace(initialRun('website'), 0));
    const ghosts = graph.nodes.filter((node) => node.ghost).map((node) => node.name);
    expect(ghosts).toEqual(['stage.security', 'stage.context_load', 'stage.prune', 'stage.clarification', 'stage.analysis', 'stage.execution', 'stage.compose', 'history.write']);
    expect(graph.nodes.find((node) => node.variant === 'trigger').label).toBe('Yêu cầu đến · Website');
  });

  it('event span mở/đóng: bước chạy, xong, lỗi; nhật ký; bước đang chạy; tiến độ', () => {
    let run = startRun('website');
    const security = start('0002', '0001', 'stage.security', 'stage', 30);
    run = applySpan(run, security);
    expect(currentStep(run).name).toBe('stage.security');
    run = applySpan(run, end(security, 4, 'ok', { action: 'allow' }));
    const analysis = start('0003', '0001', 'stage.analysis', 'stage', 120);
    run = applySpan(run, analysis);
    const llm = start('0004', '0003', 'llm.chat_json', 'llm', 126, { model: 'gpt-4o-mini', messages: 2 });
    run = applySpan(run, llm);

    let graph = buildTraceGraph(runTrace(run, 500));
    expect(run.rootId).toBe('0001');
    expect(graph.nodes.find((node) => node.id === '0003').span.status).toBe('running');
    expect(graph.edges.find((edge) => edge.target === '0004').tone).toBe('running');
    expect(currentStep(run).name).toBe('llm.chat_json');
    expect(graph.nearestVisible('0004')).toBe('0004');
    expect(progressOf(graph, run.status)).toMatchObject({ now: 1, tone: 'running' });

    run = applySpan(run, end(llm, 1300, 'error', { provider_error_code: 'insufficient_quota' }));
    run = applySpan(run, end(analysis, 1310, 'error'));
    run = finishRun(run, 'error', { at: 1500, outcome: 'analysis_error' });
    graph = buildTraceGraph(runTrace(run, 1500));
    expect(graph.nodes.find((node) => node.id === '0004').tag?.text).toBe('Lỗi gốc');
    expect(graph.nodes.find((node) => node.variant === 'trigger').failed).toBe(true);
    expect(run.log.map((entry) => entry.level)).toEqual(['info', 'ok', 'info', 'info', 'error', 'error']);
    expect(run.log[1].msg).toContain('stage.security · xong');
  });

  it('Dừng: bước đang chạy thành đã dừng, nhật ký ghi một dòng', () => {
    let run = applySpan(startRun('crm'), start('0002', '0001', 'agent.run', 'internal', 180));
    run = finishRun(run, 'stopped', { at: 900 });
    expect(run.spans['0002'].status).toBe('cancelled');
    expect(run.log.at(-1).level).toBe('warn');
    expect(runTrace(run, 900).outcome).toBe('client_disconnected');
  });
});

describe('bộ lọc lượt thử ở Lịch sử hội thoại', () => {
  it('mặc định không gửi origin (máy chủ chỉ trả chat thật); bật "Hiện lượt kiểm thử" gửi origin=all', () => {
    const base = { q: '', channel: '', status: '', model: '', time: '30d', from: '', to: '', tests: '' };
    expect(conversationParams(toApiFilters(base, '2026-11-29')).origin).toBeUndefined();
    expect(conversationParams(toApiFilters({ ...base, tests: '1' }, '2026-11-29')).origin).toBe('all');
  });
});
