import { useTranslation } from 'react-i18next';
import styles from './Chatbot.module.css';

// D-017: nút cho các phương án khi bot hỏi lại (event SSE `choice` hoặc `choice` của lịch sử).
// Chỉ nhóm của lượt bot cuối được bấm; lượt cũ hiện dạng đã khóa (server cũng coi nút cũ là hết hạn).
function ChoiceButtons({ choice, active, onPick, onOther }) {
    const { t } = useTranslation();
    if (!choice?.options?.length) return null;
    return (
        <div className={styles.choiceGroup} role="group" aria-label={t('chatbot.choiceGroup')}>
            {choice.options.map((option) => (
                <button
                    key={option.key}
                    type="button"
                    className={styles.choiceButton}
                    disabled={!active}
                    onClick={() => onPick(option)}
                >
                    {option.label}
                </button>
            ))}
            {choice.allow_free_text !== false && (
                <button type="button" className={`${styles.choiceButton} ${styles.choiceOther}`} disabled={!active} onClick={onOther}>
                    {t('chatbot.choiceOther')}
                </button>
            )}
        </div>
    );
}

export default ChoiceButtons;
