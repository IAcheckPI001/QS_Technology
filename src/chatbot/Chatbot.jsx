import { memo, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { ImagePlus, LoaderCircle, Mic, Send, Square, X } from 'lucide-react';
import Markdown from '../components/Markdown.jsx';
import SourceList, { Citation } from './SourceList.jsx';
import ImageViewer from './ImageViewer.jsx';
import ChoiceButtons from './ChoiceButtons.jsx';
import ReviewActions from './ReviewActions.jsx';
import ActivityTimeline from './activity/ActivityTimeline.jsx';
import { applyStatus, guessLanguage } from './activity/activityModel.js';
import { useSpeechInput } from './useSpeechInput.js';
import { useWidgetTiming } from './useWidgetTiming.js';
import { useTranslation } from 'react-i18next';
import { getWidgetHistory, reviewCrmAnswer, streamChatbotResponse, streamCrmChatbotResponse } from '../services/chatbot.service.js';
import styles from './Chatbot.module.css';

const MAX_REQUEST_LENGTH = 1500;
const INPUT_MAX_HEIGHT = 132;
// Kiểm thử kênh CRM: VITE_CHATBOT_CHANNEL=crm gửi qua /api/chat/crm với user_id mẫu.
const IS_CRM_TEST = import.meta.env.VITE_CHATBOT_CHANNEL === 'crm';
const CRM_TEST_USER_ID = import.meta.env.VITE_CRM_TEST_USER_ID || 'employee_test_001';
// Token CRM kiểm thử: VITE_* bị đóng gói vào bundle trình duyệt, chỉ dùng ở môi trường kiểm thử.
const CRM_TEST_TOKEN = import.meta.env.VITE_CRM_TEST_TOKEN || undefined;
// Gửi ảnh (WU-17 đợt 3A): CHỈ có giao diện, backend chưa nhận ảnh → sau cờ, mặc định tắt (TR-16).
// Ảnh chỉ hiện trong khung chat của trình duyệt, KHÔNG được gửi lên máy chủ.
const IMAGE_INPUT_ENABLED = import.meta.env.VITE_CHAT_IMAGE_INPUT === 'true';
const IMAGE_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
const IMAGE_MAX_BYTES = 5 * 1024 * 1024;
const IMAGE_MAX_COUNT = 3;

function makeMessageId() {
    return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random()}`;
}

// Giữ nguyên các nút trích dẫn khi mở nguồn hoặc gõ tin tiếp theo. Nếu dựng lại
// Markdown, nút dưới con trỏ nhận mouseenter lần nữa và bật lại chú thích vừa đóng.
const AnswerMarkdown = memo(function AnswerMarkdown({ text, sources, staff, messageId, setSourceFocus, onNavigate,
    navigateOrigin }) {
    return <Markdown className="qs-chat-answer" text={text} onNavigate={onNavigate} navigateOrigin={navigateOrigin}
        renderCitation={(id) => (
        <Citation key={id} id={id} sources={sources} staff={staff}
            onActivate={(sourceId) => setSourceFocus({ messageId, id: sourceId, at: Date.now() })} />
    )} />;
});

function Chatbot({ closeWinChatbot, hidden = false, onSendingChange, crmAuth, trial, toolbar,
    reviewRole = 'staff', drafts = false, showQueue = trial?.showQueue, onNavigate, navigateOrigin }) {
    const { t, i18n } = useTranslation();
    const [messages, setMessages] = useState(() => trial?.session.messages ?? []);
    const session = trial?.session;
    const legacyCrm = IS_CRM_TEST && !toolbar;
    useEffect(() => {
        if (session) session.messages = messages;
    }, [messages, session]);
    const [text, setText] = useState('');
    const [isSending, setIsSending] = useState(false);
    const [requestError, setRequestError] = useState('');
    const [attachments, setAttachments] = useState([]);
    const [attachError, setAttachError] = useState('');
    const [sourceFocus, setSourceFocus] = useState(null);
    const [viewer, setViewer] = useState(null);
    // Nhân viên CRM thấy ai duyệt câu đã xác nhận; khách website chỉ thấy nhãn chung.
    const staff = Boolean(crmAuth || trial?.submit);
    const messageListRef = useRef(null);
    const startTiming = useWidgetTiming(messageListRef, messages.at(-1), hidden || showQueue);
    const activeControllerRef = useRef(null);
    const endOfMessagesRef = useRef(null);
    const fileInputRef = useRef(null);
    const messageInputRef = useRef(null);
    const objectUrlsRef = useRef([]);
    const speech = useSpeechInput({
        lang: String(i18n?.language || '').startsWith('en') ? 'en-US' : 'vi-VN',
        onText: (value) => setText(value.slice(0, MAX_REQUEST_LENGTH)),
    });

    useEffect(() => {
        // widget-backend trả hội thoại hiện tại theo cookie; chưa có thì messages rỗng.
        // Lịch sử này là của kênh website nên bỏ qua khi kiểm thử CRM.
        if (legacyCrm || crmAuth || session) return undefined;
        const controller = new AbortController();
        getWidgetHistory({ signal: controller.signal })
            .then((history) => {
                if (controller.signal.aborted) return;
                const restoredMessages = history.messages.flatMap((item) => {
                    const entries = [{ id: `${item.id}-query`, role: 'user', content: item.query_origin }];
                    if (item.answer) {
                        // cited_sources (WU-17 đợt 2): tiêu đề, trang và ảnh ký mới của nguồn đã trích dẫn.
                        entries.push({
                            id: `${item.id}-answer`,
                            role: 'assistant',
                            content: item.answer,
                            sources: Array.isArray(item.cited_sources) ? item.cited_sources : undefined,
                            // D-017: nút chọn của lượt; chỉ lượt cuối bấm được.
                            choice: item.choice || undefined,
                        });
                    }
                    return entries;
                });
                // Khách có thể đã gửi tin trước khi lịch sử tải xong: ghép lịch sử vào trước, không ghi đè.
                setMessages((current) => [...restoredMessages, ...current]);
            })
            .catch(() => {
                if (controller.signal.aborted) return;
                setRequestError(t('chatbot.historyError', { defaultValue: 'Không thể tải lịch sử hội thoại.' }));
            });

        return () => controller.abort();
    }, [t, crmAuth, session, legacyCrm]);

    useEffect(() => {
        if (!crmAuth) return undefined;
        const controller = new AbortController();
        reviewCrmAnswer(crmAuth, { action: 'status', history_ids: [] }, controller.signal).then((rows) => {
            if (controller.signal.aborted) return;
            setMessages((current) => [
                ...rows.filter((row) => !current.some((m) => m.historyId === row.history_id)).flatMap((row) => [
                    { id: row.history_id + '-query', role: 'user', content: row.question },
                    { id: row.history_id, role: 'assistant', content: row.original, historyId: row.history_id, review: row },
                ]),
                ...current,
            ]);
        }).catch(() => {
            if (!controller.signal.aborted) setRequestError(t('chatbot.reviewError'));
        });
        return () => controller.abort();
    }, [crmAuth, t]);

    // Một lần kiểm tra cho cả phiên. Không đặt isSending khi gửi hoặc chờ duyệt.
    const pendingIds = messages.filter((m) => m.review?.status === 'pending').map((m) => m.historyId).join(',');
    useEffect(() => {
        if (!pendingIds || !crmAuth || hidden) return undefined;
        const controller = new AbortController();
        let delay = 5000;
        let timer;
        const poll = async () => {
            if (!document.hidden) {
                try {
                    const ids = pendingIds.split(',');
                    for (let i = 0; i < ids.length; i += 100) {
                        const rows = await reviewCrmAnswer(crmAuth, {
                            action: 'status', history_ids: ids.slice(i, i + 100),
                        }, controller.signal);
                        if (controller.signal.aborted) return;
                        const done = new Map(rows.filter((r) => r.status !== 'pending').map((r) => [r.history_id, r]));
                        if (done.size) setMessages((current) => current.map((m) => done.has(m.historyId)
                            ? { ...m, review: done.get(m.historyId) } : m));
                    }
                } catch {
                    if (!controller.signal.aborted) setRequestError(t('chatbot.reviewError'));
                }
            }
            delay = Math.min(delay * 2, 60000);
            if (!controller.signal.aborted) timer = setTimeout(poll, delay);
        };
        timer = setTimeout(poll, delay);
        return () => { clearTimeout(timer); controller.abort(); };
    }, [pendingIds, crmAuth, hidden, t]);

    // Phản hồi cho lượt cũ không được kéo người đọc xuống cuối cuộc trò chuyện.
    const lastMessage = messages.at(-1);
    useEffect(() => {
        const container = messageListRef.current;
        if (container) container.scrollTop = container.scrollHeight;
        endOfMessagesRef.current?.scrollIntoView?.({ block: 'end' });
    }, [lastMessage, messages.length]);

    useEffect(() => {
        onSendingChange?.(isSending);
    }, [isSending, onSendingChange]);

    useEffect(() => () => {
        activeControllerRef.current?.abort();
        objectUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
    }, []);

    const updateAssistant = (assistantId, update) => {
        setMessages((current) => current.map((item) => (item.id === assistantId ? update(item) : item)));
    };

    const addImages = (fileList) => {
        setAttachError('');
        const files = Array.from(fileList || []);
        const accepted = [];
        for (const file of files) {
            if (!IMAGE_TYPES.includes(file.type)) {
                setAttachError(t('chatbot.imageType'));
                continue;
            }
            if (file.size > IMAGE_MAX_BYTES) {
                setAttachError(t('chatbot.imageSize'));
                continue;
            }
            accepted.push(file);
        }
        setAttachments((current) => {
            const room = IMAGE_MAX_COUNT - current.length;
            if (accepted.length > room) setAttachError(t('chatbot.imageCount', { count: IMAGE_MAX_COUNT }));
            const added = accepted.slice(0, Math.max(room, 0)).map((file) => {
                const url = URL.createObjectURL(file);
                objectUrlsRef.current.push(url);
                return { id: makeMessageId(), name: file.name, url };
            });
            return [...current, ...added];
        });
        if (fileInputRef.current) fileInputRef.current.value = '';
    };

    const removeImage = (id) => {
        setAttachError('');
        setAttachments((current) => current.filter((item) => item.id !== id));
    };

    const toggleVoice = () => {
        if (speech.listening) speech.stop();
        else speech.start(text);
    };

    const sendMessage = (event) => {
        event.preventDefault();
        return sendText(text.trim(), { clearInput: true });
    };

    // Không gửi khi bộ gõ (Telex/VNI, IME) còn đang ghép chữ.
    const submitOnEnter = (event) => {
        if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing) return;
        event.preventDefault();
        event.currentTarget.form?.requestSubmit();
    };

    const nearLimit = text.length >= MAX_REQUEST_LENGTH * 0.8;

    // Ô nhập tự giãn theo nội dung, tối đa ~6 dòng rồi cuộn bên trong.
    useLayoutEffect(() => {
        const box = messageInputRef.current;
        if (!box) return;
        box.style.height = 'auto';
        // Khung chat đang ẩn thì không đo được (scrollHeight = 0): để CSS quyết định, đo lại khi hiện.
        if (!box.scrollHeight) return;
        box.style.height = `${Math.min(box.scrollHeight, INPUT_MAX_HEIGHT)}px`;
    }, [text, hidden, showQueue]);

    // Bấm nút của event `choice`: gửi nhãn làm text kèm choice_ref; server kiểm lại với lựa chọn đang chờ.
    const pickChoice = (choice, option) => sendText(option.label, {
        choiceRef: { choice_id: choice.choice_id, key: option.key },
    });

    const sendText = async (message, { clearInput = false, choiceRef } = {}) => {
        if (!message || isSending || message.length > MAX_REQUEST_LENGTH) return;
        if (speech.listening) speech.stop();

        setRequestError('');
        setAttachError('');
        if (clearInput) setText('');
        setIsSending(true);

        const assistantId = makeMessageId();
        if (crmAuth && !trial) startTiming(assistantId);
        const startedAt = Date.now();
        // Ngôn ngữ của dòng hoạt động theo câu hỏi (vi/en), không theo ngôn ngữ giao diện.
        const activity = { steps: [], phase: 'live', lang: guessLanguage(message), startedAt, endedAt: null };
        const images = attachments;
        setAttachments([]);
        setMessages((current) => [
            ...current,
            { id: makeMessageId(), role: 'user', content: message, images },
            { id: assistantId, role: 'assistant', content: '', activity },
        ]);

        const controller = new AbortController();
        activeControllerRef.current = controller;
        const setActivity = (update) => updateAssistant(assistantId, (item) => (
            item.activity ? { ...item, activity: update(item.activity) } : item
        ));

        try {
            const stream = trial?.stream ?? (crmAuth || legacyCrm ? streamCrmChatbotResponse : streamChatbotResponse);
            await stream(message, {
                staff: Boolean(crmAuth),
                userId: crmAuth ? crmAuth.user_id : legacyCrm ? CRM_TEST_USER_ID : undefined,
                crmAccessToken: crmAuth ? crmAuth.token : legacyCrm ? CRM_TEST_TOKEN : undefined,
                choiceRef,
                signal: controller.signal,
                onStatus: (status) => setActivity((current) => ({ ...current, steps: applyStatus(current.steps, status) })),
                onChunk: (chunk) => {
                    updateAssistant(assistantId, (item) => ({
                        ...item,
                        content: item.content + chunk,
                        // Chữ đầu tiên: thu gọn dòng hoạt động thành một dòng.
                        activity: item.activity && item.activity.phase === 'live' ? { ...item.activity, phase: 'answering' } : item.activity,
                    }));
                },
                onSources: (sources) => updateAssistant(assistantId, (item) => ({ ...item, sources })),
                onChoice: (choice) => updateAssistant(assistantId, (item) => ({ ...item, choice })),
                onDone: (done) => {
                    if ((crmAuth || trial?.submit) && done.history_id) updateAssistant(assistantId, (item) => ({
                        ...item, historyId: done.history_id, question: message, baseVersion: done.baseVersion,
                        evidence: done.evidence,
                    }));
                },
            });
            setActivity((current) => ({ ...current, phase: 'done', endedAt: Date.now() }));
        } catch (error) {
            if (!controller.signal.aborted) {
                setActivity((current) => ({ ...current, phase: 'error', endedAt: Date.now() }));
                if (error?.code === 'request_blocked' && error.message) {
                    updateAssistant(assistantId, (item) => ({ ...item, content: error.message }));
                } else {
                    setRequestError(trial?.errorText(error) || t('chatbot.sendError'));
                    setMessages((current) => current.filter((item) => (
                        item.id !== assistantId || item.content || item.activity?.steps?.length
                    )));
                }
            }
        } finally {
            if (!controller.signal.aborted) setIsSending(false);
            if (activeControllerRef.current === controller) activeControllerRef.current = null;
        }
    };

    const voiceError = speech.error === 'not-allowed' || speech.error === 'service-not-allowed'
        ? t('chatbot.voiceBlocked')
        : speech.error ? t('chatbot.voiceError') : '';

    return (
        <section
            id="home-chatbot-panel"
            className={styles.chatPanel}
            role="dialog"
            aria-label={t('chatbot.titleContent')}
            aria-hidden={hidden}
            hidden={hidden}
        >
            <header className={styles.panelHeader}>
                <div className={styles.headerIdentity}>
                    <span className={styles.statusDot} aria-hidden="true" />
                    <div>
                        <h2>{t('chatbot.titleChatbot')}</h2>
                        <p>{t('chatbot.online')}</p>
                    </div>
                </div>
                <button
                    className={styles.iconButton}
                    type="button"
                    aria-label={t('chatbot.close')}
                    onClick={closeWinChatbot}
                >
                    <X size={20} aria-hidden="true" />
                </button>
            </header>
            {toolbar?.(isSending)}

            <div className={styles.chatContent} hidden={showQueue}>
            <div className={styles.messageList} ref={messageListRef} aria-live="polite">
                {messages.length === 0 && (
                    <div className={styles.welcomeMessage}>
                        <span className={styles.QSName} aria-hidden="true">QS</span>
                        <p>{t('chatbot.description')}</p>
                    </div>
                )}

                {messages.map((message, index) => (
                    <article
                        className={message.role === 'user' ? styles.userMessage : styles.assistantMessage}
                        key={message.id}
                    >
                        {message.role === 'assistant' ? (
                            <>
                                {trial && message.baseVersion > 0 ? (
                                    <small>Đã duyệt thử · phiên bản {message.baseVersion}</small>
                                ) : message.activity && (
                                    <ActivityTimeline activity={message.activity} />
                                )}
                                {message.content ? (
                                    <>
                                        <AnswerMarkdown text={message.content} messageId={message.id}
                                            sources={message.sources} staff={staff} setSourceFocus={setSourceFocus}
                                            onNavigate={crmAuth ? onNavigate : undefined} navigateOrigin={navigateOrigin} />
                                        <SourceList
                                            sources={message.sources}
                                            staff={staff}
                                            focus={sourceFocus?.messageId === message.id ? sourceFocus : null}
                                            onOpenImage={(images, imageIndex) => setViewer({ images, index: imageIndex })}
                                        />
                                        {message.evidence !== undefined && <div className={styles.reviewResult}>
                                            {message.evidence === null ? 'Chưa đọc được nguồn.' :
                                                !message.evidence.length ? 'Không dùng kiến thức đã duyệt.' :
                                                    message.evidence.map((item) => <div key={item.question}>
                                                        Nguồn đã duyệt · v{item.version} · {item.exact ? 'Trùng câu chuẩn hóa' :
                                                            'Cosine ' + item.similarity.toFixed(3)}
                                                        <div>{item.question}</div>
                                                    </div>)}
                                        </div>}
                                        {((crmAuth && reviewRole) || trial?.submit) && message.historyId && !message.choice && (
                                            <ReviewActions
                                                auth={crmAuth}
                                                drafts={drafts}
                                                editOnly={trial?.expert || reviewRole === 'expert'}
                                                submit={trial?.submit}
                                                describeError={trial?.errorText}
                                                message={trial?.result(message) ?? message}
                                                onResult={(review) => updateAssistant(message.id, (item) => ({ ...item, review }))}
                                            />
                                        )}
                                        <ChoiceButtons
                                            choice={message.choice}
                                            active={index === messages.length - 1 && !isSending}
                                            onPick={(option) => pickChoice(message.choice, option)}
                                            onOther={() => messageInputRef.current?.focus()}
                                        />
                                    </>
                                ) : !message.activity && isSending && <span className={styles.typingIndicator}>{t('chatbot.thinking')}</span>}
                            </>
                        ) : (
                            <>
                                {message.images?.length > 0 && (
                                    <div className={styles.userImages}>
                                        {message.images.map((image) => <img key={image.id} src={image.url} alt={image.name} />)}
                                    </div>
                                )}
                                {message.content}
                            </>
                        )}
                    </article>
                ))}
                {requestError && <p className={styles.errorMessage} role="alert">{requestError}</p>}
                <div ref={endOfMessagesRef} />
            </div>

            {attachments.length > 0 && (
                <div className={styles.attachments} aria-label={t('chatbot.attachedImages')}>
                    {attachments.map((image) => (
                        <div key={image.id} className={styles.attachment}>
                            <img src={image.url} alt={image.name} />
                            <button type="button" aria-label={t('chatbot.removeImage', { name: image.name })} onClick={() => removeImage(image.id)}>
                                <X size={12} aria-hidden="true" />
                            </button>
                        </div>
                    ))}
                </div>
            )}
            {(attachError || voiceError) && <p className={styles.composerNote} role="alert">{attachError || voiceError}</p>}
            {speech.listening && <p className={styles.composerNote} role="status">{t('chatbot.listening')}</p>}

            <form className={styles.composer} onSubmit={sendMessage}>
                {IMAGE_INPUT_ENABLED && (
                    <>
                        <input
                            ref={fileInputRef}
                            className={styles.visuallyHidden}
                            type="file"
                            accept={IMAGE_TYPES.join(',')}
                            multiple
                            tabIndex={-1}
                            aria-hidden="true"
                            onChange={(event) => addImages(event.target.files)}
                        />
                        <button
                            className={styles.toolButton}
                            type="button"
                            aria-label={t('chatbot.addImage')}
                            title={t('chatbot.addImage')}
                            disabled={isSending || attachments.length >= IMAGE_MAX_COUNT}
                            onClick={() => fileInputRef.current?.click()}
                        >
                            <ImagePlus size={18} aria-hidden="true" />
                        </button>
                    </>
                )}
                <label className={styles.visuallyHidden} htmlFor="home-chatbot-input">
                    {t('chatbot.messageLabel')}
                </label>
                {/* Nhiều dòng: Enter gửi, Shift+Enter xuống dòng. Vẫn gõ được câu tiếp khi đang chờ trả lời. */}
                <textarea
                    ref={messageInputRef}
                    id="home-chatbot-input"
                    className={styles.messageInput}
                    rows={1}
                    maxLength={MAX_REQUEST_LENGTH}
                    placeholder={speech.listening ? t('chatbot.listening') : t('chatbot.placeholder')}
                    title={t('chatbot.inputHint')}
                    aria-describedby={nearLimit ? 'home-chatbot-count' : undefined}
                    value={text}
                    onChange={(event) => setText(event.target.value)}
                    onKeyDown={submitOnEnter}
                />
                {speech.supported && (
                    <button
                        className={`${styles.toolButton} ${speech.listening ? styles.listening : ''}`}
                        type="button"
                        aria-label={speech.listening ? t('chatbot.voiceStop') : t('chatbot.voice')}
                        aria-pressed={speech.listening}
                        title={speech.listening ? t('chatbot.voiceStop') : t('chatbot.voice')}
                        disabled={isSending}
                        onClick={toggleVoice}
                    >
                        {speech.listening ? <Square size={14} aria-hidden="true" /> : <Mic size={18} aria-hidden="true" />}
                    </button>
                )}
                <button
                    className={styles.sendButton}
                    type="submit"
                    aria-label={t('chatbot.send')}
                    disabled={!text.trim() || isSending}
                >
                    {isSending ? <LoaderCircle className={styles.spinningIcon} size={18} aria-hidden="true" /> : <Send size={18} aria-hidden="true" />}
                </button>
            </form>
            {nearLimit && (
                <p id="home-chatbot-count" className={styles.charCount} role="status">
                    {t('chatbot.charCount', { count: text.length, max: MAX_REQUEST_LENGTH })}
                </p>
            )}
            <p className={styles.footerNote}>{t('chatbot.footerNote')}</p>
            </div>
            {viewer && <ImageViewer images={viewer.images} index={viewer.index} onClose={() => setViewer(null)} />}
        </section>
    );
}

export default Chatbot;
