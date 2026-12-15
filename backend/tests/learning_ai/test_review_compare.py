import pytest

from app.modules.chatbot.retrieval.conditions import question_conditions
from app.modules.learning_ai.review.compare import compare_answers


@pytest.mark.parametrize(("old", "new", "expected"), [
    # Cùng nội dung sau chuẩn hóa: bỏ mã nguồn, hoa/thường, khoảng trắng, dấu cuối câu.
    ("F86 điều khiển 6 trục [S1].", "f86  điều khiển 6 trục", "same"),
    ("F86 điều khiển 6 trục.", "F86 điều khiển 6 trục!", "same"),
    # Chỉ thêm câu.
    ("Nguồn cấp 24V.", "Nguồn cấp 24V. Kiểm tra cực tính trước khi cấp nguồn.", "supplement"),
    ("- Đấu CN3 vào X41.\n- Cấp nguồn 24V.", "- Cấp nguồn 24V.\n- Đấu CN3 vào X41.", "supplement"),
    # Viết lại nhưng giữ đủ giá trị, kể cả quy đổi đơn vị.
    ("Tần số tối đa 1 kHz.", "Tần số lớn nhất là 1000 Hz.", "supplement"),
    ("Dùng nguồn 24v.", "Nguồn phải là 24 V.", "supplement"),
    ("F86 điều khiển 6 trục.", "Bộ điều khiển F86 hỗ trợ tối đa 6 trục, gồm X, Y, Z.", "supplement"),
    # Đổi hoặc mất giá trị.
    ("Nguồn cấp 24V.", "Nguồn cấp 12V.", "contradiction"),
    ("Đấu CN3 vào X41.", "Đấu vào X41.", "contradiction"),
    ("Cần reset sau khi đổi tham số.", "Không cần reset sau khi đổi tham số.", "contradiction"),
    ("Bật P01 rồi lưu.", "Tắt P01 rồi lưu.", "contradiction"),
    ("Dùng nguồn 24V.", "Dùng nguồn 24V. Không dùng 24V cho cảm biến.", "contradiction"),
    # Thận trọng: không quy đổi số thập phân dấu phẩy, không đoán mili/mega khi viết thường.
    ("Khe hở 1,5 mm.", "Khe hở 1.5 mm.", "contradiction"),
    ("Xung tối đa 2 MHz.", "Xung tối đa 2 mhz.", "contradiction"),
    # Giới hạn đã chấp nhận (D-020): đổi ý chỉ bằng lời không có dấu hiệu nào.
    ("Nên bảo trì định kỳ.", "Bảo trì là việc tùy chọn.", "supplement"),
])
def test_compare_answers(old, new, expected):
    assert compare_answers(old, new) == expected


def test_question_conditions_unchanged_after_move():
    assert question_conditions("Không bảo trì F86 24V?") == (("F86",), ("86", "24v"), ("không",))
