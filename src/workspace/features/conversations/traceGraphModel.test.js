import { describe, expect, it } from 'vitest';
import { buildTraceGraph, formatAttr, splitAttributes } from './traceGraphModel.js';

const sp = (span_id, parent_id, name, kind, start_ms, duration_ms, status = 'ok', attributes = {}) => ({ span_id, parent_id, name, kind, start_ms, duration_ms, status, attributes });

// Lượt website lỗi ở bước phân tích (dữ liệu thật 17/11, mock 4a/4e).
const pipelineError = {
  channel: 'website',
  outcome: 'analysis_error',
  summary: { llm_calls: 1 },
  spans: [
    sp('1', null, 'chat.request', 'server', 0, 5755, 'analysis_error', { flow: 'pipeline', history_status: 'error' }),
    sp('2', '1', 'session.resolve', 'db', 122, 41),
    sp('3', '1', 'stage.security', 'stage', 166, 4, 'ok', { action: 'allow' }),
    sp('4', '1', 'stage.context_load', 'stage', 170, 40, 'ok', { history_messages: 6 }),
    sp('5', '1', 'stage.prune', 'stage', 210, 335, 'ok', { history_messages: 6 }),
    sp('6', '1', 'stage.clarification', 'stage', 545, 0, 'ok', { pending: false }),
    sp('7', '1', 'stage.analysis', 'stage', 545, 5145, 'error', { error_type: 'RateLimitError' }),
    sp('8', '7', 'llm.chat_json', 'llm', 545, 5064, 'error', { model: 'gpt-4o-mini', messages: 2, provider_error_code: 'insufficient_quota', http_status: 429 }),
    sp('9', '1', 'history.write', 'db', 5690, 34, 'ok', { history_status: 'error' }),
  ],
};

// Lượt CRM agent có lỗi công cụ (dữ liệu thật 12/11, mock 4b/4e); span công cụ ở fixture cũ không có `step`.
const agentToolErrors = {
  channel: 'crm',
  outcome: 'ok',
  summary: { tool_calls: 3, failed_tool_calls: 2 },
  spans: [
    sp('1', null, 'chat.request', 'server', 0, 13012, 'ok', { flow: 'agent', tool_errors: ['crm_schema:crm_query_invalid', 'crm_query:crm_unavailable'] }),
    sp('2', '1', 'session.resolve', 'db', 103, 44),
    sp('3', '1', 'stage.security', 'stage', 418, 1),
    sp('4', '1', 'stage.context_load', 'stage', 419, 212),
    sp('5', '1', 'stage.prune', 'stage', 631, 381),
    sp('6', '1', 'agent.run', 'internal', 1013, 11706),
    sp('7', '6', 'agent.wait_slot', 'internal', 1013, 0),
    sp('8', '6', 'llm.chat_tools', 'llm', 1013, 3174, 'ok', { step: 1 }),
    sp('9', '6', 'tool.crm_schema', 'tool', 4188, 941, 'crm_query_invalid'),
    sp('10', '9', 'http.crm_datasets', 'http', 4397, 743, 'http_404', { status_code: 404 }),
    sp('11', '6', 'tool.crm_schema', 'tool', 5130.4, 0, 'deduplicated'),
    sp('12', '6', 'llm.chat_tools', 'llm', 5130.6, 1262, 'ok', { step: 2 }),
    sp('13', '6', 'tool.crm_query', 'tool', 6393, 399, 'crm_unavailable', { step: 2, dataset: 'customers' }),
    sp('14', '6', 'llm.chat_tools', 'llm', 7230, 1104, 'ok', { step: 3 }),
    sp('15', '1', 'history.write', 'db', 12720, 76),
    sp('16', '1', 'session.lease_release', 'db', 12797, 215),
  ],
};

const ids = (graph) => graph.nodes.map((node) => node.id);
const node = (graph, id) => graph.nodes.find((item) => item.id === id);

describe('sơ đồ diễn biến', () => {
  it('dòng chính theo thời gian, bước phiên ẩn mặc định, bật lên thì có', () => {
    const graph = buildTraceGraph(pipelineError);
    expect(ids(graph)).not.toContain('2');
    expect(node(graph, '1').variant).toBe('trigger');
    expect(node(graph, '1').label).toBe('Yêu cầu đến · Website');
    const withInfra = buildTraceGraph(pipelineError, { showInfra: true });
    expect(ids(withInfra)).toContain('2');
    // Bước phiên ẩn vẫn được kể trong bước con của nút gốc.
    expect(node(graph, '1').hidden.map((item) => item.span.span_id)).toEqual(['2']);
  });

  it('bước chuẩn chưa chạy hiện thành node "Chưa chạy", đặt sau phân tích, có đường vòng tới lưu lịch sử', () => {
    const graph = buildTraceGraph(pipelineError);
    const mainRow = graph.nodes.filter((item) => item.variant !== 'sub').sort((a, b) => a.x - b.x).map((item) => item.id);
    expect(mainRow).toEqual(['1', '3', '4', '5', '6', '7', 'ghost:stage.execution', 'ghost:stage.compose', '9']);
    expect(node(graph, 'ghost:stage.execution').label).toBe('Tra cứu tài liệu');
    const bypass = graph.edges.find((edge) => edge.kind === 'bypass');
    expect(bypass).toMatchObject({ source: '7', target: '9', tone: 'danger', label: 'lỗi → lưu lượt' });
    const intoGhost = graph.edges.find((edge) => edge.target === 'ghost:stage.execution');
    expect(intoGhost).toMatchObject({ tone: 'light', dashed: true });
  });

  it('lỗi gốc: tag trên bước con gây lỗi, bước cha lỗi lan lên không có tag; chọn sẵn lỗi gốc', () => {
    const graph = buildTraceGraph(pipelineError);
    expect(node(graph, '8').tag).toMatchObject({ text: 'Lỗi gốc' });
    expect(node(graph, '8').variant).toBe('sub');
    expect(node(graph, '7').tag).toBeNull();
    expect(node(graph, '7').failed).toBe(true);
    expect(graph.focusId).toBe('8');
    expect(graph.edges.find((edge) => edge.target === '7').tone).toBe('danger');
  });

  it('trợ lý CRM: vòng gọi AI theo step, công cụ dưới vòng đã gọi nó (không có step thì theo vòng trước nó)', () => {
    const graph = buildTraceGraph(agentToolErrors);
    expect(graph.bands).toHaveLength(1);
    const llm1 = node(graph, '8');
    const tool1 = node(graph, '9');
    const dedup = node(graph, '11');
    const tool2 = node(graph, '13');
    expect(tool1.x).toBe(llm1.x);
    expect(dedup.x).toBe(llm1.x);
    expect(dedup.y).toBeGreaterThan(tool1.y);
    expect(tool2.x).toBe(node(graph, '12').x);
    // Lỗi gốc là span http ẩn bên trong công cụ: công cụ mang tag "Lỗi gốc ở bước con".
    expect(tool1.tag).toMatchObject({ text: 'Lỗi gốc ở bước con' });
    expect(tool1.hidden.map((item) => item.span.span_id)).toEqual(['10']);
    expect(node(graph, '6').tag).toMatchObject({ text: '2 bước con lỗi', tone: 'warning' });
    expect(node(graph, '1').warn).toBe(true);
    expect(graph.focusId).toBe('9');
    // Chờ lượt xử lý không vẽ, nằm trong bước con của trợ lý.
    expect(node(graph, '6').hidden.map((item) => item.span.span_id)).toEqual(['7']);
    expect(graph.edges.find((edge) => edge.target === '11').dashed).toBe(true);
  });

  it('bố cục điện thoại: cột chính dọc, bước con bên phải, đường vòng bên trái', () => {
    const graph = buildTraceGraph(pipelineError, { layout: 'compact' });
    const mains = graph.nodes.filter((item) => item.variant !== 'sub');
    expect(new Set(mains.map((item) => item.x)).size).toBe(1);
    expect(mains.map((item) => item.y)).toEqual([...mains.map((item) => item.y)].sort((a, b) => a - b));
    expect(node(graph, '8').x).toBeGreaterThan(node(graph, '7').x);
    expect(node(graph, '8').y).toBe(node(graph, '7').y);
    expect(graph.edges.find((edge) => edge.kind === 'bypass')).toMatchObject({ sourceHandle: 'ls', targetHandle: 'l' });
    expect(graph.width).toBeLessThanOrEqual(375);
  });

  it('bị chặn: chỉ cần kiểm tra an toàn và lưu lịch sử, không có bước chưa chạy', () => {
    const graph = buildTraceGraph({
      outcome: 'request_blocked',
      spans: [
        sp('1', null, 'chat.request', 'server', 0, 400, 'ok', { flow: 'blocked' }),
        sp('2', '1', 'stage.security', 'stage', 250, 2, 'ok', { action: 'block' }),
        sp('3', '1', 'history.write', 'db', 260, 90),
      ],
    });
    expect(graph.nodes.some((item) => item.ghost)).toBe(false);
    expect(graph.edges.some((edge) => edge.kind === 'bypass')).toBe(false);
  });

  it('trả lời cố định thay cho soạn câu trả lời không tính là thiếu bước', () => {
    const graph = buildTraceGraph({
      outcome: 'ok',
      spans: ['stage.security', 'stage.context_load', 'stage.prune', 'stage.clarification', 'stage.analysis', 'stage.execution', 'stage.direct', 'history.write']
        .map((name, i) => sp(String(i + 2), '1', name, 'stage', i * 10, 5))
        .concat(sp('1', null, 'chat.request', 'server', 0, 100, 'ok', { flow: 'pipeline' })),
    });
    expect(graph.nodes.some((item) => item.ghost)).toBe(false);
  });

  it('thuộc tính chia đầu vào / đầu ra, bỏ khoá kỹ thuật', () => {
    const { input, output } = splitAttributes({ model: 'gpt-4o-mini', messages: 2, finish_reason: 'stop', error_type: 'X', provider_error_code: 'y' });
    expect(input).toEqual({ model: 'gpt-4o-mini', messages: 2 });
    expect(output).toEqual({ finish_reason: 'stop' });
    expect([formatAttr(['a', 'b']), formatAttr([]), formatAttr(true), formatAttr(null)]).toEqual(['a, b', '—', 'có', '—']);
  });

  it('trace rỗng không lỗi', () => {
    expect(buildTraceGraph({ spans: [] }).nodes).toEqual([]);
  });
});
