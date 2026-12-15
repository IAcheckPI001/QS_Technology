import { useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useTranslation } from 'react-i18next';
import { ChevronDown } from 'lucide-react';
import mdStyles from '../components/Markdown.module.css';
import { citationNumber } from '../components/markdownCitations.js';
import styles from './Chatbot.module.css';
import { documentHref, groupSources, isVerified, sourceImages, sourceLabel, sourceNumbers, verifiedMeta } from './sourceModel.js';

const TIP_MAX_WIDTH = 240;
const THUMB_LIMIT = 3;
const OPEN_KEY = 'qs-chat-sources-open';

const readOpen = () => {
    try { return localStorage.getItem(OPEN_KEY) === '1'; } catch { return false; }
};
const saveOpen = (open) => {
    try { localStorage.setItem(OPEN_KEY, open ? '1' : '0'); } catch { /* chế độ riêng tư: bỏ qua */ }
};

/**
 * Huy hiệu tròn thay cho [S1] trong câu trả lời. Di chuột, chạm hoặc Tab vào thì hiện "tiêu đề · trang";
 * bấm thì mở tài liệu PDF đúng trang ở tab mới; nguồn không có file (câu đã duyệt) thì mở danh sách nguồn.
 */
export function Citation({ id, sources, staff = false, onActivate }) {
    const { t, i18n } = useTranslation();
    const [tip, setTip] = useState(null);
    const tipId = useId();
    const source = (sources || []).find((item) => item.source_id === id);
    const number = sourceNumbers(sources).get(id) ?? citationNumber(id);
    const label = source ? sourceLabel(source, t, staff, i18n.language) : t('chatbot.source', { id });

    // Chú thích gắn vào body (position: fixed) để không bị khung bảng hay khung tin nhắn cắt.
    const show = (event) => {
        const rect = event.currentTarget.getBoundingClientRect();
        const half = TIP_MAX_WIDTH / 2;
        const x = Math.min(Math.max(rect.left + rect.width / 2, half + 8), window.innerWidth - half - 8);
        setTip({ x, y: rect.top - 6 });
    };
    const hide = () => setTip(null);

    // Cuộn khung tin nhắn thì chú thích lệch chỗ: ẩn đi.
    useEffect(() => {
        if (!tip) return undefined;
        window.addEventListener('scroll', hide, true);
        return () => window.removeEventListener('scroll', hide, true);
    }, [tip]);

    const href = documentHref(source);
    const common = {
        className: `${mdStyles.cite} ${source && isVerified(source) ? styles.citeVerified : ''}`,
        'aria-label': `${t('chatbot.source', { id: number })}: ${label}`,
        'aria-describedby': tip ? tipId : undefined,
        onMouseEnter: show,
        onMouseLeave: hide,
        onFocus: show,
        onBlur: hide,
        onKeyDown: (event) => {
            if (event.key !== 'Escape' || !tip) return;
            event.stopPropagation();
            hide();
        },
    };

    return (
        <>
            {href ? (
                <a {...common} href={href} target="_blank" rel="noopener noreferrer" onClick={hide}>{number}</a>
            ) : (
                <button {...common} type="button" onClick={() => {
                    hide();
                    if (source) onActivate?.(id);
                }}>{number}</button>
            )}
            {tip && createPortal(
                <span id={tipId} className={styles.citeTip} role="tooltip" style={{ left: tip.x, top: tip.y, maxWidth: TIP_MAX_WIDTH }}>
                    {label}
                </span>,
                document.body,
            )}
        </>
    );
}

export default function SourceList({ sources, staff = false, focus, onOpenImage }) {
    const { t, i18n } = useTranslation();
    const [open, setOpen] = useState(readOpen);
    const [active, setActive] = useState(null);
    const listRef = useRef(null);
    const listId = useId();

    // Bấm số trích dẫn trong câu trả lời: mở danh sách, cuộn tới nguồn đó và nhấn nhẹ trong chốc lát.
    useEffect(() => {
        if (!focus) return undefined;
        setOpen(true);
        setActive(focus.id);
        const frame = window.requestAnimationFrame(() => {
            listRef.current?.querySelector(`[data-source="${focus.id}"]`)?.scrollIntoView?.({ block: 'nearest', behavior: 'smooth' });
        });
        const timer = window.setTimeout(() => setActive(null), 1600);
        return () => { window.cancelAnimationFrame(frame); window.clearTimeout(timer); };
    }, [focus]);

    if (!Array.isArray(sources) || sources.length === 0) return null;
    const groups = groupSources(sources);
    const images = sourceImages(sources);
    const toggle = () => setOpen((value) => { saveOpen(!value); return !value; });

    return (
        <div className={styles.sourceList}>
            {images.length > 0 && (
                <div className={styles.sourceImages}>
                    {images.slice(0, THUMB_LIMIT).map((image, index) => (
                        <button key={image.url} type="button" className={styles.thumbButton}
                            aria-label={t('chatbot.openImage', { title: image.caption })}
                            onClick={() => onOpenImage?.(images, index)}>
                            <img src={image.url} alt="" loading="lazy" referrerPolicy="no-referrer" />
                        </button>
                    ))}
                    {images.length > THUMB_LIMIT && (
                        <button type="button" className={`${styles.thumbButton} ${styles.thumbMore}`}
                            aria-label={t('chatbot.moreImages', { count: images.length - THUMB_LIMIT })}
                            onClick={() => onOpenImage?.(images, THUMB_LIMIT)}>
                            +{images.length - THUMB_LIMIT}
                        </button>
                    )}
                </div>
            )}
            <button type="button" className={styles.sourceToggle} aria-expanded={open} aria-controls={listId} onClick={toggle}>
                {t('chatbot.sourcesToggle', { count: groups.length })}
                <ChevronDown size={15} aria-hidden="true" className={open ? styles.chevronOpen : undefined} />
            </button>
            {open && (
                <div id={listId} ref={listRef} className={styles.sourceGroups}>
                    {groups.map((group) => (
                        <section key={group.key} className={styles.sourceGroup}>
                            {(group.verified || group.title) && (
                                <p className={`${styles.sourceGroupTitle} ${group.verified ? styles.sourceGroupVerified : ''}`}>
                                    {group.verified ? t('chatbot.sourceGroupVerified') : group.title}
                                </p>
                            )}
                            {group.items.map((item) => (
                                <p key={item.label} className={styles.sourceTitle}
                                    data-source={item.entries[0].source.source_id}
                                    data-active={item.entries.some((entry) => entry.source.source_id === active) || undefined}>
                                    {item.entries.map((entry) => (
                                        <span key={entry.number} data-source={entry.source.source_id}
                                            className={`${mdStyles.cite} ${styles.sourceChip} ${group.verified ? styles.citeVerified : ''}`}>
                                            {entry.number}
                                        </span>
                                    ))}
                                    <span>
                                        {documentHref(item.entries[0].source) ? (
                                            <a className={styles.sourceLink} href={documentHref(item.entries[0].source)}
                                                target="_blank" rel="noopener noreferrer">{item.label}</a>
                                        ) : item.label}
                                        {!group.verified && item.entries.some((entry) => entry.source.pages) && (
                                            <span className={styles.sourcePages}>
                                                {' · '}{t('chatbot.pagesPrefix')}{' '}
                                                {item.entries.filter((entry) => entry.source.pages).map((entry, index) => {
                                                    const href = documentHref(entry.source);
                                                    return (
                                                        <span key={entry.number}>
                                                            {index > 0 && ', '}
                                                            {href ? (
                                                                <a className={styles.sourceLink} href={href} target="_blank"
                                                                    rel="noopener noreferrer"
                                                                    aria-label={t('chatbot.openPage', { title: item.label, pages: entry.source.pages })}>
                                                                    {entry.source.pages}
                                                                </a>
                                                            ) : entry.source.pages}
                                                        </span>
                                                    );
                                                })}
                                            </span>
                                        )}
                                        {group.verified && (
                                            <span className={styles.sourcePages}>{' · '}{verifiedMeta(item.entries[0].source, t, staff, i18n.language)}</span>
                                        )}
                                    </span>
                                </p>
                            ))}
                        </section>
                    ))}
                </div>
            )}
        </div>
    );
}
