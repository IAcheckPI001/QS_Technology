import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { ChevronLeft, ChevronRight, ExternalLink, X, ZoomIn, ZoomOut } from 'lucide-react';
import styles from './Chatbot.module.css';

const ZOOMS = [1, 1.75, 2.5, 3.5];
const SWIPE_PX = 50;

/**
 * Xem ảnh tài liệu ngay trong khung chat thay cho mở tab mới. Phóng to bằng nút, nháy đúp hoặc Ctrl + lăn chuột;
 * khi đã phóng to thì kéo thanh cuộn hoặc vuốt để xem phần khác. Mũi tên hoặc vuốt ngang khi chưa phóng to để đổi ảnh.
 */
export default function ImageViewer({ images, index: startIndex = 0, onClose }) {
    const { t } = useTranslation();
    const [index, setIndex] = useState(startIndex);
    const [zoom, setZoom] = useState(0);
    const closeRef = useRef(null);
    const stageRef = useRef(null);
    const touch = useRef(null);
    const total = images.length;
    const image = images[index];

    const go = (step) => {
        setIndex((current) => (current + step + total) % total);
        setZoom(0);
    };
    const zoomBy = (step) => setZoom((current) => Math.min(Math.max(current + step, 0), ZOOMS.length - 1));

    useEffect(() => {
        const previous = document.activeElement;
        closeRef.current?.focus();
        return () => previous?.focus?.();
    }, []);

    // Bắt ở pha capture để Esc chỉ đóng trình xem, không đóng cả widget.
    useEffect(() => {
        const onKey = (event) => {
            if (event.key === 'Escape') { event.stopPropagation(); onClose(); }
            else if (event.key === 'ArrowLeft' && total > 1) go(-1);
            else if (event.key === 'ArrowRight' && total > 1) go(1);
            else if (event.key === '+' || event.key === '=') zoomBy(1);
            else if (event.key === '-') zoomBy(-1);
        };
        window.addEventListener('keydown', onKey, true);
        return () => window.removeEventListener('keydown', onKey, true);
    });

    const onTouchStart = (event) => {
        touch.current = event.touches.length === 1 ? event.touches[0].clientX : null;
    };
    const onTouchEnd = (event) => {
        const start = touch.current;
        touch.current = null;
        if (start === null || zoom > 0 || total < 2) return;
        const dx = event.changedTouches[0].clientX - start;
        if (Math.abs(dx) > SWIPE_PX) go(dx < 0 ? 1 : -1);
    };
    // Ctrl + lăn chuột (và chụm trên touchpad) phóng to ảnh thay vì cả trang: cần listener không passive.
    useEffect(() => {
        const stage = stageRef.current;
        if (!stage) return undefined;
        const onWheel = (event) => {
            if (!event.ctrlKey) return;
            event.preventDefault();
            const step = event.deltaY < 0 ? 1 : -1;
            setZoom((current) => Math.min(Math.max(current + step, 0), ZOOMS.length - 1));
        };
        stage.addEventListener('wheel', onWheel, { passive: false });
        return () => stage.removeEventListener('wheel', onWheel);
    }, []);

    if (!image) return null;
    return (
        <div className={styles.viewer} role="dialog" aria-modal="true" aria-label={t('chatbot.viewer.label')}>
            <div className={styles.viewerBar}>
                <span className={styles.viewerCaption}>{image.caption}</span>
                {total > 1 && <span className={styles.viewerCount}>{t('chatbot.viewer.count', { index: index + 1, total })}</span>}
                <button ref={closeRef} type="button" className={styles.viewerButton} aria-label={t('chatbot.viewer.close')} onClick={onClose}>
                    <X size={18} aria-hidden="true" />
                </button>
            </div>
            <div ref={stageRef} className={`${styles.viewerStage} ${zoom > 0 ? styles.viewerZoomed : ''}`}
                onTouchStart={onTouchStart} onTouchEnd={onTouchEnd}>
                <img src={image.url} alt={image.caption} referrerPolicy="no-referrer"
                    style={zoom > 0 ? { width: `${ZOOMS[zoom] * 100}%`, maxWidth: 'none', maxHeight: 'none' } : undefined}
                    onDoubleClick={() => setZoom((current) => (current > 0 ? 0 : 1))} />
            </div>
            <div className={styles.viewerBar}>
                {total > 1 && (
                    <button type="button" className={styles.viewerButton} aria-label={t('chatbot.viewer.prev')} onClick={() => go(-1)}>
                        <ChevronLeft size={18} aria-hidden="true" />
                    </button>
                )}
                <button type="button" className={styles.viewerButton} aria-label={t('chatbot.viewer.zoomOut')}
                    disabled={zoom === 0} onClick={() => zoomBy(-1)}>
                    <ZoomOut size={18} aria-hidden="true" />
                </button>
                <button type="button" className={styles.viewerButton} aria-label={t('chatbot.viewer.zoomIn')}
                    disabled={zoom === ZOOMS.length - 1} onClick={() => zoomBy(1)}>
                    <ZoomIn size={18} aria-hidden="true" />
                </button>
                <a className={styles.viewerLink} href={image.url} target="_blank" rel="noopener noreferrer">
                    <ExternalLink size={15} aria-hidden="true" />{t('chatbot.viewer.original')}
                </a>
                {total > 1 && (
                    <button type="button" className={styles.viewerButton} aria-label={t('chatbot.viewer.next')} onClick={() => go(1)}>
                        <ChevronRight size={18} aria-hidden="true" />
                    </button>
                )}
            </div>
        </div>
    );
}
