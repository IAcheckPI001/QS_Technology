// Đường dẫn tương đối của trang cha (CRM): bắt đầu bằng một `/`, không phải `//` hay `/\`,
// không có `\`, khoảng trắng hay ký tự điều khiển. Trang cha vẫn tự kiểm lại trước khi chuyển trang.
const INTERNAL_PATH = /^\/(?![/\\])[^\s\\]{0,2047}$/;

export function internalPath(href) {
  return typeof href === 'string' && INTERNAL_PATH.test(href) ? href : null;
}
