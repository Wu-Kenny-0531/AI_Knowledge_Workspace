import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  BackgroundVariant,
  type Node,
  type Edge,
  type NodeProps,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { RefreshCw, AlertTriangle, Network } from 'lucide-react';
import { getResultGraph } from '../api/client';
import type { GraphData, GraphNode as ApiGraphNode } from '../api/client';

// ─── Props ────────────────────────────────────────────────────────────────────
interface KnowledgeGraphViewProps {
  resultId: string;
  onChunkClick?: (chunkId: string, filename: string, pageNumber: number | null) => void;
}

// ─── Custom Node Components ───────────────────────────────────────────────────

const TopicNode: React.FC<NodeProps> = ({ data }) => (
  <div className="px-5 py-3 rounded-2xl bg-indigo-600 text-white shadow-lg border-2 border-indigo-400 min-w-[160px] max-w-[260px] text-center">
    <div className="text-[11px] font-bold uppercase tracking-widest opacity-75 mb-1">研究主題</div>
    <div className="text-sm font-bold leading-snug">{String(data.label)}</div>
  </div>
);

const FindingNode: React.FC<NodeProps> = ({ data }) => {
  const citIdx = data.citation_index as number | undefined;
  const page = data.page_number as number | null | undefined;
  const fname = data.filename as string | null | undefined;
  return (
    <div className="px-4 py-3 rounded-xl bg-white shadow-md border border-indigo-100 hover:border-indigo-400 hover:shadow-lg transition-all min-w-[160px] max-w-[240px] cursor-pointer">
      {citIdx !== undefined && (
        <span className="inline-block text-[10px] font-bold text-indigo-600 bg-indigo-50 border border-indigo-200 rounded px-1.5 py-0.5 mb-1.5">
          [{citIdx}]
        </span>
      )}
      <div className="text-xs text-slate-800 leading-snug font-medium line-clamp-3">{String(data.label).replace(/^\[\d+\]\s*/, '')}</div>
      {(fname || page) && (
        <div className="mt-1.5 text-[10px] text-slate-400 truncate">
          {fname && <span>{fname}</span>}
          {page && <span className="ml-1 font-semibold text-indigo-500">p.{page}</span>}
        </div>
      )}
    </div>
  );
};

const ContradictionNode: React.FC<NodeProps> = ({ data }) => (
  <div className="px-4 py-3 rounded-xl bg-rose-50 shadow-md border border-rose-200 hover:border-rose-400 transition-all min-w-[160px] max-w-[240px]">
    <div className="text-[10px] font-bold text-rose-700 uppercase tracking-wider mb-1">⚠️ 矛盾觀點</div>
    <div className="text-xs text-rose-900 leading-snug line-clamp-3">{String(data.label).replace(/^⚠️\s*/, '')}</div>
  </div>
);

const GapNode: React.FC<NodeProps> = ({ data }) => (
  <div className="px-4 py-3 rounded-xl bg-amber-50 shadow-md border border-amber-200 hover:border-amber-400 transition-all min-w-[160px] max-w-[240px]">
    <div className="text-[10px] font-bold text-amber-700 uppercase tracking-wider mb-1">❓ 資訊缺口</div>
    <div className="text-xs text-amber-900 leading-snug line-clamp-3">{String(data.label).replace(/^❓\s*/, '')}</div>
  </div>
);

const RecommendationNode: React.FC<NodeProps> = ({ data }) => (
  <div className="px-4 py-3 rounded-xl bg-emerald-50 shadow-md border border-emerald-200 hover:border-emerald-400 transition-all min-w-[160px] max-w-[240px]">
    <div className="text-[10px] font-bold text-emerald-700 uppercase tracking-wider mb-1">💡 行動建議</div>
    <div className="text-xs text-emerald-900 leading-snug line-clamp-3">{String(data.label).replace(/^💡\s*/, '')}</div>
  </div>
);

const nodeTypes = {
  topic: TopicNode,
  finding: FindingNode,
  contradiction: ContradictionNode,
  gap: GapNode,
  recommendation: RecommendationNode,
};

// ─── Auto-layout (radial / tier-based) ───────────────────────────────────────

const NODE_W = 220;
const NODE_H = 110;
const H_GAP = 60;
const V_GAP = 80;

function autoLayout(apiNodes: ApiGraphNode[]): Node[] {
  // Separate by type
  const root = apiNodes.find((n) => n.type === 'topic');
  const findings = apiNodes.filter((n) => n.type === 'finding');
  const contradictions = apiNodes.filter((n) => n.type === 'contradiction');
  const gaps = apiNodes.filter((n) => n.type === 'gap');
  const recs = apiNodes.filter((n) => n.type === 'recommendation');

  const rfNodes: Node[] = [];

  // Root centered at top
  if (root) {
    rfNodes.push({
      id: root.id,
      type: root.type,
      position: { x: 0, y: 0 },
      data: { ...root.data, label: root.label },
    });
  }

  // Helper: lay out a column of nodes starting at (startX, startY)
  const layoutColumn = (
    items: ApiGraphNode[],
    startX: number,
    startY: number,
  ) => {
    items.forEach((n, i) => {
      rfNodes.push({
        id: n.id,
        type: n.type,
        position: { x: startX, y: startY + i * (NODE_H + H_GAP) },
        data: { ...n.data, label: n.label },
      });
    });
  };

  // Distribute columns horizontally
  const groups = [findings, contradictions, gaps, recs].filter((g) => g.length > 0);
  const totalW = groups.length * (NODE_W + V_GAP);
  let xCursor = -totalW / 2;

  groups.forEach((group) => {
    const colHeight = group.length * (NODE_H + H_GAP);
    layoutColumn(group, xCursor, 180);
    xCursor += NODE_W + V_GAP;
    void colHeight; // suppress unused var warning
  });

  return rfNodes;
}

// ─── Main Component ───────────────────────────────────────────────────────────

export const KnowledgeGraphView: React.FC<KnowledgeGraphViewProps> = ({
  resultId,
  onChunkClick,
}) => {
  const [rawData, setRawData] = useState<GraphData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);

  // Fetch graph data
  useEffect(() => {
    if (!resultId) return;
    setLoading(true);
    setError(null);
    getResultGraph(resultId)
      .then((data) => {
        setRawData(data);
      })
      .catch((e) => {
        console.error('Graph fetch error:', e);
        setError('無法載入知識圖譜，請確認後端服務正常運行。');
      })
      .finally(() => setLoading(false));
  }, [resultId]);

  // Convert to ReactFlow format when raw data arrives
  useEffect(() => {
    if (!rawData) return;

    const rfNodes = autoLayout(rawData.nodes);
    const rfEdges: Edge[] = rawData.edges.map((e) => ({
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.label || undefined,
      type: 'smoothstep',
      style: { stroke: '#94a3b8', strokeWidth: 1.5 },
      labelStyle: { fontSize: 10, fill: '#64748b' },
      labelBgStyle: { fill: '#f8fafc', fillOpacity: 0.9 },
    }));

    setNodes(rfNodes);
    setEdges(rfEdges);
  }, [rawData, setNodes, setEdges]);

  // Click handler
  const handleNodeClick = useCallback(
    (_: React.MouseEvent, node: Node) => {
      const d = node.data as Record<string, unknown>;
      if (node.type === 'finding' && d.chunk_id && onChunkClick) {
        onChunkClick(
          String(d.chunk_id),
          String(d.filename ?? '文件'),
          typeof d.page_number === 'number' ? d.page_number : null,
        );
      }
    },
    [onChunkClick],
  );

  // Node count badge colours
  const stats = useMemo(() => {
    if (!rawData) return null;
    return {
      findings: rawData.nodes.filter((n) => n.type === 'finding').length,
      contradictions: rawData.nodes.filter((n) => n.type === 'contradiction').length,
      gaps: rawData.nodes.filter((n) => n.type === 'gap').length,
      recs: rawData.nodes.filter((n) => n.type === 'recommendation').length,
    };
  }, [rawData]);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-[520px] bg-slate-50 rounded-xl border border-slate-200">
        <RefreshCw className="w-7 h-7 animate-spin text-indigo-500 mb-3" />
        <p className="text-sm text-slate-500">正在生成知識圖譜...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center h-[520px] bg-rose-50 rounded-xl border border-rose-200 text-center px-6">
        <AlertTriangle className="w-8 h-8 text-rose-400 mb-3" />
        <p className="text-sm font-semibold text-rose-700 mb-1">載入失敗</p>
        <p className="text-xs text-rose-600">{error}</p>
      </div>
    );
  }

  if (!rawData || rawData.nodes.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-[520px] bg-slate-50 rounded-xl border border-slate-200 text-center px-6">
        <Network className="w-10 h-10 text-slate-300 mb-3" />
        <p className="text-sm font-semibold text-slate-600 mb-1">尚無知識圖譜資料</p>
        <p className="text-xs text-slate-400">請先完成一次研究分析任務，再查看此圖譜。</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {/* Legend / Stats Bar */}
      {stats && (
        <div className="flex flex-wrap gap-2 text-xs">
          <span className="inline-flex items-center gap-1 px-2.5 py-1 bg-indigo-600 text-white rounded-full font-semibold">
            🎯 研究核心 ×1
          </span>
          {stats.findings > 0 && (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 bg-indigo-50 text-indigo-700 border border-indigo-200 rounded-full font-semibold">
              📄 引用依據 ×{stats.findings}
            </span>
          )}
          {stats.contradictions > 0 && (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 bg-rose-50 text-rose-700 border border-rose-200 rounded-full font-semibold">
              ⚠️ 矛盾觀點 ×{stats.contradictions}
            </span>
          )}
          {stats.gaps > 0 && (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 bg-amber-50 text-amber-700 border border-amber-200 rounded-full font-semibold">
              ❓ 資訊缺口 ×{stats.gaps}
            </span>
          )}
          {stats.recs > 0 && (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-full font-semibold">
              💡 行動建議 ×{stats.recs}
            </span>
          )}
          <span className="ml-auto text-slate-400 self-center">點擊藍色節點可查看原始段落</span>
        </div>
      )}

      {/* React Flow Canvas */}
      <div className="h-[560px] rounded-xl border border-slate-200 overflow-hidden bg-slate-50 shadow-xs">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onNodeClick={handleNodeClick}
          nodeTypes={nodeTypes}
          fitView
          fitViewOptions={{ padding: 0.25 }}
          minZoom={0.3}
          maxZoom={2}
          attributionPosition="bottom-right"
        >
          <Background variant={BackgroundVariant.Dots} gap={20} size={1} color="#e2e8f0" />
          <Controls showInteractive={false} className="rounded-lg shadow-xs" />
          <MiniMap
            nodeStrokeWidth={2}
            nodeColor={(n) => {
              const t = (n.data as Record<string, unknown>).node_type as string;
              const colorMap: Record<string, string> = {
                topic: '#4f46e5',
                finding: '#c7d2fe',
                contradiction: '#fecaca',
                gap: '#fde68a',
                recommendation: '#a7f3d0',
              };
              return colorMap[t] ?? '#e2e8f0';
            }}
            maskColor="rgba(241,245,249,0.6)"
            className="rounded-lg border border-slate-200 shadow-xs"
          />
        </ReactFlow>
      </div>
    </div>
  );
};
