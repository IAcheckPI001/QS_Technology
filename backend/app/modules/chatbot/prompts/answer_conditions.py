"""Chỉ thị kiểm điều kiện trên dữ liệu CRM thử nghiệm. Không tự thêm kiến thức."""
import re

from app.util.normalize import make_casefold_view


_CHECKS = (
    (r"mô phỏng|xem đường chạy",
     "Phân biệt xem trước và xem đồng thời khi gia công. Nếu hỏi xem đồng thời, chỉ khẳng định hoặc nêu "
     "thao tác khi nguồn nói rõ hai chế độ hoạt động cùng lúc. Tên chức năng hoặc đã gửi chương trình "
     "chưa chứng minh máy đang chạy. Nếu chỉ xem trước, không hướng dẫn khởi chạy máy."),
    (r"điều tốc|đặt tốc độ|đạt tốc độ|biến tần",
     "Xác định đúng chiều tín hiệu, thiết bị gửi và nhận. Không liệt kê chân, cổng hay tham số của chức năng "
     "khác. Khi thiếu sơ đồ đúng tín hiệu, hỏi về sơ đồ gán chân hoặc phiên bản thiết bị."),
    (r"\busb\b|chép (?:bài|file|chương trình)",
     "Đối chiếu nơi lưu ban đầu và đích. Hướng chép ngược, mở tệp và sao chép dòng lệnh không thay thế "
     "quy trình chuyển tệp. Không đưa các bước chiều ngược khi chiều được hỏi thiếu căn cứ."),
    (r"điện áp|nguồn cấp|cấp nguồn|cảm biến",
     "Tách nguồn của bộ điều khiển khỏi nguồn ngoại vi và ngõ ra. Nếu thiếu thông số đúng đối tượng, "
     "không đề xuất chân cấp hay liệt kê chân nguồn của thiết bị khác."),
    (r"bù mòn|bù dao|bù chiều dài|tuổi thọ dao|cảm ứng|rtcp|\btcp\b",
     "Kiểm riêng từng điều kiện, gồm biến thể chức năng, trục, đơn vị và chế độ. Không dùng tính năng "
     "chung hoặc tên gần giống để suy ra tùy chọn chi tiết. Không mở đầu bằng đồng ý rồi mới phủ định."),
    (r"thứ tự về gốc|giới hạn mềm|xung/mm|tham số",
     "Đối chiếu đúng tên mục, chiều trục và đơn vị. Chỉ nêu giá trị suy ra nếu chỉ rõ giả thiết và "
     "phân biệt với giá trị cài đặt được tài liệu xác nhận."),
    (r"driver|báo lỗi|mã lỗi|khởi động lại|máy đứng im",
     "Tách triệu chứng khỏi nguyên nhân đã xác nhận, kiểm thiết bị phát mã. Không suy đoán mã lỗi, "
     "không khuyên bỏ qua bảo vệ."),
)
_RULES = tuple((re.compile(expr), instruction) for expr, instruction in _CHECKS)


def condition_prompt(original: str, queries: list[str]) -> str:
    text = make_casefold_view("\n".join([original, *queries]))
    relevant = [instruction for pattern, instruction in _RULES if pattern.search(text)]
    if not relevant:
        return ""
    return (
        "\nTrả lời ngắn, ưu tiên kết luận cho đúng điều kiện khách hỏi ngay câu đầu, dù khách hỏi có "
        "làm được hay hỏi cách làm. Nếu nguồn chưa xác nhận điều kiện đó, nói rõ điều còn thiếu trước, "
        "không đưa quy trình phỏng đoán. Giữ chi tiết cần thiết để kiểm tra và trích dẫn sát từng ý.\n"
        + "\n".join(relevant)
    )
