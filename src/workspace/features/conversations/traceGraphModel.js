// Dựng sơ đồ node từ trace (cây span, chỉ metadata) cho màn Diễn biến dạng sơ đồ (mock 4e, M4e).
// Hàm thuần, không phụ thuộc React hay @xyflow/react: trả về node, cạnh, khung (band) với toạ độ px.
//
// - Dòng chính: span con trực tiếp của gốc, xếp theo thời gian; bước xử lý phiên ẩn mặc định.
// - Bước chưa chạy: bước chuẩn của quy trình (FLOW_STEPS) không có trong trace → node "Chưa chạy".
// - Bước con: con trực tiếp của bước chính, nằm dưới (máy tính) hoặc bên phải (điện thoại).
// - Trợ lý CRM (agent.run): các vòng gọi AI xếp theo `step`, công cụ nằm dưới vòng đã gọi nó, trong một khung.
// - Bước sâu hơn không vẽ: đếm vào "+N bước con" và liệt kê ở chi tiết bước.

import { S } from '../../strings.vi.js';
import { channelLabel } from './status.js';
import { isFailed, orderSpans, rootErrorSpans, spanLabel, spanResultLabel } from './traceModel.js';

/** Bước xử lý phiên (chat-platform): ẩn mặc định, bật bằng ô "Bước xử lý phiên". */
export const INFRA_SPANS = new Set(['session.resolve', 'session.lease_acquire', 'session.lease_release']);

/**
 * Bước chuẩn của từng quy trình (thuộc tính `flow` của span gốc, đặt ở chat_service.py).
 * Mảng con = một trong các bước (vd. soạn câu trả lời hoặc trả lời cố định).
 */
export const FLOW_STEPS = {
  pipeline: ['stage.security', 'stage.context_load', 'stage.prune', 'stage.clarification', 'stage.analysis', 'stage.execution', ['stage.compose', 'stage.direct'], 'history.write'],
  agent: ['stage.security', 'stage.context_load', 'stage.prune', 'agent.run', 'history.write'],
  blocked: ['stage.security', 'history.write'],
  human_agent_mode: ['stage.security', 'stage.context_load', 'stage.prune', 'history.write'],
};
// Chưa biết quy trình (lỗi trước khi chọn quy trình): chỉ các bước chung chắc chắn có.
const COMMON_STEPS = ['stage.security', 'stage.context_load', 'stage.prune'];

// Thuộc tính là tham số gửi vào bước; còn lại là kết quả bước ghi lại. TECH_ONLY chỉ hiện ở "Thông tin kỹ thuật".
// Hình dạng truy vấn CRM (tools/crm_query.py query_shape) là tham số AI gửi vào công cụ.
const IN_KEYS = new Set(['model', 'api', 'prompt_version', 'intent_desc_version', 'reasoning_effort', 'messages', 'step', 'tool_choice', 'attempt', 'timeout_s', 'dataset', 'table', 'tables', 'mode', 'queries',
  'credential_source', 'task_id', 'target', 'inputs', 'ids', 'lookups', 'date_from', 'date_to',
  'select', 'dimensions', 'metrics', 'filters', 'filter_value_counts', 'date_field', 'date_preset', 'include_inactive', 'limit', 'offset']);
const TECH_ONLY = new Set(['error_type', 'http_status', 'provider_error_code', 'tool_call_id', 'policy_version']);

export const SIZES = {
  wide: { mainW: 176, mainH: 76, subW: 160, subH: 64, step: 224, gap: 48, x0: 40, y0: 72, subGap: 16 },
  // Điện thoại (≤ 720px, khung ~343px): cột chính bên trái, bước con bên phải.
  compact: { mainW: 172, mainH: 64, subW: 112, subH: 64, row: 84, x0: 32, subX: 220, loopX: 44, loopW: 160 },
};

function stepIds(flow) {
  return FLOW_STEPS[flow] || COMMON_STEPS;
}

function matchesStep(step, name) {
  return Array.isArray(step) ? step.includes(name) : step === name;
}

/** Tách thuộc tính thành đầu vào / đầu ra / kỹ thuật (tên khoá theo backend). */
export function splitAttributes(attributes = {}) {
  const input = {};
  const output = {};
  for (const [key, value] of Object.entries(attributes)) {
    if (TECH_ONLY.has(key)) continue;
    (IN_KEYS.has(key) ? input : output)[key] = value;
  }
  return { input, output };
}

export function attrLabel(key) {
  return S.trace.attr[key] || key;
}

export function formatAttr(value) {
  if (Array.isArray(value)) return value.length ? value.join(', ') : '—';
  if (value === true) return S.trace.yes;
  if (value === false) return S.trace.no;
  if (value === null || value === undefined || value === '') return '—';
  return String(value);
}

/**
 * Sơ đồ của một trace.
 * options.showInfra: hiện bước xử lý phiên; options.layout: 'wide' (máy tính) | 'compact' (điện thoại).
 * Trả về { nodes, edges, bands, width, height, focusId, rootErrorIds }.
 */
export function buildTraceGraph(trace, { showInfra = false, layout = 'wide' } = {}) {
  const spans = trace?.spans || [];
  const rows = orderSpans(spans);
  const byId = new Map(spans.map((span) => [span.span_id, span]));
  const kidsOf = new Map();
  for (const span of spans) {
    if (!span.parent_id || !byId.has(span.parent_id)) continue;
    if (!kidsOf.has(span.parent_id)) kidsOf.set(span.parent_id, []);
    kidsOf.get(span.parent_id).push(span);
  }
  for (const list of kidsOf.values()) list.sort((a, b) => (a.start_ms ?? 0) - (b.start_ms ?? 0));
  const kids = (id) => kidsOf.get(id) || [];

  const root = rows[0]?.span || null;
  if (!root) return { nodes: [], edges: [], bands: [], width: 0, height: 0, focusId: null, rootErrorIds: [] };
  const flow = root.attributes?.flow;
  const rootErrors = new Set(rootErrorSpans(rows).map((span) => span.span_id));

  // Dòng chính: gốc + con trực tiếp của gốc (bỏ bước phiên khi ẩn) + bước chuẩn chưa chạy.
  const direct = kids(root.span_id).filter((span) => showInfra || !INFRA_SPANS.has(span.name));
  const chain = [root.span_id, ...direct.map((span) => span.span_id)];
  const ghosts = new Map();
  const steps = stepIds(flow);
  steps.forEach((step, index) => {
    if (kids(root.span_id).some((span) => matchesStep(step, span.name))) return;
    const name = Array.isArray(step) ? step[0] : step;
    const id = `ghost:${name}`;
    ghosts.set(id, { id, name });
    // Chèn sau bước chuẩn gần nhất phía trước đã có trên dòng chính (hoặc sau gốc).
    let at = 0;
    for (let i = chain.length - 1; i > 0; i -= 1) {
      const candidate = chain[i];
      const name2 = candidate.startsWith('ghost:') ? ghosts.get(candidate).name : byId.get(candidate).name;
      const position = steps.findIndex((s) => matchesStep(s, name2));
      if (position !== -1 && position < index) { at = i; break; }
    }
    chain.splice(at + 1, 0, id);
  });

  const isGhost = (id) => id.startsWith('ghost:');
  const geometry = layout === 'compact' ? layoutCompact : layoutWide;
  const placed = geometry({ chain, byId, kids, isGhost });

  // Node: nhãn, trạng thái, tag lỗi, bước con không vẽ.
  const visible = new Set(placed.positions.keys());
  const hiddenDesc = (id, depth = 0) => kids(id).flatMap((kid) => (visible.has(kid.span_id) ? [] : [{ span: kid, depth }, ...hiddenDesc(kid.span_id, depth + 1)]));
  const toolWarning = trace.outcome === 'ok' && (trace.summary?.failed_tool_calls > 0 || (root.attributes?.tool_errors || []).length > 0);

  const nodes = [...placed.positions.entries()].map(([id, box]) => {
    if (isGhost(id)) {
      const name = ghosts.get(id).name;
      return { id, ghost: true, span: null, name, kind: 'stage', label: S.trace.spans[name] || name, variant: box.variant, ...box, hidden: [], tag: null, failed: false };
    }
    const span = byId.get(id);
    const hidden = hiddenDesc(id);
    const failed = isFailed(span.status);
    let tag = null;
    if (rootErrors.has(id)) tag = { text: S.trace.graph.rootError, tone: 'danger' };
    else if (hidden.some((item) => rootErrors.has(item.span.span_id))) tag = { text: S.trace.graph.rootErrorInside, tone: 'dangerSoft' };
    else if (!failed && span.kind === 'internal') {
      const failedKids = kids(id).filter((kid) => isFailed(kid.status)).length;
      if (failedKids) tag = { text: S.trace.graph.failedKids(failedKids), tone: 'warning' };
    }
    return {
      id,
      ghost: false,
      span,
      name: span.name,
      kind: span.kind,
      label: id === root.span_id ? S.trace.graph.trigger(trace.channel ? channelLabel(trace.channel) : '') : graphLabel(span),
      statusLabel: spanResultLabel(span),
      variant: box.variant,
      ...box,
      hidden,
      tag,
      failed,
      warn: id === root.span_id && toolWarning,
    };
  });

  // Cạnh: vào bước lỗi = đỏ; vào/ra bước chưa chạy = đứt nhạt; còn lại xám.
  const tone = (targetId, sourceId) => {
    if (isGhost(targetId) || (sourceId && isGhost(sourceId))) return 'light';
    const status = byId.get(targetId).status;
    if (status === 'running') return 'running'; // sơ đồ thời gian thực: dữ liệu đang chảy vào bước này
    return isFailed(status) ? 'danger' : 'grey';
  };
  const edges = placed.links.map((link) => ({
    id: `${link.kind}:${link.source}->${link.target}`,
    ...link,
    tone: link.tone || tone(link.target, link.source),
    dashed: link.dashed ?? (isGhost(link.target) || isGhost(link.source)),
  }));

  // Đường vòng qua các bước chưa chạy (vd. lỗi ở phân tích → vẫn lưu lịch sử).
  for (let i = 1; i < chain.length; i += 1) {
    if (!isGhost(chain[i]) || isGhost(chain[i - 1])) continue;
    let j = i;
    while (j < chain.length && isGhost(chain[j])) j += 1;
    if (j >= chain.length) break;
    const from = chain[i - 1];
    const failed = isFailed(byId.get(from).status);
    edges.push({
      id: `bypass:${from}->${chain[j]}`, kind: 'bypass', source: from, target: chain[j],
      // Máy tính: vòng phía trên dòng chính; điện thoại: vòng bên trái cột chính.
      sourceHandle: layout === 'compact' ? 'ls' : 'ts', targetHandle: layout === 'compact' ? 'l' : 't',
      tone: failed ? 'danger' : 'grey', dashed: false, label: failed ? S.trace.graph.bypassError : S.trace.graph.bypassSkip,
    });
  }

  const describedFocus = rootErrors.size ? rows.find((row) => rootErrors.has(row.span.span_id))?.span : null;
  const nearestVisible = (span) => {
    let current = span;
    while (current && !visible.has(current.span_id)) current = byId.get(current.parent_id);
    return current?.span_id || root.span_id;
  };
  return {
    nodes,
    edges,
    bands: placed.bands,
    width: placed.width,
    height: placed.height,
    focusId: describedFocus ? nearestVisible(describedFocus) : root.span_id,
    rootErrorIds: [...rootErrors],
    nearestVisible: (spanId) => nearestVisible(byId.get(spanId)),
  };
}

/** Nhãn trên sơ đồ: vòng của trợ lý dùng nhãn ngắn; vòng cuối (AI dừng, không gọi công cụ) là vòng viết câu trả lời. */
function graphLabel(span) {
  if (span.name !== 'llm.chat_tools' || !span.attributes?.step) return spanLabel(span);
  const attrs = span.attributes;
  const answered = attrs.finish_reason === 'stop' || (Array.isArray(attrs.tool_calls) && attrs.tool_calls.length === 0 && attrs.finish_reason);
  return answered ? S.trace.graph.roundAnswer(attrs.step) : S.trace.graph.round(attrs.step);
}

/** Vòng của trợ lý: vòng gọi AI (llm.chat_tools) theo `step`; công cụ thuộc vòng ghi trong `step` hoặc vòng gần nhất trước nó. */
function agentRounds(agentKids) {
  const llms = agentKids.filter((span) => span.name === 'llm.chat_tools');
  const tools = agentKids.filter((span) => span.name.startsWith('tool.'));
  const rounds = llms.map((llm, index) => ({ step: Number(llm.attributes?.step) || index + 1, llm, tools: [] }));
  for (const tool of tools) {
    const step = Number(tool.attributes?.step);
    let round = Number.isFinite(step) && step > 0 ? rounds.find((r) => r.step === step) : null;
    if (!round) round = [...rounds].reverse().find((r) => (r.llm.start_ms ?? 0) <= (tool.start_ms ?? 0)) || rounds[0];
    if (round) round.tools.push(tool);
  }
  return rounds;
}

function layoutWide({ chain, byId, kids, isGhost }) {
  const z = SIZES.wide;
  const positions = new Map();
  const links = [];
  const bands = [];
  let x = z.x0;
  let rowBelowFree = 0; // mép phải vùng bên dưới dòng chính đã dùng (bước con, khung vòng)
  const subY = z.y0 + z.mainH + 64;

  chain.forEach((id, index) => {
    const span = isGhost(id) ? null : byId.get(id);
    const children = span && index > 0 ? kids(id) : [];
    const isAgent = span?.name === 'agent.run';
    if (children.length && !isAgent) x = Math.max(x, rowBelowFree);
    positions.set(id, { x, y: z.y0, w: z.mainW, h: z.mainH, variant: index === 0 ? 'trigger' : 'main' });
    if (index > 0) links.push({ kind: 'chain', source: chain[index - 1], target: id, sourceHandle: 'r', targetHandle: 'l' });

    if (isAgent) {
      const rounds = agentRounds(children);
      if (rounds.length) {
        const bandX = Math.max(x, rowBelowFree);
        const maxTools = Math.max(1, ...rounds.map((r) => r.tools.length));
        const llmY = subY + 48;
        const toolY = llmY + z.subH + 56;
        rounds.forEach((round, i) => {
          const rx = bandX + 24 + i * 200;
          positions.set(round.llm.span_id, { x: rx, y: llmY, w: z.subW, h: z.subH, variant: 'sub' });
          if (i > 0) links.push({ kind: 'chain', source: rounds[i - 1].llm.span_id, target: round.llm.span_id, sourceHandle: 'r', targetHandle: 'l' });
          round.tools.forEach((tool, j) => {
            positions.set(tool.span_id, { x: rx, y: toolY + j * (z.subH + 20), w: z.subW, h: z.subH, variant: 'sub' });
            const above = j === 0 ? round.llm.span_id : round.tools[j - 1].span_id;
            links.push({ kind: 'down', source: above, target: tool.span_id, sourceHandle: 'b', targetHandle: 't', dashed: tool.status === 'deduplicated' ? true : undefined });
          });
        });
        links.push({ kind: 'down', source: id, target: rounds[0].llm.span_id, sourceHandle: 'b', targetHandle: 't', dashed: true, tone: 'grey' });
        const width = rounds.length * 200 + 8;
        const height = 48 + z.subH + 56 + maxTools * (z.subH + 20) - 20 + 28;
        bands.push({ id: `band:${id}`, x: bandX, y: subY, w: width, h: height, label: S.trace.graph.agentBand(rounds.length) });
        rowBelowFree = bandX + width + z.gap;
      }
    } else if (children.length) {
      children.forEach((kid, i) => {
        positions.set(kid.span_id, { x: x + i * (z.subW + z.subGap), y: subY, w: z.subW, h: z.subH, variant: 'sub' });
        links.push({ kind: 'down', source: id, target: kid.span_id, sourceHandle: 'b', targetHandle: 't' });
      });
      rowBelowFree = x + children.length * (z.subW + z.subGap) - z.subGap + z.gap;
    }
    x += z.step;
  });

  return finish(positions, links, bands);
}

function layoutCompact({ chain, byId, kids, isGhost }) {
  const z = SIZES.compact;
  const positions = new Map();
  const links = [];
  const bands = [];
  let y = 12;
  let previous = null;

  chain.forEach((id, index) => {
    const span = isGhost(id) ? null : byId.get(id);
    const children = span && index > 0 ? kids(id) : [];
    positions.set(id, { x: z.x0, y, w: z.mainW, h: z.mainH, variant: index === 0 ? 'trigger' : 'main' });
    if (previous) links.push({ kind: 'chain', source: previous, target: id, sourceHandle: 'b', targetHandle: 't' });
    previous = id;
    let rowsUsed = 1;

    if (span?.name === 'agent.run') {
      const rounds = agentRounds(children);
      if (rounds.length) {
        const top = y + z.row;
        let ry = top + 6;
        rounds.forEach((round, i) => {
          positions.set(round.llm.span_id, { x: z.loopX, y: ry, w: z.loopW, h: z.mainH, variant: 'sub' });
          links.push({ kind: 'chain', source: i === 0 ? id : rounds[i - 1].llm.span_id, target: round.llm.span_id, sourceHandle: 'b', targetHandle: 't', dashed: i === 0 ? true : undefined, tone: i === 0 ? 'grey' : undefined });
          round.tools.forEach((tool, j) => {
            positions.set(tool.span_id, { x: z.subX, y: ry + j * z.row, w: z.subW, h: z.subH, variant: 'sub' });
            links.push({ kind: 'side', source: j === 0 ? round.llm.span_id : round.tools[j - 1].span_id, target: tool.span_id, sourceHandle: j === 0 ? 'r' : 'b', targetHandle: j === 0 ? 'l' : 't' });
          });
          ry += Math.max(1, round.tools.length) * z.row;
        });
        bands.push({ id: `band:${id}`, x: 16, y: top - 6, w: 334, h: ry - top + 6, label: S.trace.graph.agentBand(rounds.length) });
        previous = rounds[rounds.length - 1].llm.span_id;
        rowsUsed = 1 + (ry - top) / z.row + 0.3;
      }
    } else if (children.length) {
      children.forEach((kid, i) => {
        positions.set(kid.span_id, { x: z.subX, y: y + i * z.row, w: z.subW, h: z.subH, variant: 'sub' });
        links.push({ kind: 'side', source: i === 0 ? id : children[i - 1].span_id, target: kid.span_id, sourceHandle: i === 0 ? 'r' : 'b', targetHandle: i === 0 ? 'l' : 't' });
      });
      rowsUsed = children.length;
    }
    y += Math.round(rowsUsed * z.row);
  });

  return finish(positions, links, bands);
}

function finish(positions, links, bands) {
  let width = 0;
  let height = 0;
  for (const box of positions.values()) {
    width = Math.max(width, box.x + box.w);
    height = Math.max(height, box.y + box.h);
  }
  for (const band of bands) {
    width = Math.max(width, band.x + band.w);
    height = Math.max(height, band.y + band.h);
  }
  return { positions, links, bands, width: width + 40, height: height + 40 };
}
