// Đường dẫn tương đối của trang cha (CRM): bắt đầu bằng một `/`, không phải `//` hay `/\`,
// không có `\`, khoảng trắng hay ký tự điều khiển. Trang cha vẫn tự kiểm lại trước khi chuyển trang.
const INTERNAL_PATH = /^\/(?![/\\])[^\s\\]{0,2047}$/;

// `origin`: origin của trang cha (vd https://erp.qstcnc.com). Link tuyệt đối cùng origin đó cũng là
// link nội bộ: trả phần đường dẫn để trang cha chuyển trang bằng router, không tải lại.
export function internalPath(href, origin) {
  if (typeof href !== 'string') return null;
  if (origin && href.startsWith(origin + '/')) href = href.slice(origin.length);
  return INTERNAL_PATH.test(href) ? href : null;
}
