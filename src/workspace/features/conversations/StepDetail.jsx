// Chi tiết một bước trên sơ đồ (mock 4e): 3 cột như Node Details View của n8n — Đầu vào | Bước | Đầu ra,
// dữ liệu xem dạng Bảng hoặc JSON. Chỉ có metadata của trace (mã, số đếm, thời gian), không có nội dung.

import { Badge } from '../../components/ui.jsx';
import { S } from '../../strings.vi.js';
import { formatDurationShort } from '../../utils/format.js';
import { kindClass, kindIcon } from './stepKinds.js';
import { attrLabel, formatAttr, splitAttributes } from './traceGraphModel.js';
import { isFailed, spanErrorInfo, spanLabel, spanResultLabel, spanStatusTone } from './traceModel.js';
import styles from './traceGraph.module.css';

const DOT = { success: '#2e9e62', danger: '#b42318', neutral: '#aeb4be' };

/** Câu giải thích của bước: chưa chạy, lỗi công cụ, lỗi nhà cung cấp AI, lỗi lan từ bước con, cảnh báo. */
function explainStep(node, childrenOf) {
  if (node.ghost) return { tone: 'neutral', text: S.trace.graph.notRunExplain, who: '' };
  const span = node.span;
  if (node.warn) return { tone: 'warn', text: S.trace.graph.warnExplain, who: S.trace.graph.warnWho };
  if (!isFailed(span.status)) return null;
  const tool = spanErrorInfo(span);
  if (tool) return { tone: 'danger', text: tool.text, who: tool.who };
  const code = span.attributes?.provider_error_code;
  if (code) return { tone: 'danger', text: S.trace.provider[code] || S.trace.providerUnknown(code), who: '' };
  const failedChild = childrenOf(span.span_id).find((kid) => isFailed(kid.status));
  if (failedChild) return { tone: 'danger', text: S.trace.graph.propagated(spanLabel(failedChild)), who: '' };
  return { tone: 'danger', text: spanResultLabel(span), who: '' };
}

function Data({ values, format, emptyText }) {
  const keys = Object.keys(values);
  if (!keys.length) return <p className={styles.muted}>{emptyText}</p>;
  if (format === 'json') return <pre className={`ws-mono ${styles.json}`}>{JSON.stringify(values, null, 2)}</pre>;
  return (
    <dl className={styles.kv}>
      {keys.map((key) => (
        <div key={key}><dt>{attrLabel(key)}</dt><dd className="ws-mono">{formatAttr(values[key])}</dd></div>
      ))}
    </dl>
  );
}

export default function StepDetail({ node, childrenOf, format, onFormat, compact }) {
  if (!node) return <p className={styles.muted}>{S.trace.detailHint}</p>;
  const span = node.span;
  const { input, output } = span ? splitAttributes(span.attributes) : { input: {}, output: {} };
  const explain = explainStep(node, childrenOf);
  const tone = node.ghost ? 'neutral' : node.warn ? 'warning' : spanStatusTone(span.status);
  const status = node.ghost ? S.trace.graph.notRun : node.warn ? S.trace.graph.warnStatus : node.statusLabel;
  const failed = span && isFailed(span.status);
  const noData = node.ghost ? S.trace.graph.notRunData : null;
  const Icon = kindIcon(node.kind);
  const tech = span
    ? [['span', span.name], ['kind', span.kind], ['status', span.status], ['duration_ms', span.duration_ms ?? '—'], ...Object.entries(span.attributes || {})]
    : [['span', node.name], ['status', S.trace.graph.notRun]];

  return (
    <div className={compact ? undefined : styles.detail}>
      {!compact && (
        <div className={styles.detailHead}>
          <span className={`${styles.icon} ${node.ghost ? styles.iconGhost : kindClass(node.kind)}`} aria-hidden="true"><Icon size={18} /></span>
          <div className={styles.detailTitle}>
            <h2>{node.label}</h2>
            <span className={styles.detailSub}>{S.trace.graph.kind[node.kind] || node.kind} · <span className="ws-mono">{node.name}</span></span>
          </div>
          <div className={styles.detailMeta}>
            <Badge tone={tone}>{status}</Badge>
            <span className={styles.timing}>
              {span ? S.trace.graph.timing(formatDurationShort(span.start_ms), formatDurationShort(span.duration_ms)) : S.trace.graph.noTiming}
            </span>
            <div className={`${styles.seg} ${styles.segSm}`} role="group" aria-label={S.trace.graph.dataFormat}>
              <button type="button" aria-pressed={format === 'table'} onClick={() => onFormat('table')}>{S.trace.graph.table}</button>
              <button type="button" aria-pressed={format === 'json'} onClick={() => onFormat('json')}>{S.trace.graph.json}</button>
            </div>
          </div>
        </div>
      )}
      {compact && (
        <div className={styles.detailMeta} style={{ marginBottom: 12 }}>
          <Badge tone={tone}>{status}</Badge>
          <span className={styles.timing}>
            {span ? S.trace.graph.timing(formatDurationShort(span.start_ms), formatDurationShort(span.duration_ms)) : S.trace.graph.noTiming}
          </span>
        </div>
      )}

      <div className={styles.ndv}>
        <div className={styles.pane}>
          <div className={styles.paneHead}>
            <h3>{S.trace.graph.input}</h3>
            {Object.keys(input).length > 0 && <span className={styles.count}>{S.trace.graph.fields(Object.keys(input).length)}</span>}
          </div>
          <Data values={input} format={format} emptyText={noData || S.trace.graph.noInput} />
        </div>
        <div className={`${styles.pane} ${styles.paneMid}`}>
          <div className={styles.paneHead}><h3>{S.trace.graph.step}</h3></div>
          {explain ? (
            <div className={`${styles.explain} ${styles[`explain_${explain.tone}`]}`}>
              <span>{explain.text}</span>
              {explain.who && <span className={styles.who}>{explain.who}</span>}
            </div>
          ) : (
            <p className={styles.muted}>{S.trace.graph.okText}</p>
          )}
          {node.hidden.length > 0 && (
            <div>
              <h4 className={styles.secTitle}>{S.trace.graph.hiddenKids(node.hidden.length)}</h4>
              <ol className={styles.kids}>
                {node.hidden.map(({ span: kid, depth }) => (
                  <li key={kid.span_id} style={{ paddingLeft: depth * 16 }}>
                    <span className={styles.kidDot} style={{ background: DOT[spanStatusTone(kid.status)] }} aria-hidden="true" />
                    <span className={styles.kidLabel}>{spanLabel(kid)}</span>
                    <span className={`ws-mono ${styles.kidDur}`}>{formatDurationShort(kid.duration_ms)}</span>
                    <Badge tone={spanStatusTone(kid.status)}>{spanResultLabel(kid)}</Badge>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </div>
        <div className={styles.pane}>
          <div className={styles.paneHead}>
            <h3>{S.trace.graph.output}</h3>
            {Object.keys(output).length > 0 && <span className={styles.count}>{S.trace.graph.fields(Object.keys(output).length)}</span>}
          </div>
          <Data values={output} format={format} emptyText={noData || (failed ? S.trace.graph.noOutputFailed : S.trace.graph.noOutput)} />
        </div>
      </div>

      <details className={styles.tech}>
        <summary>{S.trace.detailTech}</summary>
        <dl className={`ws-mono ${styles.kv}`}>
          {tech.map(([key, value]) => (
            <div key={key}><dt>{key}</dt><dd>{formatAttr(value)}</dd></div>
          ))}
        </dl>
      </details>
      <p className={styles.privacy}>{S.trace.privacy}</p>
    </div>
  );
}
