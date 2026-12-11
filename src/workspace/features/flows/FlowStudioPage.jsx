// Quản lý luồng (mock 8, M8; D-016): gửi câu hỏi thử qua route /workspace/flow-tests/*, sơ đồ chạy theo event SSE
// `span`, khung chat thử và Nhật ký / Chi tiết bước. Lượt thử chạy đúng ChatbotService của chat thật và được ghi
// với origin='test'. Máy tính: sơ đồ trên, chat + nhật ký dưới. Điện thoại: tab Chat | Sơ đồ | Nhật ký, sheet chi tiết.

import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bot, ChevronLeft, ChevronRight, Globe, Plus, SendHorizontal, Square } from 'lucide-react';
import Markdown from '../../../components/Markdown.jsx';
import { flowTestsApi } from '../../api/flowTests.js';
import { useAuth } from '../../auth/useAuth.js';
import Modal from '../../components/Modal.jsx';
import { Card, SkeletonBlock } from '../../components/ui.jsx';
import { CRM_TEST_TOKEN, CRM_TEST_USER_ID } from '../../config.js';
import { PHONE_QUERY, useMediaQuery } from '../../hooks/useMediaQuery.js';
import { S } from '../../strings.vi.js';
import { formatDurationShort } from '../../utils/format.js';
import StepDetail from '../conversations/StepDetail.jsx';
import { buildTraceGraph } from '../conversations/traceGraphModel.js';
import { applySpan, currentStep, finishRun, FLOWS, initialRun, progressOf, runTrace, startRun } from './flowRunModel.js';
import styles from './flows.module.css';

const TraceGraph = lazy(() => import('../conversations/TraceGraph.jsx'));
const FLOW_ICON = { website: Globe, crm: Bot };
const LEVEL_CLASS = { info: styles.lvInfo, ok: styles.lvOk, warn: styles.lvWarn, error: styles.lvError };

function useRunClock(running) {
  const startedAt = useRef(0);
  const [now, setNow] = useState(0);
  const reset = useCallback(() => { startedAt.current = performance.now(); setNow(0); }, []);
  useEffect(() => {
    if (!running) return undefined;
    const timer = setInterval(() => setNow(performance.now() - startedAt.current), 100);
    return () => clearInterval(timer);
  }, [running]);
  return { now, reset, elapsed: () => performance.now() - startedAt.current };
}

export default function FlowStudioPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const compact = useMediaQuery(PHONE_QUERY);
  const [flowKey, setFlowKey] = useState('website');
  const [run, setRun] = useState(() => initialRun('website'));
  const [messages, setMessages] = useState([]);
  const [answer, setAnswer] = useState('');
  const [draft, setDraft] = useState('');
  const [sessionId, setSessionId] = useState(null);
  const [turns, setTurns] = useState(0);
  const [selected, setSelected] = useState(null);
  const [tab, setTab] = useState(compact ? 'chat' : 'log');
  const [onlyIssues, setOnlyIssues] = useState(false);
  const [follow, setFollow] = useState(true);
  const [format, setFormat] = useState('table');
  const [sheetOpen, setSheetOpen] = useState(false);
  const controller = useRef(null);
  const inputRef = useRef(null);
  const runKey = useRef(0);
  const running = run.status === 'running';
  const clock = useRunClock(running);
  const elapsed = running ? clock.now : run.endedAt ?? 0;

  useEffect(() => () => controller.current?.abort(), []);

  const trace = useMemo(() => runTrace(run, elapsed), [run, elapsed]);
  const graph = useMemo(() => {
    const built = buildTraceGraph(trace, { layout: compact ? 'compact' : 'wide' });
    // Bước con xuất hiện khi chạy (vòng của trợ lý, gọi AI, công cụ) trượt vào.
    built.nodes.forEach((node) => { node.appear = node.variant === 'sub'; });
    return built;
  }, [trace, compact]);
  const step = currentStep(run);
  const followId = step ? graph.nearestVisible(step.span_id) : null;
  const progress = run.status === 'idle' ? null : progressOf(graph, run.status);
  const node = graph.nodes.find((item) => item.id === selected) || null;
  const childrenOf = useCallback((id) => Object.values(run.spans).filter((span) => span.parent_id === id), [run.spans]);
  const logs = onlyIssues ? run.log.filter((entry) => entry.level === 'warn' || entry.level === 'error') : run.log;
  const flowName = S.flows[flowKey];

  const reset = (nextFlow = flowKey) => {
    controller.current?.abort();
    runKey.current += 1;
    setFlowKey(nextFlow);
    setRun(initialRun(nextFlow));
    setMessages([]);
    setAnswer('');
    setSessionId(null);
    setTurns(0);
    setSelected(null);
  };

  // choiceRef: bấm nút của event `choice` (D-017); input là nhãn đã bấm.
  const send = async (input, choiceRef) => {
    const question = (input ?? draft).trim() || S.flows.samples[flowKey][0];
    if (running) return;
    const { channel } = FLOWS[flowKey];
    const message = choiceRef ? { text: question, choice_ref: choiceRef } : { text: question };
    const body = channel === 'crm'
      ? { user_id: CRM_TEST_USER_ID, ...(CRM_TEST_TOKEN ? { crm_access_token: CRM_TEST_TOKEN } : {}), message }
      : { message };
    if (sessionId) body.session_id = sessionId;
    const abort = new AbortController();
    controller.current = abort;
    runKey.current += 1;
    const key = runKey.current;
    clock.reset();
    setRun(startRun(flowKey));
    setSelected(null);
    setDraft('');
    setAnswer('');
    setMessages((list) => [...list, { role: 'user', text: question }]);
    if (compact) setTab('chat');
    let text = '';
    let choice = null;
    let finished = false;
    const current = () => runKey.current === key;
    try {
      await flowTestsApi.stream(channel, body, {
        signal: abort.signal,
        tester: user?.email,
        onEvent: (name, data) => {
          if (!current()) return;
          if (name === 'span') setRun((value) => applySpan(value, data));
          else if (name === 'delta') { text += data.text || ''; setAnswer(text); }
          else if (name === 'choice' && Array.isArray(data?.options) && data.options.length) choice = data;
          else if (name === 'done') {
            finished = true;
            const at = clock.elapsed();
            setSessionId(data.session_id);
            setTurns((value) => value + 1);
            setRun((value) => finishRun(value, 'done', { at }));
            setMessages((list) => [...list, { role: 'bot', text, choice, meta: S.flows.doneMeta(formatDurationShort(at)), link: `/conversations/${data.session_id}/turns/${data.history_id}/trace` }]);
            setAnswer('');
          } else if (name === 'error') {
            finished = true;
            setRun((value) => finishRun(value, 'error', { at: clock.elapsed(), outcome: data.code }));
            setMessages((list) => [...list, { role: 'bot', text: text || S.flows.errorAnswer(data.code), meta: S.flows.errorMeta, error: true }]);
            setAnswer('');
          }
        },
      });
    } catch (error) {
      if (!current()) return;
      if (error.kind === 'aborted') return; // Dừng: đã xử lý ở stop()
      finished = true;
      const message = error.code === 'flow_test_busy' ? S.flows.busy : error.kind === 'not_found' && !error.code ? S.flows.notEnabled : S.flows.errorAnswer(error.code);
      setRun((value) => finishRun(value, 'error', { at: clock.elapsed(), outcome: error.code || 'error' }));
      setMessages((list) => [...list, { role: 'bot', text: message, meta: S.flows.errorMeta, error: true }]);
      setAnswer('');
    }
    if (!finished && current()) setRun((value) => finishRun(value, 'done', { at: clock.elapsed() }));
  };

  const stop = () => {
    const at = clock.elapsed();
    runKey.current += 1;
    controller.current?.abort();
    setRun((value) => finishRun(value, 'stopped', { at }));
    setMessages((list) => [...list, { role: 'bot', text: answer || S.flows.stoppedAnswer, meta: S.flows.stoppedMeta(formatDurationShort(at)), stopped: true }]);
    setAnswer('');
  };

  const select = (id) => {
    setSelected(id);
    if (compact) setSheetOpen(true);
    else setTab('detail');
  };

  const back = () => (window.history.length > 1 ? navigate(-1) : navigate('/conversations'));
  const runText = {
    idle: S.flows.run.idle,
    running: S.flows.run.running(formatDurationShort(elapsed)),
    done: S.flows.run.done(formatDurationShort(elapsed)),
    stopped: S.flows.run.stopped(formatDurationShort(elapsed)),
    error: S.flows.run.error,
  }[run.status];
  const nowText = running ? (step ? S.flows.nowRunning(graph.nodes.find((item) => item.id === followId)?.label || step.name) : S.flows.working(''))
    : run.status === 'done' ? S.flows.nowDone : run.status === 'stopped' ? S.flows.nowStopped : S.flows.nowError;

  const flowPicker = (
    <div className={styles.seg} role="group" aria-label={S.flows.flowLabel}>
      {Object.keys(FLOWS).map((key) => {
        const Icon = FLOW_ICON[key];
        return (
          <button key={key} type="button" aria-pressed={flowKey === key} disabled={running} onClick={() => flowKey !== key && reset(key)}>
            <Icon size={16} aria-hidden="true" />{S.flows[key]}
          </button>
        );
      })}
    </div>
  );
  const runBadge = <span className={`${styles.badge} ${styles[`run_${run.status}`]}`}><span className={styles.runDot} aria-hidden="true" />{runText}</span>;

  const graphView = (
    <Suspense fallback={<Card className={styles.pad}><SkeletonBlock lines={6} /></Card>}>
      <TraceGraph
        graph={graph}
        selectedId={compact && !sheetOpen ? null : selected}
        onSelect={select}
        compact={compact}
        live
        now={elapsed}
        resetKey={`${flowKey}:${runKey.current}:${compact}`}
        title={S.flows.graphTitle}
        hint={compact ? S.trace.graph.hintCompact : S.flows.graphHint}
        progress={progress}
        follow={follow}
        followId={followId}
        hideLegend
        viewportClass={styles.viewport}
        extraTools={!compact && (
          <label className={styles.chk}><input type="checkbox" checked={follow} onChange={() => setFollow((value) => !value)} />{S.flows.follow}</label>
        )}
      />
    </Suspense>
  );

  const chat = (
    <>
      <div className={styles.msgs} aria-live="polite">
        {messages.length === 0 && !running && (
          <div className={styles.empty}>
            <span>{compact ? S.flows.emptyChatCompact(flowName) : S.flows.emptyChat(flowName)}</span>
            <div className={styles.chips}>
              {S.flows.samples[flowKey].map((sample) => (
                <button key={sample} type="button" className={styles.chip} onClick={() => setDraft(sample)}>{sample}</button>
              ))}
            </div>
            {flowKey === 'crm' && !CRM_TEST_TOKEN && <span className={styles.warnText}>{S.flows.crmTokenMissing}</span>}
          </div>
        )}
        {messages.map((message, index) => (
          <div key={index} className={message.role === 'user' ? styles.rowUser : styles.rowBot}>
            {message.role === 'user' || message.error || message.stopped
              ? <div className={`${styles.bubble} ${message.role === 'user' ? styles.bubUser : styles.bubMuted}`}>{message.text}</div>
              // Câu trả lời render Markdown + bảng GFM như widget và Chi tiết hội thoại.
              : <Markdown text={message.text} className={`${styles.bubble} ${styles.bubMd} ${styles.bubBot}`} />}
            {message.choice && (
              <div className={`${styles.chips} ${styles.choiceChips}`} role="group" aria-label={S.flows.choiceGroup}>
                {message.choice.options.map((option) => (
                  <button
                    key={option.key}
                    type="button"
                    className={styles.chip}
                    disabled={running || index !== messages.length - 1}
                    onClick={() => send(option.label, { choice_id: message.choice.choice_id, key: option.key })}
                  >
                    {option.label}
                  </button>
                ))}
                <button type="button" className={styles.chip} disabled={running || index !== messages.length - 1} onClick={() => inputRef.current?.focus()}>
                  {S.flows.choiceOther}
                </button>
              </div>
            )}
            {message.meta && (
              <span className={styles.msgMeta}>
                {message.meta}
                {message.link && <Link to={message.link}>{S.flows.viewTrace}</Link>}
              </span>
            )}
          </div>
        ))}
        {running && (
          answer ? (
            <div className={styles.rowBot}>
              <Markdown text={answer} className={`${styles.bubble} ${styles.bubMd} ${styles.bubBot}`} />
              <span className={styles.msgMeta}>{S.flows.answering}</span>
            </div>
          ) : (
            <div className={styles.typing}><span className={styles.typingDot} aria-hidden="true" />{S.flows.working(step ? graph.nodes.find((item) => item.id === followId)?.label : '')}</div>
          )
        )}
      </div>
      <form className={styles.composer} onSubmit={(event) => { event.preventDefault(); send(); }}>
        <label htmlFor="flow-q" className={styles.srOnly}>{S.flows.inputLabel}</label>
        <textarea
          ref={inputRef}
          id="flow-q"
          rows={1}
          placeholder={S.flows.placeholder}
          value={draft}
          disabled={running}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); send(); } }}
        />
        {running ? (
          <button type="button" className={`${styles.send} ${styles.stop}`} onClick={stop} aria-label={S.flows.stop}><Square size={16} fill="currentColor" aria-hidden="true" />{!compact && S.flows.stop}</button>
        ) : (
          <button type="submit" className={styles.send} aria-label={S.flows.send}><SendHorizontal size={16} aria-hidden="true" />{!compact && S.flows.send}</button>
        )}
      </form>
    </>
  );

  const logList = (
    <div className={styles.logs} role="log" aria-live="polite">
      {logs.length === 0 && <p className={styles.noLogs}>{S.flows.noLogs}</p>}
      {logs.map((entry) => (
        <div key={entry.id} className={`${styles.logRow} ${entry.level === 'warn' ? styles.rowWarn : entry.level === 'error' ? styles.rowError : ''}`}>
          <span className={`ws-mono ${styles.logTime}`}>+{formatDurationShort(entry.time)}</span>
          <span className={`${styles.lv} ${LEVEL_CLASS[entry.level]}`} aria-hidden="true" />
          <span className={styles.logLabel}>{entry.label}</span>
          <span className={`ws-mono ${styles.logMsg}`}>{entry.msg}</span>
        </div>
      ))}
    </div>
  );

  if (compact) {
    return (
      <div className={styles.phone}>
        <header className={styles.appbar}>
          <button type="button" className={styles.iconBtn} onClick={back} aria-label={S.flows.back}><ChevronLeft size={22} aria-hidden="true" /></button>
          <h1>{S.flows.title}</h1>
          {runBadge}
        </header>
        <div className={styles.pickerRow}>{flowPicker}</div>
        {progress && (
          <>
            <div className={styles.progressBar} role="progressbar" aria-label={progress.label} aria-valuemin={0} aria-valuemax={progress.max} aria-valuenow={progress.now}>
              <span className={styles[`pg_${progress.tone}`]} style={{ width: `${Math.round((progress.now / Math.max(progress.max, 1)) * 100)}%` }} />
            </div>
            <button type="button" className={styles.now} onClick={() => setTab('graph')}>
              <span className={`${styles.runDot} ${styles[`run_${run.status}`]}`} aria-hidden="true" />
              <span className={styles.nowText}>{nowText}</span>
              <span className={`ws-mono ${styles.nowCount}`}>{progress.text}</span>
              <ChevronRight size={16} aria-hidden="true" />
            </button>
          </>
        )}
        <div className={styles.tabs} role="tablist" aria-label={S.flows.tabsLabel}>
          <button type="button" role="tab" aria-selected={tab === 'chat'} onClick={() => setTab('chat')}>{S.flows.tabChat}</button>
          <button type="button" role="tab" aria-selected={tab === 'graph'} onClick={() => setTab('graph')}>
            {S.flows.tabGraph}{running && tab !== 'graph' && <span className={styles.liveDot} aria-label={S.flows.run.running('')} />}
          </button>
          <button type="button" role="tab" aria-selected={tab === 'log'} onClick={() => setTab('log')}>
            {S.flows.tabLogShort}<span className={styles.count}>{run.log.length}</span>
          </button>
        </div>
        <div className={styles.phoneBody}>
          {tab === 'chat' && <div className={styles.phoneChat}>{chat}</div>}
          {tab === 'graph' && <div className={styles.phoneGraph}>{graphView}</div>}
          {tab === 'log' && logList}
        </div>
        <Modal open={sheetOpen && Boolean(node)} onClose={() => setSheetOpen(false)} title={node?.label || ''} description={node ? node.name : ''}>
          {node && <StepDetail node={node} childrenOf={childrenOf} format="table" onFormat={setFormat} compact />}
        </Modal>
      </div>
    );
  }

  return (
    <div className={styles.page}>
      <button type="button" className={styles.back} onClick={back}><ChevronLeft size={16} aria-hidden="true" />{S.flows.back}</button>
      <header className={styles.header}>
        <div className={styles.headText}>
          <h1 className={styles.title}>{S.flows.title}</h1>
          <span className={styles.sub}>{S.flows.desc[flowKey]}</span>
        </div>
        <div className={styles.headTools}>{flowPicker}{runBadge}</div>
      </header>

      {graphView}

      <div className={styles.panels}>
        <section className={`${styles.panel} ${styles.chatPanel}`} aria-label={S.flows.chatTitle}>
          <div className={styles.panelHead}>
            <div className={styles.panelTitle}>
              <h2>{S.flows.chatTitle}</h2>
              <span>{S.flows.session(FLOWS[flowKey].channel, turns)}</span>
            </div>
            <button type="button" className={styles.tb} onClick={() => reset()} disabled={running}><Plus size={16} aria-hidden="true" />{S.flows.newSession}</button>
          </div>
          {chat}
        </section>
        <section className={`${styles.panel} ${styles.logPanel}`} aria-label={S.flows.tabDetail}>
          <div className={styles.panelHead}>
            <div className={styles.tabsSm} role="tablist" aria-label={S.flows.tabsLabel}>
              <button type="button" role="tab" aria-selected={tab === 'log'} onClick={() => setTab('log')}>{S.flows.tabLog(run.log.length)}</button>
              <button type="button" role="tab" aria-selected={tab === 'detail'} onClick={() => setTab('detail')}>{S.flows.tabDetail}</button>
            </div>
            {tab === 'log' && (
              <label className={styles.chk}><input type="checkbox" checked={onlyIssues} onChange={() => setOnlyIssues((value) => !value)} />{S.flows.onlyIssues}</label>
            )}
          </div>
          {tab === 'log' ? logList : (
            <div className={styles.detailBody}>
              {node ? <StepDetail node={node} childrenOf={childrenOf} format={format} onFormat={setFormat} /> : <p className={styles.noLogs}>{S.flows.detailHint}</p>}
            </div>
          )}
        </section>
      </div>
      <p className={styles.privacy}>{S.flows.privacy}</p>
    </div>
  );
}
