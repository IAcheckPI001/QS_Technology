// Sơ đồ các bước của một lượt (mock 4e, M4e), vẽ bằng @xyflow/react từ kết quả buildTraceGraph.
// Máy tính: kéo nền để di chuyển khung, kéo bước để đổi chỗ (vị trí tạm, "Sắp xếp lại" trả bố cục chuẩn),
// thu phóng. Điện thoại: sơ đồ dọc cố định, chỉ bấm để xem chi tiết (không chiếm thao tác cuộn trang).
// File này được tải lười từ TracePage để thư viện vẽ sơ đồ không nằm trong bundle chính.

import { memo, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  BaseEdge,
  EdgeLabelRenderer,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  ReactFlowProvider,
  getBezierPath,
  useNodesState,
  useReactFlow,
  useViewport,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { AlertCircle, Check, Maximize, Minus, Plus, RotateCcw, Square } from 'lucide-react';
import { S } from '../../strings.vi.js';
import { formatDurationShort } from '../../utils/format.js';
import { kindClass, kindIcon } from './stepKinds.js';
import styles from './traceGraph.module.css';

// done: chỉ ở chế độ live (Quản lý luồng), cạnh đã có dữ liệu đi qua tô xanh như mock 8.
const TONE_COLOR = { grey: '#8a919c', danger: '#b42318', light: '#c3c8d0', running: '#c77700', done: '#2e9e62' };
const HANDLES = [
  ['l', 'target', Position.Left],
  ['ls', 'source', Position.Left],
  ['r', 'source', Position.Right],
  ['t', 'target', Position.Top],
  ['ts', 'source', Position.Top],
  ['b', 'source', Position.Bottom],
];
const DEFAULT_ZOOM = 0.8;

/** Một bước trên sơ đồ. Màu, viền, tag theo mock 4e; dữ liệu là node của buildTraceGraph. */
/** Trạng thái hiển thị ở chế độ live: chờ, đang chạy, xong, lỗi, đã dừng (mock 8). */
function liveState(node) {
  if (node.ghost) return 'pending';
  const status = node.span.status;
  if (status === 'unfinished') return 'pending'; // nút gốc trước khi gửi câu hỏi
  if (status === 'running') return 'running';
  if (status === 'cancelled') return 'stopped';
  return node.failed ? 'bad' : 'ok';
}

const StepNode = memo(function StepNode({ data }) {
  const { node, selected, dim, live, now } = data;
  const Icon = kindIcon(node.kind);
  const classes = [styles.node, styles[`v_${node.variant}`]];
  const state = live ? liveState(node) : null;
  if (node.ghost) classes.push(styles.ghost);
  else if (node.failed) classes.push(styles.failed);
  else if (node.span?.status === 'deduplicated') classes.push(styles.dedup);
  if (live) classes.push(styles[`live_${state}`]);
  if (live && node.appear) classes.push(styles.appear);
  if (selected) classes.push(styles.selected);
  if (dim) classes.push(styles.dim);
  const tone = node.ghost ? 'ghost' : node.warn ? 'warn' : node.failed ? 'danger' : node.span?.status === 'deduplicated' ? 'neutral' : 'ok';
  let meta;
  if (node.ghost || state === 'pending') meta = live ? S.flows.pending : S.trace.graph.notRun;
  else if (state === 'running') meta = `${formatDurationShort(Math.max(0, (now ?? 0) - node.span.start_ms))} · ${node.statusLabel}`;
  else meta = `${formatDurationShort(node.span.duration_ms)} · ${node.statusLabel}`;
  return (
    <div className={classes.join(' ')} style={{ width: node.w, height: node.h }}>
      {HANDLES.map(([id, type, position]) => (
        <Handle key={id} id={id} type={type} position={position} isConnectable={false} className={styles.handle} />
      ))}
      <span className={`${styles.icon} ${node.ghost ? styles.iconGhost : kindClass(node.kind)}`} aria-hidden="true"><Icon size={18} /></span>
      <span className={styles.text}>
        <span className={styles.label}>{node.label}</span>
        <span className={`ws-mono ${styles.meta}`}>{meta}</span>
      </span>
      {!live && !node.ghost && <span className={`${styles.dot} ${styles[`dot_${tone}`]}`} aria-hidden="true" />}
      {live && state !== 'pending' && (
        <span className={`${styles.stat} ${styles[`stat_${state}`]}`} aria-hidden="true">
          {state === 'running' && <span className={styles.spinner} />}
          {state === 'ok' && <Check size={12} strokeWidth={3.5} />}
          {state === 'bad' && <span className={styles.bang}>!</span>}
          {state === 'stopped' && <Square size={9} fill="currentColor" />}
        </span>
      )}
      {node.tag && <span className={`${styles.tag} ${styles[`tag_${node.tag.tone}`]}`}>{node.tag.text}</span>}
      {node.hidden.length > 0 && <span className={styles.more}>{S.trace.graph.more(node.hidden.length)}</span>}
    </div>
  );
});

function BandNode({ data }) {
  return (
    <div className={styles.band} style={{ width: data.band.w, height: data.band.h }}>
      <span className={styles.bandLabel}>{data.band.label}</span>
    </div>
  );
}

/** Cạnh: đường cong bezier bám theo vị trí bước; đường vòng qua bước chưa chạy vẽ gấp khúc. */
function FlowEdge({ id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, data, markerEnd, style }) {
  if (data?.kind === 'bypass') {
    let path;
    let label = null;
    if (sourcePosition === Position.Left) {
      const gutter = Math.min(sourceX, targetX) - 18;
      path = `M${sourceX} ${sourceY} L${gutter} ${sourceY} L${gutter} ${targetY} L${targetX} ${targetY}`;
    } else {
      const y = Math.min(sourceY, targetY) - 36;
      path = `M${sourceX} ${sourceY} L${sourceX} ${y} L${targetX} ${y} L${targetX} ${targetY}`;
      label = { x: sourceX + 16, y: y - 20 };
    }
    return (
      <>
        <BaseEdge id={id} path={path} markerEnd={markerEnd} style={style} />
        {label && data.label && (
          <EdgeLabelRenderer>
            <span className={styles.edgeLabel} style={{ transform: `translate(${label.x}px, ${label.y}px)`, color: style?.stroke }}>{data.label}</span>
          </EdgeLabelRenderer>
        )}
      </>
    );
  }
  const [path] = getBezierPath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition, curvature: 0.4 });
  if (!data?.running) return <BaseEdge id={id} path={path} markerEnd={markerEnd} style={style} />;
  // Dữ liệu đang chảy vào bước đang chạy: nét đứt cam chạy + một chấm cam đi dọc cạnh khi bước vừa bắt đầu (mock 8).
  return (
    <>
      <BaseEdge id={id} path={path} markerEnd={markerEnd} style={style} className={styles.edgeRunning} />
      <circle r="5" className={styles.packet}>
        <animateMotion dur="0.5s" repeatCount="1" fill="freeze" path={path} />
      </circle>
    </>
  );
}

const NODE_TYPES = { step: StepNode, band: BandNode };
const EDGE_TYPES = { flow: FlowEdge };

function relevant(node) {
  return node.failed || node.warn || Boolean(node.tag);
}

function toFlowNodes(graph, selectedId, onlyErrors, live, now) {
  const bands = graph.bands.map((band) => ({
    id: band.id, type: 'band', position: { x: band.x, y: band.y }, data: { band },
    draggable: false, selectable: false, focusable: false, zIndex: -1,
  }));
  const steps = graph.nodes.map((node) => ({
    id: node.id,
    type: 'step',
    position: { x: node.x, y: node.y },
    data: { node, selected: node.id === selectedId, dim: onlyErrors && !relevant(node), live, now },
    ariaLabel: `${node.label}, ${node.ghost ? S.trace.graph.notRun : `${node.statusLabel}, ${formatDurationShort(node.span.duration_ms)}`}`,
    width: node.w,
    height: node.h,
  }));
  return [...bands, ...steps];
}

function toFlowEdges(graph, onlyErrors, live) {
  const byId = new Map(graph.nodes.map((node) => [node.id, node]));
  return graph.edges.map((edge) => {
    const tone = live && edge.tone === 'grey' ? 'done' : edge.tone;
    const color = TONE_COLOR[tone] || TONE_COLOR.grey;
    const keep = !onlyErrors || relevant(byId.get(edge.target) || {});
    return {
      id: edge.id,
      type: 'flow',
      source: edge.source,
      target: edge.target,
      sourceHandle: edge.sourceHandle,
      targetHandle: edge.targetHandle,
      data: { kind: edge.kind, label: edge.label, running: tone === 'running' },
      markerEnd: { type: MarkerType.ArrowClosed, color, width: 14, height: 14 },
      style: {
        stroke: color,
        strokeWidth: tone === 'running' ? 2.5 : 2,
        strokeDasharray: tone === 'running' ? '7 5' : edge.dashed ? '6 5' : undefined,
        opacity: keep ? 1 : 0.3,
      },
      focusable: false,
      selectable: false,
    };
  });
}

function GraphCanvas({ graph, selectedId, onSelect, onlyErrors, compact, onMovedChange, resetRef, live = false, now, resetKey }) {
  const initial = useMemo(() => toFlowNodes(graph, selectedId, onlyErrors, live, now), [graph, selectedId, onlyErrors, live, now]);
  const [nodes, setNodes, onNodesChange] = useNodesState(initial);
  // Vị trí người dùng đã kéo: giữ khi đổi bước chọn, lọc, hay khi lượt đang chạy thêm bước; bỏ khi sang trace/lượt khác.
  const offsets = useRef(new Map());
  const dragged = useRef(false);

  useEffect(() => {
    setNodes(initial.map((item) => (offsets.current.has(item.id) ? { ...item, position: offsets.current.get(item.id) } : item)));
  }, [initial, setNodes]);
  useEffect(() => {
    offsets.current = new Map();
    onMovedChange(false);
  }, [resetKey, onMovedChange]);

  resetRef.current = () => {
    offsets.current = new Map();
    setNodes(initial);
    onMovedChange(false);
  };

  const edges = useMemo(() => toFlowEdges(graph, onlyErrors, live), [graph, onlyErrors, live]);
  const select = useCallback((id) => {
    if (!id || id.startsWith('band:')) return;
    onSelect(id);
  }, [onSelect]);

  return (
    <ReactFlow
      nodes={nodes}
      edges={edges}
      nodeTypes={NODE_TYPES}
      edgeTypes={EDGE_TYPES}
      onNodesChange={onNodesChange}
      onNodeDragStart={() => { dragged.current = false; }}
      onNodeDrag={() => { dragged.current = true; }}
      onNodeDragStop={(_, node) => {
        if (!dragged.current) return;
        offsets.current.set(node.id, node.position);
        onMovedChange(true);
        // Bỏ cú click sinh ra ngay sau khi thả (nếu có), rồi trả lại bình thường.
        setTimeout(() => { dragged.current = false; }, 0);
      }}
      onNodeClick={(_, node) => {
        if (dragged.current) { dragged.current = false; return; }
        select(node.id);
      }}
      onSelectionChange={({ nodes: chosen }) => { if (chosen.length === 1) select(chosen[0].id); }}
      defaultViewport={{ x: 0, y: 0, zoom: compact ? 1 : DEFAULT_ZOOM }}
      minZoom={0.3}
      maxZoom={1.5}
      nodesDraggable={!compact}
      nodesConnectable={false}
      elementsSelectable
      panOnDrag={!compact}
      panOnScroll={false}
      zoomOnScroll={false}
      zoomOnPinch={!compact}
      zoomOnDoubleClick={false}
      preventScrolling={false}
      // Giữ dòng ghi công của React Flow (chỉ được ẩn khi có gói Pro).
      attributionPosition="bottom-right"
      className={styles.flow}
    />
  );
}

function ZoomControls({ onFit }) {
  const { zoomIn, zoomOut } = useReactFlow();
  const { zoom } = useViewport();
  return (
    <>
      <button type="button" className={styles.tb} onClick={() => zoomOut({ duration: 150 })} aria-label={S.trace.graph.zoomOut}><Minus size={16} aria-hidden="true" /></button>
      <span className={`ws-mono ${styles.zoomText}`}>{Math.round(zoom * 100)}%</span>
      <button type="button" className={styles.tb} onClick={() => zoomIn({ duration: 150 })} aria-label={S.trace.graph.zoomIn}><Plus size={16} aria-hidden="true" /></button>
      <button type="button" className={styles.tb} onClick={onFit}><Maximize size={16} aria-hidden="true" />{S.trace.graph.fit}</button>
    </>
  );
}

function GraphCard(props) {
  const { graph, compact, onlyErrors, onToggleErrors, showInfra, onToggleInfra, onRootError, title, hint, extraTools, progress, follow, followId } = props;
  const [moved, setMoved] = useState(false);
  const resetRef = useRef(() => {});
  const { fitView, setCenter, getZoom } = useReactFlow();
  const onMovedChange = useCallback((value) => setMoved(value), []);

  // Theo bước đang chạy (Quản lý luồng): đưa bước đó vào giữa khung mỗi khi bước chạy đổi;
  // lượt kết thúc (hết bước chạy) thì vừa khung để thấy cả sơ đồ.
  const followed = useRef(null);
  useEffect(() => {
    if (!follow || compact) return;
    if (!followId) {
      if (followed.current) fitView({ padding: 0.06, duration: 300 });
      followed.current = null;
      return;
    }
    followed.current = followId;
    const node = graph.nodes.find((item) => item.id === followId);
    if (node) setCenter(node.x + node.w / 2, node.y + node.h / 2, { zoom: getZoom(), duration: 300 });
  }, [follow, followId, compact, graph, setCenter, getZoom, fitView]);

  return (
    <section className={styles.card} aria-label={title || S.trace.graph.title}>
      <div className={styles.head}>
        <div className={styles.headText}>
          <h2 className={styles.h2}>{title || S.trace.graph.title}</h2>
          {progress && <span className={`ws-mono ${styles.progressText}`}>{progress.text}</span>}
          <span className={styles.hint}>{hint || (compact ? S.trace.graph.hintCompact : S.trace.graph.hint)}</span>
        </div>
        <div className={styles.tools}>
          {graph.rootErrorIds.length > 0 && !compact && onRootError && (
            <button type="button" className={`${styles.tb} ${styles.tbDanger}`} onClick={onRootError}><AlertCircle size={16} aria-hidden="true" />{S.trace.graph.toRootError}</button>
          )}
          {extraTools}
          {onToggleErrors && <label className={styles.chk}><input type="checkbox" checked={onlyErrors} onChange={onToggleErrors} />{S.trace.onlyErrors}</label>}
          {!compact && onToggleInfra && (
            <label className={styles.chk} title={S.trace.graph.showInfraTitle}><input type="checkbox" checked={showInfra} onChange={onToggleInfra} />{S.trace.graph.showInfra}</label>
          )}
          {!compact && moved && (
            <button type="button" className={styles.tb} onClick={() => resetRef.current()}><RotateCcw size={16} aria-hidden="true" />{S.trace.graph.reset}</button>
          )}
          {!compact && <span className={styles.divider} aria-hidden="true" />}
          {!compact && <ZoomControls onFit={() => fitView({ padding: 0.06, duration: 200 })} />}
        </div>
      </div>
      {progress && (
        <div className={styles.progress} role="progressbar" aria-label={progress.label} aria-valuemin={0} aria-valuemax={progress.max} aria-valuenow={progress.now}>
          <span className={styles[`progress_${progress.tone}`]} style={{ width: `${Math.round((progress.now / Math.max(progress.max, 1)) * 100)}%` }} />
        </div>
      )}
      <div className={`${styles.viewport} ${compact ? styles.viewportCompact : ''} ${props.viewportClass || ''}`} style={compact ? { height: graph.height } : undefined}>
        <GraphCanvas {...props} onMovedChange={onMovedChange} resetRef={resetRef} />
      </div>
      {!compact && !props.hideLegend && (
        <div className={styles.legend}>
          {Object.entries(S.trace.graph.legend).map(([key, label]) => (
            <span key={key} className={styles.legendItem}><span className={`${styles.swatch} ${styles[`sw_${key}`]}`} aria-hidden="true" />{label}</span>
          ))}
        </div>
      )}
    </section>
  );
}

export default function TraceGraph(props) {
  return (
    <ReactFlowProvider>
      <GraphCard {...props} />
    </ReactFlowProvider>
  );
}
