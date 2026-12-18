import { beforeAll, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { flowTestsApi } from '../workspace/api/flowTests.js';

vi.mock('../workspace/api/flowTests.js', async (load) => ({
    ...await load(), flowTestsApi: { stream: vi.fn() },
}));

vi.mock('../services/chatbot.service.js', () => ({
    getWidgetHistory: vi.fn(async () => ({ messages: [] })),
    streamChatbotResponse: vi.fn(),
    streamCrmChatbotResponse: vi.fn(),
    reviewCrmAnswer: vi.fn(),
}));

// Web Speech API giả: trình duyệt có hỗ trợ thì widget hiện nút micro.
class FakeRecognition {
    static last = null;
    constructor() { FakeRecognition.last = this; }
    start() {}
    stop() { this.onend?.(); }
    abort() { this.onend?.(); }
}

let Chatbot;
let ChatbotWidget;
let service;
beforeAll(async () => {
    window.webkitSpeechRecognition = FakeRecognition;
    await import('../i18n.js').then((m) => m.default.changeLanguage('vi'));
    Chatbot = (await import('./Chatbot.jsx')).default;
    ChatbotWidget = (await import('../components/ChatbotWidget.jsx')).default;
    service = await import('../services/chatbot.service.js');
});

describe('Kênh thử trong Workspace', () => {
    const change = (value) => fireEvent.change(screen.getByRole('combobox'), { target: { value } });
    const openTrial = async (tester) => {
        render(<ChatbotWidget tester={tester} />);
        fireEvent.click(screen.getByRole('button'));
        // Workspace tải module TestChat bằng React.lazy khi mở lần đầu.
        await screen.findByRole('combobox', {}, { timeout: 10000 });
        change('staff');
    };
    const send = async (value) => {
        const input = screen.getByLabelText('Tin nhắn của bạn');
        fireEvent.change(input, { target: { value } });
        await act(async () => { fireEvent.submit(input.closest('form')); });
    };

    it('đổi vai, duyệt trong tab, hỏi lại và tách biệt chat chuyên gia, website', async () => {
        service.reviewCrmAnswer.mockClear();
        flowTestsApi.stream.mockClear().mockImplementation(async (channel, _, { onEvent }) => {
            onEvent('delta', { text: 'Đáp ' + channel });
            onEvent('done', { session_id: channel, history_id: crypto.randomUUID() });
        });
        await openTrial('tester@example.test');
        await send('F86 có mấy trục?');
        expect(flowTestsApi.stream.mock.calls[0][0]).toBe('website');
        await act(async () => { fireEvent.click(screen.getByText('Hỏi')); });
        change('expert');
        fireEvent.click(screen.getByRole('button', { name: 'Chờ duyệt 1' }));
        fireEvent.click(screen.getByRole('button', { name: /F86 có mấy trục/ }));
        expect(screen.getByLabelText('Đáp án chuyên gia').value).toBe('Đáp website');
        fireEvent.change(screen.getByLabelText('Đáp án chuyên gia'), { target: { value: 'Đáp đã sửa' } });
        await act(async () => { fireEvent.click(screen.getByText('Duyệt và lưu')); });
        expect(screen.getByRole('button', { name: 'Chờ duyệt 0' })).toBeTruthy();
        fireEvent.click(screen.getByRole('button', { name: 'Trò chuyện' }));
        await send('Báo cáo');
        expect(flowTestsApi.stream.mock.calls[1][0]).toBe('crm');
        expect(flowTestsApi.stream.mock.calls[1][1].session_id).toBeUndefined();
        change('staff');
        expect(screen.getByText('Đáp đã sửa')).toBeTruthy();
        expect(screen.queryByText('Đáp crm')).toBeNull();
        await send('F86 có mấy trục?');
        expect(screen.getByText('Đã duyệt thử · phiên bản 1')).toBeTruthy();
        await act(async () => { fireEvent.click(screen.getByText('Xác nhận')); });
        expect(flowTestsApi.stream).toHaveBeenCalledTimes(2);
        expect(service.reviewCrmAnswer).not.toHaveBeenCalled();
        await act(async () => { change('website'); });
        expect(screen.queryByText('Đáp đã sửa')).toBeNull();
    });

    it('chuyên gia chỉ Sửa trong phiên riêng, giữ nháp qua hai tab và không phát tán nội dung CRM', async () => {
        service.reviewCrmAnswer.mockClear();
        flowTestsApi.stream.mockImplementation(async (channel, _, { onEvent }) => {
            onEvent('delta', { text: 'Đáp ' + channel + ' [S1]' });
            onEvent('done', { session_id: channel, history_id: crypto.randomUUID() });
        });
        await openTrial('expert@example.test');
        change('expert');
        await send('Tài liệu F86');
        const click = (name) => fireEvent.click(screen.getByRole('button', { name }));
        expect(screen.queryByText('Hỏi')).toBeNull();
        expect(screen.queryByText('Xác nhận')).toBeNull();
        click('Sửa');
        const draft = screen.getByLabelText('Sửa');
        expect(document.activeElement).toBe(draft);
        expect(draft.value).toBe('Đáp crm');
        expect(screen.getByText('Lưu và xác nhận').disabled).toBe(true);
        fireEvent.change(draft, { target: { value: '  ' } });
        expect(screen.getByText('Lưu và xác nhận').disabled).toBe(true);
        fireEvent.keyDown(draft, { key: 'Escape' });
        click('Sửa');
        fireEvent.change(screen.getByLabelText('Sửa'), { target: { value: 'Đáp riêng' } });
        click('Chờ duyệt 0');
        expect(screen.queryByRole('textbox')).toBeNull();
        click('Trò chuyện');
        expect(screen.getByLabelText('Sửa').value).toBe('Đáp riêng');
        await act(async () => { click('Lưu và xác nhận'); });
        expect(screen.getByText('Đã lưu bản sửa trong tab này')).toBeTruthy();
        click('Sửa');
        expect(screen.getByLabelText('Sửa').value).toBe('Đáp riêng');
        click('Hủy');
        change('staff');
        await send('Tài liệu F86');
        expect(screen.queryByText('Đáp riêng')).toBeNull();
        expect(screen.getByText(/Đáp website/)).toBeTruthy();
        expect(service.reviewCrmAnswer).not.toHaveBeenCalled();
    });

    it('hàng chờ giữ nháp khi đổi tab, từ chối cần xác nhận và báo lại đúng nhân viên', async () => {
        flowTestsApi.stream.mockImplementation(async (channel, _, { onEvent }) => {
            onEvent('delta', { text: 'Đáp thử' });
            onEvent('done', { session_id: channel, history_id: crypto.randomUUID() });
        });
        await openTrial('queue@example.test');
        await send('Câu hỏi mẫu');
        const click = (name) => fireEvent.click(screen.getByRole('button', { name }));
        await act(async () => { click('Hỏi'); });
        change('expert');
        click('Chờ duyệt 1');
        click(/Câu hỏi mẫu/);
        fireEvent.change(screen.getByLabelText('Đáp án chuyên gia'), { target: { value: 'Bản nháp' } });
        click('Trò chuyện');
        click('Chờ duyệt 1');
        expect(screen.getByLabelText('Đáp án chuyên gia').value).toBe('Bản nháp');
        click('Từ chối');
        click('Hủy');
        expect(screen.getByLabelText('Đáp án chuyên gia').disabled).toBe(false);
        click('Từ chối');
        await act(async () => { click('Xác nhận từ chối'); });
        expect(screen.getByText('Không còn câu chờ duyệt.')).toBeTruthy();
        change('staff');
        expect(screen.getByText('Chuyên gia đã từ chối đề xuất.')).toBeTruthy();
    });

    it('thiếu quyền thử thì không có bộ chọn kênh', async () => {
        render(<ChatbotWidget />);
        await act(async () => { fireEvent.click(screen.getByRole('button')); });
        expect(screen.queryByRole('combobox')).toBeNull();
    });

    it('kho tạm gửi cả câu hỏi lại qua server và đọc nguồn từ lượt mới', async () => {
        const turns = [];
        let reviewed = [];
        const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
            const path = new URL(url).pathname;
            const body = init.body && JSON.parse(init.body);
            if (path === '/lab/reviews') return Response.json(reviewed);
            if (path === '/chat/crm') {
                turns.push(body);
                const done = { session_id: 's' + turns.length, history_id: 'h' + turns.length };
                return new Response('event: delta\ndata: {"text":"Trả lời"}\n\nevent: done\ndata: ' + JSON.stringify(done) + '\n\n');
            }
            if (path === '/chat/crm/reviews') {
                reviewed = [{ ...body, status: 'published', indexed: true, version: 1 }];
                return Response.json(reviewed[0]);
            }
            if (path === '/lab/evidence/h1') return Response.json([]);
            if (path.startsWith('/lab/evidence/')) return Response.json([
                { question: 'F86 có mấy trục?', version: 1, exact: false, similarity: 0.865 },
            ]);
            throw new Error(path);
        });
        try {
            await openTrial('lab@example.test');
            await act(async () => { fireEvent.click(screen.getByRole('checkbox')); });
            await send('F86 có mấy trục?');
            await act(async () => { fireEvent.click(screen.getByText('Xác nhận')); });
            expect(await screen.findByText(/1 lượt duyệt đã có vector/)).toBeTruthy();
            fireEvent.click(screen.getByText('Phiên mới'));
            await send('Số trục F86 là bao nhiêu?');
            expect(screen.getByText(/Cosine 0.865/)).toBeTruthy();
            await send('F86 có mấy trục?');
            expect(turns).toHaveLength(3);
            expect(turns[1].session_id).toBeUndefined();
            expect(turns[2].session_id).toBe('s2');
            expect(fetch.mock.calls.every(([url]) => url.startsWith('http://127.0.0.1:8791/'))).toBe(true);
        } finally {
            fetch.mockRestore();
        }
    });

    it('khi máy chủ tắt lượt thử, báo rõ cấu hình và không tự gửi sang kênh thật', async () => {
        flowTestsApi.stream.mockRejectedValueOnce({ kind: 'not_found' });
        service.streamChatbotResponse.mockClear();
        service.streamCrmChatbotResponse.mockClear();
        await openTrial('tester@example.test');
        await send('Thử');
        expect(screen.getByRole('alert').textContent).toContain('FLOW_TEST_ENABLED');
        expect(service.streamChatbotResponse).not.toHaveBeenCalled();
        expect(service.streamCrmChatbotResponse).not.toHaveBeenCalled();
    });
});

describe('Ô nhập nhiều dòng', () => {
    it('Enter gửi, Shift+Enter xuống dòng, vẫn gõ được câu tiếp khi đang chờ trả lời', async () => {
        let finish;
        service.streamChatbotResponse.mockReset().mockImplementation((_, options) => new Promise((resolve) => {
            finish = () => { options.onChunk('Xong'); resolve(); };
        }));
        render(<Chatbot closeWinChatbot={() => {}} />);
        const input = screen.getByLabelText('Tin nhắn của bạn');
        expect(input.tagName).toBe('TEXTAREA');
        fireEvent.change(input, { target: { value: 'Dòng một' } });
        fireEvent.keyDown(input, { key: 'Enter', shiftKey: true });
        expect(service.streamChatbotResponse).not.toHaveBeenCalled();
        // Bộ gõ tiếng Việt còn đang ghép chữ thì Enter không gửi.
        fireEvent.keyDown(input, { key: 'Enter', isComposing: true });
        expect(service.streamChatbotResponse).not.toHaveBeenCalled();
        fireEvent.change(input, { target: { value: 'Dòng một\nDòng hai' } });
        await act(async () => { fireEvent.keyDown(input, { key: 'Enter' }); });
        expect(service.streamChatbotResponse.mock.calls[0][0]).toBe('Dòng một\nDòng hai');
        expect(input.value).toBe('');
        expect(input.disabled).toBe(false);
        fireEvent.change(input, { target: { value: 'Câu tiếp theo' } });
        await act(async () => { fireEvent.keyDown(input, { key: 'Enter' }); });
        expect(service.streamChatbotResponse).toHaveBeenCalledTimes(1);
        await act(async () => { finish(); });
        expect(input.value).toBe('Câu tiếp theo');
    });

    it('báo số ký tự khi gần giới hạn', () => {
        render(<Chatbot closeWinChatbot={() => {}} />);
        const input = screen.getByLabelText('Tin nhắn của bạn');
        fireEvent.change(input, { target: { value: 'a'.repeat(1199) } });
        expect(screen.queryByText(/ký tự/)).toBeNull();
        fireEvent.change(input, { target: { value: 'a'.repeat(1200) } });
        expect(screen.getByText('1200/1500 ký tự')).toBeTruthy();
    });
});

describe('Duyệt câu trả lời CRM', () => {
    const auth = { user_id: 'hieu', token: 'fake' };

    it('widget thật nhận quyền từ BFF, sửa trực tiếp và duyệt theo phiên bản, không gửi vai trò tự chọn', async () => {
        const identity = { user_id: 'expert', token: 'test' };
        const ticket = { history_id: 'staff-turn', question: 'Hỏi về máy', original: 'Bản đầu', base_version: 3 };
        let pending = [ticket];
        const review = service.reviewCrmAnswer.mockClear().mockImplementation(async (_, payload) => {
            if (payload.action === 'access') return { role: 'expert' };
            if (payload.action === 'pending') return pending;
            if (payload.action === 'status') return [];
            if (payload.action === 'resolve') pending = [];
            return { history_id: payload.history_id, status: 'published', answer: payload.proposed, version: 4 };
        });
        service.streamCrmChatbotResponse.mockImplementationOnce(async (_, options) => {
            options.onChunk('Đáp chuyên gia');
            options.onDone({ history_id: 'expert-turn' });
        });
        render(<ChatbotWidget crmAuth={identity} />);
        fireEvent.click(screen.getByRole('button'));
        await screen.findByRole('button', { name: 'Chờ duyệt 1' }, { timeout: 10000 });
        const input = screen.getByLabelText('Tin nhắn của bạn');
        fireEvent.change(input, { target: { value: 'Câu hỏi' } });
        await act(async () => { fireEvent.submit(input.closest('form')); });
        expect(screen.queryByText('Hỏi')).toBeNull();
        expect(screen.queryByText('Xác nhận')).toBeNull();
        fireEvent.click(screen.getByText('Sửa'));
        fireEvent.change(screen.getByLabelText('Sửa'), { target: { value: 'Bản expert' } });
        await act(async () => { fireEvent.click(screen.getByText('Lưu và xác nhận')); });
        expect(review).toHaveBeenCalledWith(identity, {
            action: 'edit', history_id: 'expert-turn', proposed: 'Bản expert',
        }, expect.any(AbortSignal));
        expect(screen.getByText('Đã xuất bản · phiên bản 4')).toBeTruthy();
        expect(screen.queryByText('Sửa')).toBeNull();
        fireEvent.click(screen.getByRole('button', { name: 'Chờ duyệt 1' }));
        fireEvent.click(screen.getByText('Hỏi về máy'));
        fireEvent.change(screen.getByLabelText('Đáp án chuyên gia'), { target: { value: 'Sửa ticket' } });
        await act(async () => { fireEvent.click(screen.getByText('Duyệt và lưu')); });
        expect(review).toHaveBeenCalledWith(identity, {
            action: 'resolve', history_id: 'staff-turn', decision: 'approve', version: 3, correction: 'Sửa ticket',
        });
        expect(screen.getByText('Không còn câu chờ duyệt.')).toBeTruthy();
    });

    it('nhân viên không tự nâng quyền qua crmAuth', async () => {
        const review = service.reviewCrmAnswer.mockClear().mockImplementation(async (_, p) =>
            p.action === 'access' ? { role: 'staff' } : []);
        render(<ChatbotWidget crmAuth={{ ...auth, role: 'expert' }} />);
        await act(async () => { fireEvent.click(screen.getByRole('button')); });
        expect(review.mock.calls.some(([, p]) => p.action === 'access')).toBe(true);
        expect(review.mock.calls.some(([, p]) => p.action === 'pending')).toBe(false);
        expect(screen.queryByRole('group', { name: 'Chức năng chuyên gia' })).toBeNull();
    });

    it('góp ý trống, khóa nhấn đôi, giữ ý khi lỗi và xác nhận bằng mã nháp', async () => {
        const { default: DraftEditor } = await import('./DraftEditor.jsx');
        const proof = { draft_id: 'd1', revision: 1, digest: 'a'.repeat(64) };
        const row = { history_id: 'turn', ...proof, answer: 'Nội dung mới' };
        let respond;
        const submit = vi.fn().mockRejectedValueOnce({ code: 'draft_provider_unavailable' })
            .mockImplementationOnce(() => new Promise(resolve => { respond = resolve; }))
            .mockRejectedValueOnce(new TypeError('Disconnected'))
            .mockResolvedValueOnce([{ history_id: 'turn', status: 'published', version: 1 }]);
        const onResult = vi.fn();
        render(<DraftEditor auth={auth} historyId="turn" original="Câu gốc"
            submit={submit} onResult={onResult} onCancel={vi.fn()} />);
        const field = screen.getByPlaceholderText('Nhập nội dung cần sửa');
        expect(field.value).toBe('');
        const save = screen.getByText('Lưu và xác nhận');
        fireEvent.change(field, { target: { value: '  ' } });
        expect(save.disabled).toBe(true);
        fireEvent.change(field, { target: { value: 'Thêm ý' } });
        await act(async () => { fireEvent.click(save); });
        expect(field.value).toBe('Thêm ý');
        expect(screen.getByRole('alert').textContent).toContain('AI chưa soạn');
        fireEvent.click(save);
        fireEvent.click(save);
        expect(submit).toHaveBeenCalledTimes(2);
        await act(async () => respond(row));
        expect(field.value).toBe(row.answer);
        expect(onResult).not.toHaveBeenCalled();
        fireEvent.click(screen.getByText('Góp ý thêm'));
        expect(field.value).toBe('');
        fireEvent.click(screen.getByText('Quay lại'));
        await act(async () => { fireEvent.click(save); });
        expect(submit.mock.calls[2][1]).toEqual({ ...proof, history_id: 'turn', action: 'draft_confirm' });
        expect(submit.mock.calls[3][1].action).toBe('status');
        expect(onResult).toHaveBeenCalledWith({ history_id: 'turn', status: 'published', version: 1 });
    });

    it('hiện cảnh báo của nháp mà vẫn cho lưu (CRM_REVIEW_DRAFT_RELAXED)', async () => {
        const { default: DraftEditor } = await import('./DraftEditor.jsx');
        const submit = vi.fn().mockResolvedValueOnce({ history_id: 'turn', draft_id: 'id', revision: 1,
            digest: 'b'.repeat(64), answer: 'Bảo trì F54', warnings: ['scope_changed', 'unverified'] });
        render(<DraftEditor auth={auth} historyId="turn" original="Câu gốc"
            submit={submit} onResult={vi.fn()} onCancel={vi.fn()} />);
        fireEvent.change(screen.getByPlaceholderText('Nhập nội dung cần sửa'), { target: { value: 'Bảo trì F54' } });
        await act(async () => { fireEvent.click(screen.getByText('Lưu và xác nhận')); });
        expect(screen.getByText(/đổi thiết bị hoặc tác vụ/)).toBeTruthy();
        expect(screen.getByText(/chưa đối chiếu được/)).toBeTruthy();
        expect(screen.getByText('Lưu và xác nhận').disabled).toBe(false);
    });

    it('giữ nháp cũ để đối chiếu khi bản đang dùng thay đổi', async () => {
        const { default: DraftEditor } = await import('./DraftEditor.jsx');
        const submit = vi.fn()
            .mockResolvedValueOnce({ history_id: 'turn', draft_id: 'id', revision: 1, digest: 'hash', answer: 'Nháp' })
            .mockRejectedValueOnce({ code: 'review_outdated' })
            .mockResolvedValueOnce({ base_version: 3, current_answer: 'Bản mới nhất' });
        const onResult = vi.fn();
        render(<DraftEditor auth={auth} historyId="turn" original="Câu gốc" expert
            submit={submit} onResult={onResult} onCancel={vi.fn()} />);
        const field = screen.getByPlaceholderText('Nhập nội dung cần sửa');
        expect(field.rows).toBe(4);
        fireEvent.change(field, { target: { value: 'Bổ sung' } });
        const save = screen.getByText('Lưu và xác nhận');
        await act(async () => { fireEvent.click(save); });
        await act(async () => { fireEvent.click(save); });
        expect(screen.queryByText('Lưu và xác nhận')).toBeNull();
        await act(async () => { fireEvent.click(screen.getByText('Xem bản mới')); });
        expect(field.value).toBe('Nháp');
        expect(screen.getByText(/Bản mới nhất/)).toBeTruthy();
        expect(onResult).not.toHaveBeenCalled();
    });

    it('chỉ bật sau done, vẫn gửi được câu tiếp theo và sửa đúng lượt', async () => {
        service.reviewCrmAnswer.mockImplementation(async (_, { history_id, action }) => (
            action === 'status' ? []
                : { history_id, status: 'pending', ...(action === 'edit' ? { reason: 'contradiction' } : {}) }
        ));
        let handlers;
        service.streamCrmChatbotResponse.mockImplementation(async (text, options) => {
            handlers = options;
            options.onChunk('Đáp ' + text + ' [S1]');
        });
        render(<Chatbot closeWinChatbot={() => {}} crmAuth={auth} />);
        const input = screen.getByLabelText('Tin nhắn của bạn');
        const send = async (text) => {
            fireEvent.change(input, { target: { value: text } });
            await act(async () => { fireEvent.submit(input.closest('form')); });
        };
        await send('một');
        expect(screen.queryByText('Hỏi')).toBeNull();
        act(() => handlers.onDone({ history_id: 'h1' }));
        fireEvent.click(screen.getByText('Hỏi'));
        expect(await screen.findByText(/Đang chờ chuyên gia/)).toBeTruthy();
        expect(input.disabled).toBe(false);
        await send('hai');
        act(() => handlers.onDone({ history_id: 'h2' }));
        fireEvent.click(screen.getByText('Sửa'));
        // Bản nháp không mang mã nguồn [S#] của lượt gốc; nội dung chưa đổi thì chưa lưu được.
        expect(screen.getByLabelText('Sửa').value).toBe('Đáp hai');
        expect(screen.getByText('Lưu và xác nhận').disabled).toBe(true);
        fireEvent.change(screen.getByLabelText('Sửa'), { target: { value: 'Nội dung sửa' } });
        await act(async () => { fireEvent.click(screen.getByText('Lưu và xác nhận')); });
        expect(screen.getAllByText(/Đang chờ chuyên gia/)).toHaveLength(2);
        // D-020: sửa bị chuyển chuyên gia thì hiện lý do; Hỏi chủ động thì không.
        expect(screen.getAllByText(/đổi giá trị của câu đã duyệt/)).toHaveLength(1);
        expect(service.reviewCrmAnswer).toHaveBeenLastCalledWith(auth, {
            history_id: 'h2', action: 'edit', proposed: 'Nội dung sửa',
        }, expect.any(AbortSignal));
    });

    it('Xác nhận xuất bản trực tiếp theo mã lượt, không gửi lại nội dung từ trình duyệt', async () => {
        service.reviewCrmAnswer.mockResolvedValueOnce([]).mockResolvedValueOnce({
            history_id: 'h3', status: 'published', version: 1, answer: 'Đáp án đúng',
        });
        service.streamCrmChatbotResponse.mockImplementationOnce(async (_, options) => {
            options.onChunk('Đáp án đúng');
            options.onDone({ history_id: 'h3' });
        });
        render(<Chatbot closeWinChatbot={() => {}} crmAuth={auth} />);
        const input = screen.getByLabelText('Tin nhắn của bạn');
        fireEvent.change(input, { target: { value: 'Câu hỏi' } });
        await act(async () => { fireEvent.submit(input.closest('form')); });
        await act(async () => { fireEvent.click(screen.getByText('Xác nhận')); });
        expect(service.reviewCrmAnswer).toHaveBeenLastCalledWith(auth, {
            history_id: 'h3', action: 'confirm',
        }, expect.any(AbortSignal));
        expect(screen.getByText('Đã xuất bản · phiên bản 1')).toBeTruthy();
        expect(screen.queryByText(/Đang chờ chuyên gia/)).toBeNull();
        expect(screen.getAllByText('Đáp án đúng')).toHaveLength(1);
    });

    it('nhận duyệt ngược thứ tự, chỉ hỏi lại lượt còn chờ và dừng khi đã xong', async () => {
        vi.useFakeTimers();
        try {
            const review = service.reviewCrmAnswer.mockClear().mockResolvedValueOnce([
                { history_id: 'a', question: 'Câu A', original: 'Bản A', status: 'pending' },
                { history_id: 'b', question: 'Câu B', original: 'Bản B', status: 'pending' },
            ]).mockResolvedValueOnce([
                { history_id: 'b', status: 'published', answer: 'Đã sửa B', version: 2 },
                { history_id: 'a', status: 'pending' },
            ]).mockResolvedValueOnce([{ history_id: 'a', status: 'rejected' }]);
            await act(async () => { render(<Chatbot closeWinChatbot={() => {}} crmAuth={auth} />); });
            await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
            expect(review.mock.calls[1][1].history_ids).toEqual(['a', 'b']);
            expect(screen.getByText('Đã sửa B').closest('article').textContent).toContain('Bản B');
            expect(screen.getByText('Bản A').closest('article').textContent).toContain('Đang chờ');
            await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
            expect(review.mock.calls[2][1].history_ids).toEqual(['a']);
            expect(screen.getByText(/Chuyên gia đã từ chối/).closest('article').textContent).toContain('Bản A');
            await act(async () => { await vi.advanceTimersByTimeAsync(120000); });
            expect(review).toHaveBeenCalledTimes(3);
        } finally {
            vi.useRealTimers();
        }
    });

    it('khôi phục sau khi mở lại và gắn kết quả chuyên gia đúng lượt', async () => {
        service.reviewCrmAnswer.mockResolvedValueOnce([
            { history_id: 'a', question: 'Câu A', original: 'Bản A', status: 'published', answer: 'Đã sửa A', version: 2 },
            { history_id: 'b', question: 'Câu B', original: 'Bản B', status: 'pending' },
        ]);
        render(<Chatbot closeWinChatbot={() => {}} crmAuth={auth} />);
        expect((await screen.findByText('Đã sửa A')).closest('article').textContent).toContain('Bản A');
        expect(screen.getByText('Bản B').closest('article').textContent).toContain('Đang chờ');
    });

    it('website không có nút duyệt kể cả khi nhận history_id', async () => {
        service.streamChatbotResponse.mockImplementationOnce(async (_, options) => {
            options.onChunk('Đáp website');
            options.onDone({ history_id: 'abc' });
        });
        render(<Chatbot closeWinChatbot={() => {}} />);
        const input = screen.getByLabelText('Tin nhắn của bạn');
        fireEvent.change(input, { target: { value: 'Câu website' } });
        await act(async () => { fireEvent.submit(input.closest('form')); });
        expect(screen.getByText('Đáp website')).toBeTruthy();
        expect(screen.queryByText('Xác nhận')).toBeNull();
    });
});

describe('Widget · dòng hoạt động AI và giọng nói (WU-17 đợt 3A)', () => {
    it('event status hiện từng bước; có chữ đầu tiên thì thu gọn; xong ghi tổng số bước', async () => {
        let resolve;
        let handlers;
        service.streamChatbotResponse.mockImplementation((message, options) => {
            handlers = options;
            return new Promise((r) => { resolve = r; });
        });
        render(<Chatbot closeWinChatbot={() => {}} />);
        await act(async () => {}); // chờ lịch sử (rỗng) tải xong
        fireEvent.change(screen.getByLabelText('Tin nhắn của bạn'), { target: { value: 'Cấu hình EtherCAT trên F54' } });
        fireEvent.submit(screen.getByLabelText('Tin nhắn của bạn').closest('form'));
        expect(await screen.findByText('Đang bắt đầu…')).toBeTruthy();

        act(() => {
            handlers.onStatus({ id: 's', step: 'security', state: 'done' });
            handlers.onStatus({ id: 'r', step: 'retrieval', state: 'running', target: 'F54' });
        });
        expect(screen.getAllByText('Đang tìm trong tài liệu F54…').length).toBeGreaterThan(0);

        act(() => {
            handlers.onStatus({ id: 'r', step: 'retrieval', state: 'done', target: 'F54', count: 4, score: 0.75 });
            handlers.onChunk('Vào **Setting**');
        });
        const summary = screen.getByRole('button', { name: /Đang trả lời · 2 bước/ });
        expect(summary.getAttribute('aria-expanded')).toBe('false');

        await act(async () => { resolve(); });
        expect(screen.getByRole('button', { name: /^Đã xử lý 2 bước/ })).toBeTruthy();
        expect(screen.getByText('Setting').tagName).toBe('STRONG');
    });

    it('event choice hiện nút; bấm gửi nhãn kèm choice_ref; nhóm nút khóa sau khi gửi (D-017)', async () => {
        const handlers = [];
        const resolvers = [];
        // Widget gọi stream website hoặc CRM tùy VITE_CHATBOT_CHANNEL của môi trường chạy test: giả cả hai.
        const streams = [service.streamChatbotResponse, service.streamCrmChatbotResponse];
        for (const stream of streams) {
            stream.mockReset();
            stream.mockImplementation((message, options) => {
                handlers.push(options);
                return new Promise((r) => { resolvers.push(r); });
            });
        }
        const lastCall = () => streams.flatMap((stream) => stream.mock.calls).at(-1);
        render(<Chatbot closeWinChatbot={() => {}} />);
        await act(async () => {});
        fireEvent.change(screen.getByLabelText('Tin nhắn của bạn'), { target: { value: 'Bộ điều khiển A10' } });
        fireEvent.submit(screen.getByLabelText('Tin nhắn của bạn').closest('form'));
        await screen.findByText('Bộ điều khiển A10');

        const choice = {
            choice_id: '11111111-1111-1111-1111-111111111111', kind: 'model', source: 'website_qa',
            question_type: 'choose', allow_free_text: true,
            options: [{ n: 1, label: 'Astro 6AH', key: '6AH' }, { n: 2, label: 'Astro 6AV', key: '6AV' }],
        };
        await act(async () => {
            handlers[0].onChunk('Bạn dùng Astro 6AH hay Astro 6AV?');
            handlers[0].onChoice(choice);
            resolvers[0]();
        });
        const group = screen.getByRole('group', { name: 'Chọn một phương án' });
        expect(group).toBeTruthy();
        expect(screen.getByRole('button', { name: 'Khác…' })).toBeTruthy();

        fireEvent.click(screen.getByRole('button', { name: 'Astro 6AV' }));
        const [text, options] = lastCall();
        expect(text).toBe('Astro 6AV');
        expect(options.choiceRef).toEqual({ choice_id: choice.choice_id, key: '6AV' });
        await act(async () => { resolvers[1](); });
        // Lượt cũ: nút vẫn hiện nhưng đã khóa.
        expect(screen.getByRole('button', { name: 'Astro 6AH' }).disabled).toBe(true);
    });

    it('nút micro: bấm để nghe, chữ nhận được vào ô nhập (không tự gửi), bấm lần nữa để dừng', async () => {
        service.streamChatbotResponse.mockReset();
        render(<Chatbot closeWinChatbot={() => {}} />);
        const mic = await screen.findByRole('button', { name: 'Nói để nhập câu hỏi' });
        fireEvent.click(mic);
        expect(screen.getByRole('button', { name: 'Dừng nghe' }).getAttribute('aria-pressed')).toBe('true');
        act(() => {
            FakeRecognition.last.onresult({ results: [[{ transcript: 'sơ đồ đấu dây F54' }]] });
        });
        expect(screen.getByLabelText('Tin nhắn của bạn').value).toBe('sơ đồ đấu dây F54');
        fireEvent.click(screen.getByRole('button', { name: 'Dừng nghe' }));
        expect(screen.getByRole('button', { name: 'Nói để nhập câu hỏi' })).toBeTruthy();
        expect(service.streamChatbotResponse).not.toHaveBeenCalled();
    });
});

it('confirms the full follow-up and pins its version before drafting', async () => {
    const { default: ReviewActions } = await import('./ReviewActions.jsx');
    const submit = vi.fn().mockResolvedValueOnce({ question: 'F54 có mấy trục?', base_version: 3 })
        .mockResolvedValueOnce({ clarification: 'Làm rõ' });
    render(<ReviewActions drafts auth={{}} submit={submit}
        message={{ question: 'Còn F54?', historyId: 'followup', content: '4 trục' }} />);
    fireEvent.click(screen.getByText('Sửa'));
    await screen.findByText('F54 có mấy trục?');
    expect(screen.queryByRole('textbox')).toBeNull();
    fireEvent.click(screen.getByText('Sửa'));
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'Ghi rõ model' } });
    fireEvent.click(screen.getByText('Lưu và xác nhận'));
    await screen.findByText('Làm rõ');
    expect(submit.mock.calls[1][1]).toMatchObject({ confirmed_question: 'F54 có mấy trục?', confirmed_version: 3 });
});
