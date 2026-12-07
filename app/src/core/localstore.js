// 本地存储：手机里唯一的数据落点（localStorage / IndexedDB 都行，这里用 localStorage）
// 不联网、不上传；退出登录时清空
const KEY = "zn_local_snapshot";

export function saveSnapshot(data) {
  const payload = {
    ...data,
    savedAt: new Date().toISOString(),
  };
  localStorage.setItem(KEY, JSON.stringify(payload));
  return payload;
}

export function loadSnapshot() {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export function clearSnapshot() {
  localStorage.removeItem(KEY);
}

export function snapshotMeta() {
  const s = loadSnapshot();
  if (!s) return null;
  return {
    savedAt: s.savedAt,
    semester: s.semester?.current || "",
    firstMonday: s.firstMonday || "",
    courses: (s.courses || []).length,
    exams: (s.exams || []).length,
    grades: (s.grades || []).length,
    levels: (s.levelExams || []).length,
  };
}
