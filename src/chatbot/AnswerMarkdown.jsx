import { memo, useState } from 'react';
import { useTranslation } from 'react-i18next';
import Markdown from '../components/Markdown.jsx';
import { hasManyCitations } from '../components/markdownCitations.js';
import { Citation } from './SourceList.jsx';
import { comparisonTable } from './comparison.js';
import styles from './Chatbot.module.css';

// Giữ nguyên các nút trích dẫn khi mở nguồn hoặc gõ tin tiếp theo. Nếu dựng lại
// Markdown, nút dưới con trỏ nhận mouseenter lần nữa và bật lại chú thích vừa đóng.
const AnswerMarkdown = memo(function AnswerMarkdown({ text, sources, staff, messageId, setSourceFocus, onNavigate, navigateOrigin }) {
    const { t } = useTranslation();
    const [expanded, setExpanded] = useState(false);
    const compact = hasManyCitations(text);
    const display = staff ? comparisonTable(text) : text;

    const comparison = /^\| *Tiêu chí *\|[^|\n]+\|[^|\n]+\| *$/im.test(display);

    return <>
        <Markdown className={comparison ? `qs-chat-answer ${styles.comparison}` : "qs-chat-answer"} text={display} onNavigate={onNavigate} navigateOrigin={navigateOrigin}
            renderCitation={(id) => compact && !expanded ? null : (
                <Citation key={id} id={id} sources={sources} staff={staff}
                    onActivate={(sourceId) => setSourceFocus({ messageId, id: sourceId, at: Date.now() })} />
            )} />
        {compact && (
            <button type="button" className={styles.sourceToggle} aria-pressed={expanded}
                onClick={() => setExpanded(!expanded)}>
                {t(expanded ? 'chatbot.hideCitations' : 'chatbot.showCitations')}
            </button>
        )}
    </>;
});

export default AnswerMarkdown;
