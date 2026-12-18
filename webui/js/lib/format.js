export const fmtSeconds = (s) => (s == null ? "–" : s < 10 ? s.toFixed(1) + " s" : Math.round(s) + " s");
export const fmtTokens = (n) => (n == null ? "–" : n.toLocaleString("en-IN") + " tokens");
export const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 8);

// Says if a time is Today, Yesterday or older. Used to group the chats in the sidebar.
export function dayBucket(ts) {
  const d = new Date(ts), now = new Date();
  const start = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
  const diff = Math.round((start(now) - start(d)) / 86400000);
  if (diff <= 0) return "Today";
  if (diff === 1) return "Yesterday";
  if (diff < 8) return "Previous 7 days";
  return "Earlier";
}

export const REFUSAL_PREFIX = "Insufficient documentation";
export const isRefusal = (text) => String(text || "").trim().startsWith(REFUSAL_PREFIX);
