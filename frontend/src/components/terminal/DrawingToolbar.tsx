import React from 'react';
import { 
  MousePointer, 
  TrendingUp, 
  Minus, 
  Square, 
  Circle, 
  Type, 
  Slash, 
  Compass, 
  Eraser, 
  Undo, 
  Redo, 
  Save, 
  ArrowUpRight,
  GitCommit,
  PenTool,
  Layers,
  Trash2
} from 'lucide-react';

export type DrawingToolType = 
  | 'select'
  | 'trendline'
  | 'horizontal'
  | 'vertical'
  | 'ray'
  | 'arrow'
  | 'rectangle'
  | 'circle'
  | 'text'
  | 'fibonacci'
  | 'channel'
  | 'brush'
  | 'eraser';

interface DrawingToolbarProps {
  activeTool: DrawingToolType;
  setActiveTool: (tool: DrawingToolType) => void;
  onUndo: () => void;
  onRedo: () => void;
  onClearAll: () => void;
  onSaveDrawings: () => void;
  savedCount: number;
}

export default function DrawingToolbar({
  activeTool,
  setActiveTool,
  onUndo,
  onRedo,
  onClearAll,
  onSaveDrawings,
  savedCount
}: DrawingToolbarProps) {
  const tools: { id: DrawingToolType; label: string; icon: React.ReactNode }[] = [
    { id: 'select', label: 'Cursor / Select', icon: <MousePointer className="w-4 h-4" /> },
    { id: 'trendline', label: 'Trend Line', icon: <TrendingUp className="w-4 h-4" /> },
    { id: 'horizontal', label: 'Horizontal Line', icon: <Minus className="w-4 h-4" /> },
    { id: 'vertical', label: 'Vertical Line', icon: <Slash className="w-4 h-4 rotate-90" /> },
    { id: 'ray', label: 'Ray Line', icon: <ArrowUpRight className="w-4 h-4" /> },
    { id: 'rectangle', label: 'Rectangle Zone', icon: <Square className="w-4 h-4" /> },
    { id: 'circle', label: 'Circle / Ellipse', icon: <Circle className="w-4 h-4" /> },
    { id: 'fibonacci', label: 'Fibonacci Retracement', icon: <GitCommit className="w-4 h-4" /> },
    { id: 'channel', label: 'Parallel Channel', icon: <Layers className="w-4 h-4" /> },
    { id: 'text', label: 'Text Annotation', icon: <Type className="w-4 h-4" /> },
    { id: 'brush', label: 'Freehand Brush', icon: <PenTool className="w-4 h-4" /> },
    { id: 'eraser', label: 'Eraser', icon: <Eraser className="w-4 h-4" /> },
  ];

  return (
    <div className="flex flex-col items-center bg-slate-900/90 backdrop-blur-md border border-slate-800 rounded-xl p-1.5 space-y-1.5 shadow-2xl z-30">
      {tools.map((t) => (
        <button
          key={t.id}
          onClick={() => setActiveTool(t.id)}
          title={t.label}
          className={`p-2 rounded-lg text-xs transition-all duration-200 ${
            activeTool === t.id
              ? 'bg-violet-600 text-white shadow-lg shadow-violet-600/30 scale-105'
              : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/80'
          }`}
        >
          {t.icon}
        </button>
      ))}

      <div className="w-full h-px bg-slate-800 my-1" />

      <button
        onClick={onUndo}
        title="Undo Drawing"
        className="p-2 text-slate-400 hover:text-slate-200 hover:bg-slate-800/80 rounded-lg transition-colors"
      >
        <Undo className="w-4 h-4" />
      </button>

      <button
        onClick={onRedo}
        title="Redo Drawing"
        className="p-2 text-slate-400 hover:text-slate-200 hover:bg-slate-800/80 rounded-lg transition-colors"
      >
        <Redo className="w-4 h-4" />
      </button>

      <button
        onClick={onClearAll}
        title="Clear All Drawings"
        className="p-2 text-red-400 hover:text-red-300 hover:bg-red-500/10 rounded-lg transition-colors"
      >
        <Trash2 className="w-4 h-4" />
      </button>

      <button
        onClick={onSaveDrawings}
        title={`Save Layout Drawings (${savedCount} saved)`}
        className="p-2 text-emerald-400 hover:text-emerald-300 hover:bg-emerald-500/10 rounded-lg transition-colors relative"
      >
        <Save className="w-4 h-4" />
        {savedCount > 0 && (
          <span className="absolute -top-1 -right-1 bg-emerald-500 text-slate-950 font-bold text-[9px] w-3.5 h-3.5 rounded-full flex items-center justify-center">
            {savedCount}
          </span>
        )}
      </button>
    </div>
  );
}
