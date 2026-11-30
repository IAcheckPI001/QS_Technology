// Icon và màu theo loại bước (kind của span), dùng chung cho sơ đồ và chi tiết bước.
// Tách khỏi TraceGraph.jsx để màn Diễn biến không phải tải thư viện sơ đồ chỉ vì icon.

import { Bot, Database, Globe, Layers, Sparkles, Wrench, Zap } from 'lucide-react';
import styles from './traceGraph.module.css';

export const KIND_ICON = { server: Zap, db: Database, stage: Layers, internal: Bot, llm: Sparkles, embedding: Sparkles, tool: Wrench, http: Globe };

export function kindIcon(kind) {
  return KIND_ICON[kind] || Layers;
}

export function kindClass(kind) {
  return styles[`kind_${kind}`] || styles.kind_internal;
}
