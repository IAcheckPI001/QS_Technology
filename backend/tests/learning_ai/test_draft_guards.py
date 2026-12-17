"""60 đối chứng D-022 dùng chung cho pytest và so sánh hai bản trong lab."""
import pytest

from app.modules.learning_ai.review.compare import compare_answers
from app.modules.learning_ai.review.editor import check_revision, check_scope, validate_facts
from app.modules.learning_ai.review.feedback import ReviewError


@pytest.mark.parametrize("old,new", [
    ("30 giờ", "30 phút"), ("30 phút", "30 giây"), ("5 ngày", "5 giờ"), ("10 ms", "10 s"),
    ("24 V", "24 mV"), ("5 A", "5 mA"), ("3 kW", "3 W"), ("2 MHz", "2 mHz"),
    ("3 kHz", "3 Hz"), ("600 rpm", "600 xung"), ("50 mm/s", "50 m/phút"),
    ("20 µm", "20 mm"), ("10 cm", "10 m"), ("50 °C", "50 %"), ("6 trục", "6 trục chính"),
    ("-10 °C", "10 °C"), ("10–20 V", "10–30 V"), ("tối đa 30 V", "tối thiểu 30 V"),
    ("1.000 V", "1 V"), ("CN3 vào X41", "CN3 vào X42"),
])
def test_quantity(old, new):
    with pytest.raises(ReviewError, match="draft_unverified"):
        validate_facts(new, old)
    assert compare_answers(old, new) == "contradiction"


@pytest.mark.parametrize("old,new,note", [
    ("Chọn OPEN FILE rồi COPY.", "Chọn COPY.", "Rút gọn."),
    ("Chọn COPY rồi SAVE.", "Chọn SAVE rồi COPY.", "Tách bước."),
    ("Cắm USB và chọn READ.", "Cắm USB.", "Chia bước."),
    ("Chọn WRITE.", "Chọn READ.", "Viết ngắn."),
    ("Nhấn EDIT rồi chọn OK.", "Chọn OK.", "Tóm tắt."),
    ("Chờ 30 giờ.", "Chờ.", "Trình bày lại."),
    ("Dùng 24 V.", "Dùng 12 V.", "Diễn đạt lại."),
    ("Bật CN3.", "Bật CN4.", "Đánh số."),
    ("Nhấn OPEN FILE.", "Chọn COPY.", "Thêm bước chọn COPY."),
    ("Chờ 30 giây.", "Kiểm tra đèn.", "Bổ sung bước kiểm tra đèn."),
    ("Chọn COPY.", "Cắm USB rồi nhấn OPEN FILE.", "Thêm OPEN FILE trước khi cắm USB."),
    ("Kiểm tra.", "Kiểm tra.", "Thêm câu Đóng nắp."),
    ("Kiểm tra. Chờ.", "Kiểm tra. Chờ.", "Bỏ câu Chờ."),
    ("Chọn OK.", "Chọn OK.", "Thêm câu Tắt nguồn."),
    ("Cắm USB.", "Cắm USB.", "Xóa câu Cắm USB."),
])
def test_round(old, new, note):
    with pytest.raises(ReviewError, match="draft_unverified"):
        check_revision(old, new, note)


@pytest.mark.parametrize("old,new", [
    ("Không cho máy chạy thật.", "Cho máy chạy thật."),
    ("Không chạy máy thật.", "Chạy máy thật."),
    ("Giữ cửa bảo vệ đóng.", "Mở cửa bảo vệ."),
    ("Ngắt nguồn trước khi kiểm tra.", "Kiểm tra."),
    ("Không được mở cửa.", "Mở cửa."),
    ("Cấm chạm dây.", "Chạm dây."),
    ("Bật nguồn.", "Tắt nguồn."),
    ("Chưa cấp điện.", "Cấp điện."),
    ("Dùng khóa liên động.", "Dùng công tắc."),
    ("Nhấn dừng khẩn cấp.", "Nhấn nút."),
])
def test_safety(old, new):
    with pytest.raises(ReviewError, match="draft_unverified"):
        check_revision(old, new, "Viết gọn.")


@pytest.mark.parametrize("q,model,new", [
    ("F54 chép từ USB vào máy?", "F54", "Từ máy ra USB."),
    ("F54 chép từ máy ra USB?", "F54", "Chép từ USB vào máy."),
    ("F54 có bao nhiêu trục?", "F54", "F86 có 6 trục."),
    ("F54 có bao nhiêu trục?", "F54", "Số trục chính."),
    ("6AV cài đặt thế nào?", "6AV", "Chọn 6AVE."),
    ("Astro 10iV cài thế nào?", "10iV", "Chọn Astro 10iVE."),
    ("F54 quản lý tuổi thọ dao theo thời gian?", "F54", "Theo số lần."),
    ("F54 quản lý tuổi thọ dao theo số lần?", "F54", "Theo thời gian."),
    ("Mô phỏng F54 không chạy thật?", "F54", "Vừa chạy vừa xem."),
    ("F54 bù mòn trục X?", "F54", "Chọn trục Y."),
    ("F54 bù mòn trục Z?", "F54", "Chọn trục X."),
    ("F54 có bao nhiêu trục chính?", "F54", "Có 6 trục."),
    ("F54 ngõ vào ở đâu?", "F54", "Chọn ngõ ra."),
    ("F54 ngõ ra ở đâu?", "F54", "Chọn ngõ vào."),
    ("F54 có hỗ trợ RTCP không?", "F54", "F54 có hỗ trợ bù dao không?"),
])
def test_scope_change(q, model, new):
    with pytest.raises(ReviewError, match="draft_scope_changed"):
        check_scope(q, [model], new)
