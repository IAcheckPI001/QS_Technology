// Chỉ nạp từ Workspace dev. Hai kho thử có phiên và lịch sử riêng.
import { useEffect, useState } from 'react';
import ExpertTabs from './ReviewQueue.jsx';
import { flowTestsApi } from '../workspace/api/flowTests.js';
import { reviewLab } from '../workspace/api/reviewLab.js';
import { CRM_TEST_TOKEN, CRM_TEST_USER_ID } from '../workspace/config.js';
import { S } from '../workspace/strings.vi.js';
import Chatbot from './Chatbot.jsx';
import styles from './TestChat.module.css';

const keyOf = (text) => text.trim().normalize('NFC').replace(/\s+/g, ' ');

function errorText(error) {
    if (error.kind === 'not_found' && !error.code) return S.flows.notEnabled;
    if (error.code === 'flow_test_busy') return S.flows.busy;
    return undefined;
}

function labError(error) {
    if (error.code === 'unsafe_knowledge') return 'Không lưu được vì nội dung không vượt qua kiểm tra an toàn.';
    if (error.code?.startsWith('privacy_')) return 'Kiểm tra riêng tư chưa hoàn tất. Kiểm tra Ollama.';
    if (error.code === 'turn_not_reviewable') return 'Lượt này không đủ điều kiện học.';
    if (error.code === 'session_not_found') return 'Phiên đã hết hạn. Hãy bấm Phiên mới.';
    if (error.code === 'review_outdated') return 'Câu đã được cập nhật. Tải lại danh sách để duyệt trên bản mới.';
    if (error.code === 'similarity_check_unavailable') return 'Chưa tính được vector câu hỏi. Kiểm tra cấu hình embedding.';
    return error.code ? 'Lỗi kho thử · ' + error.code : 'Chưa kết nối kho thử trên cổng 8791.';
}

export default function TestChat(props) {
    const setting = 'qs-lab-enabled:' + props.tester;
    const [database, setDatabase] = useState(() => sessionStorage.getItem(setting) === '1');
    const [mode, setMode] = useState(database ? 'staff' : 'website');
    function switchStore(enabled) {
        sessionStorage.setItem(setting, enabled ? '1' : '0');
        setDatabase(enabled);
    }
    return <Channels {...props} key={String(database)} {...{ mode, setMode, database, switchStore }} />;
}

function Channels({ tester, mode, setMode, database, switchStore, ...props }) {
    const [lab] = useState(() => database ? reviewLab(tester) : null);
    const [sessions, setSessions] = useState(() => ({ staff: { number: 1 }, expert: {} }));
    const [reviews, setReviews] = useState(new Map());
    const [revision, setRevision] = useState(0);
    const [problem, setProblem] = useState('');
    const [loaded, setLoaded] = useState(false);
    const [showQueue, setShowQueue] = useState(false);
    const staff = mode === 'staff';
    const expert = mode === 'expert';
    const session = sessions[mode];
    const pending = [...reviews.values()].filter((row) => row.status === 'pending');
    const saved = [...reviews.values()].filter((row) => row.status === 'published');
    const waiting = saved.filter((row) => !row.indexed);
    const active = Boolean(session) && !props.hidden;
    useEffect(() => {
        if (!lab || !active) return;
        const controller = new AbortController();
        let timer;
        async function refresh() {
            try {
                const rows = await lab.list(controller.signal);
                if (controller.signal.aborted) return;
                setReviews(new Map(rows.map((row) => [row.history_id, row])));
                setProblem('');
                setLoaded(true);
                if (rows.some((row) => row.status === 'published' && !row.indexed && row.attempts < 8)) {
                    timer = setTimeout(refresh, 2500);
                }
            } catch (err) {
                if (!controller.signal.aborted) setProblem(labError(err));
            }
        }
        refresh();
        return () => { clearTimeout(timer); controller.abort(); };
    }, [lab, active, revision]);
    const published = new Map();
    for (const row of lab ? [] : reviews.values()) {
        if (row.status === 'published' && (published.get(row.key)?.version ?? 0) < row.version) {
            published.set(row.key, row);
        }
    }

    function save(row) {
        setReviews((current) => new Map(current).set(row.history_id, row));
        return row;
    }

    async function decide(ticket, answer) {
        if (lab) {
            const result = await lab.decide(ticket, answer);
            setRevision((n) => n + 1);
            return save({ ...ticket, ...result });
        }
        if (!answer) return save({ ...ticket, status: 'rejected' });
        const current = published.get(ticket.key);
        const version = current?.version ?? 0;
        if (version !== ticket.baseVersion && current?.answer !== answer) {
            return save({ ...ticket, status: 'conflict' });
        }
        return save({ ...ticket, status: 'published', answer, sources: answer === ticket.original ? ticket.sources : undefined,
            version: current?.answer === answer ? version : version + 1 });
    }

    async function submit(_, payload, signal) {
        const item = session.messages.find((m) => m.historyId === payload.history_id);
        const ticket = { ...payload, original: item.content, question: item.question, sources: item.sources,
            key: keyOf(item.question), baseVersion: item.baseVersion };
        if (lab) {
            const result = await lab.submit(session.id, payload, signal);
            setRevision((n) => n + 1);
            return save({ ...ticket, ...result });
        }
        // D-020: Xác nhận hoặc Sửa của nhân viên xuất bản luôn; Hỏi chờ chuyên gia.
        return payload.action === 'ask' ? save({ ...ticket, status: 'pending' })
            : decide(ticket, payload.proposed || item.content);
    }

    async function stream(text, options) {
        const { signal, choiceRef, onChunk, onDone } = options;
        const cached = !lab && staff && !choiceRef && published.get(keyOf(text));
        if (cached) {
            onChunk(cached.answer);
            if (cached.sources) options.onSources(cached.sources);
            onDone({ history_id: crypto.randomUUID(), baseVersion: cached.version });
            return;
        }
        const message = choiceRef ? { text, choice_ref: choiceRef } : { text };
        const body = { message, session_id: session.id };
        if (!staff) {
            body.user_id = CRM_TEST_USER_ID;
            if (CRM_TEST_TOKEN) body.crm_access_token = CRM_TEST_TOKEN;
        }
        let done;
        let failure;
        const api = lab && staff ? lab : flowTestsApi;
        await api.stream(staff ? 'website' : 'crm', body, {
            tester, signal,
            onEvent(name, data) {
                if (signal.aborted) return;
                if (name === 'delta') onChunk(data.text);
                if (name === 'sources') options.onSources(data.items);
                if (name === 'status') options.onStatus(data);
                if (name === 'choice') options.onChoice(data);
                if (name === 'done') done = data;
                if (name === 'error') failure = data;
            },
        });
        if (failure || !done) throw Object.assign(new Error('Lượt thử chưa hoàn tất'), { code: failure?.code });
        session.id = done.session_id;
        const evidence = lab && staff ? await lab.evidence(done.history_id, signal).catch(() => null) : undefined;
        onDone({ ...done, baseVersion: 0, evidence });
    }

    // Lượt CRM D-016 của chuyên gia có thể chứa dữ liệu riêng. Chỉ sửa trong lịch sử
    // của vai này, không ghi vào kho nhân viên hay gửi history_id sang lab.
    const trial = session ? {
        session, stream, errorText: lab && staff ? labError : errorText, expert, showQueue: expert && showQueue,
        submit: staff ? submit : (_, payload) => ({ history_id: payload.history_id, status: 'local', answer: payload.proposed }),
        result: (item) => staff ? { ...item, review: reviews.get(item.historyId) } : item,
    } : undefined;

    return <Chatbot {...props} key={mode + (session?.number || '')} trial={trial} toolbar={(busy) => (<>
        <div className={styles.bar}>
            <label>Kênh thử
                <select value={mode} disabled={busy} onChange={(event) => {
                    setShowQueue(false);
                    setMode(event.target.value);
                }}>
                    <option value="website">Website</option>
                    <option value="staff">CRM – Nhân viên</option>
                    <option value="expert">CRM – Chuyên gia{pending.length ? ` (${pending.length})` : ''}</option>
                </select>
            </label>
            {session && <div className={styles.controls}>
                <label><input type="checkbox" checked={database} disabled={busy}
                    onChange={(e) => switchStore(e.target.checked)} /> Học với PostgreSQL tạm</label>
                {lab && staff && <button type="button" disabled={busy} onClick={() => setSessions((old) => ({
                    ...old, staff: { number: old.staff.number + 1 },
                }))}>Phiên mới</button>}
            </div>}
            {session && !lab && <small>Chat thật · Bản sửa và duyệt thử chỉ lưu trong tab.</small>}
            {session && lab && (problem ? <small role="alert">{problem} <button type="button"
                onClick={() => setRevision((n) => n + 1)}>Thử lại</button></small> :
                <small>{!loaded ? 'Đang kết nối…' : waiting.length ?
                    (waiting.some((r) => r.attempts >= 8) ? 'Lỗi tạo vector sau 8 lần thử' :
                        'Đã lưu · Đang tạo vector cho ' + waiting.length + ' lượt') :
                    'Đã kết nối · ' + saved.length + ' lượt duyệt đã có vector'}</small>)}
            {staff && pending.length > 0 && <small>Chuyển sang Chuyên gia để duyệt {pending.length} câu.</small>}
            {lab && expert && <small>Chỉ duyệt dùng kho tạm. Sửa chat CRM lưu trong tab.</small>}
        </div>
        {expert && <ExpertTabs {...{ pending, decide, showQueue, setShowQueue }} describeError={labError} />}
    </>)} />;
}
