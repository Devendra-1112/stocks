import React, { useEffect, useRef, useState } from 'react';
import { 
  createChart, 
  ColorType, 
  CandlestickSeries, 
  LineSeries, 
  AreaSeries, 
  BarSeries, 
  BaselineSeries 
} from 'lightweight-charts';
import type { IChartApi, Time } from 'lightweight-charts';
import type { IndicatorConfig } from './IndicatorConfigModal';
import type { DrawingToolType } from './DrawingToolbar';

export type ChartType = 'candlestick' | 'line' | 'area' | 'baseline' | 'heikin_ashi' | 'hollow' | 'bars';

interface ChartCanvasProps {
  symbol: string;
  chartData: any[];
  chartType: ChartType;
  interval: string;
  indicatorConfig: IndicatorConfig;
  activeDrawingTool: DrawingToolType;
  theme: 'dark' | 'light';
  gridEnabled: boolean;
  scaleType: 'regular' | 'log' | 'percentage';
  drawings: any[];
  onAddDrawing: (drawing: any) => void;
}

export default function ChartCanvas({
  symbol,
  chartData,
  chartType,
  interval,
  indicatorConfig,
  activeDrawingTool,
  theme,
  gridEnabled,
  scaleType,
  drawings,
  onAddDrawing
}: ChartCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  const [isDrawing, setIsDrawing] = useState<boolean>(false);
  const [startPoint, setStartPoint] = useState<{ x: number; y: number } | null>(null);
  const [currentPoint, setCurrentPoint] = useState<{ x: number; y: number } | null>(null);
  const [freehandPoints, setFreehandPoints] = useState<{ x: number; y: number }[]>([]);

  const parseTime = (raw: any): Time => {
    if (!raw) return '2026-01-01' as Time;
    if (typeof raw === 'number') return raw as Time;
    const str = String(raw).trim();
    if (str.includes('T') || (str.includes(' ') && str.includes(':'))) {
      const unixSecs = Math.floor(new Date(str).getTime() / 1000);
      if (!isNaN(unixSecs) && unixSecs > 0) return unixSecs as Time;
    }
    return str.split(' ')[0] as Time;
  };

  useEffect(() => {
    if (!containerRef.current || !chartData || chartData.length === 0) return;

    if (chartRef.current) {
      chartRef.current.remove();
      chartRef.current = null;
    }

    const isDark = theme === 'dark';
    const bg = isDark ? '#0b0f19' : '#ffffff';
    const textColor = isDark ? '#94a3b8' : '#334155';
    const gridColor = gridEnabled ? (isDark ? '#1e293b' : '#f1f5f9') : 'transparent';

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: bg },
        textColor: textColor,
        fontSize: 11,
      },
      grid: {
        vertLines: { color: gridColor },
        horzLines: { color: gridColor },
      },
      width: containerRef.current.clientWidth,
      height: containerRef.current.clientHeight || 520,
      rightPriceScale: {
        mode: scaleType === 'log' ? 1 : scaleType === 'percentage' ? 2 : 0,
        borderColor: isDark ? '#1e293b' : '#e2e8f0',
      },
      timeScale: {
        borderColor: isDark ? '#1e293b' : '#e2e8f0',
        timeVisible: true,
      },
    });

    chartRef.current = chart;

    // Deduplicate and Sort formatted candles strictly by time
    const candlesMap = new Map<string | number, any>();
    chartData.forEach(d => {
      const rawDate = d.Date || d.time || d.date;
      if (!rawDate) return;
      const timeVal = parseTime(rawDate);
      const open = parseFloat(d.Open ?? d.open ?? d.close ?? 0);
      const high = parseFloat(d.High ?? d.high ?? d.close ?? 0);
      const low = parseFloat(d.Low ?? d.low ?? d.close ?? 0);
      const close = parseFloat(d.Close ?? d.close ?? 0);
      const volume = parseFloat(d.Volume ?? d.volume ?? 0);

      if (isNaN(close)) return;

      candlesMap.set(timeVal, {
        time: timeVal,
        open: isNaN(open) ? close : open,
        high: isNaN(high) ? close : high,
        low: isNaN(low) ? close : low,
        close: close,
        volume: isNaN(volume) ? 0 : volume,
        raw: d
      });
    });

    const formattedCandles = Array.from(candlesMap.values()).sort((a, b) => {
      if (typeof a.time === 'number' && typeof b.time === 'number') {
        return a.time - b.time;
      }
      return String(a.time).localeCompare(String(b.time));
    });

    if (formattedCandles.length === 0) return;

    // Compute Heikin Ashi Candles if requested
    let displayCandles = formattedCandles;
    if (chartType === 'heikin_ashi') {
      const haCandles: any[] = [];
      let prevOpen = formattedCandles[0].open;
      let prevClose = formattedCandles[0].close;

      formattedCandles.forEach((c, idx) => {
        const haClose = (c.open + c.high + c.low + c.close) / 4;
        const haOpen = idx === 0 ? (c.open + c.close) / 2 : (prevOpen + prevClose) / 2;
        const haHigh = Math.max(c.high, haOpen, haClose);
        const haLow = Math.min(c.low, haOpen, haClose);
        prevOpen = haOpen;
        prevClose = haClose;

        haCandles.push({
          time: c.time,
          open: haOpen,
          high: haHigh,
          low: haLow,
          close: haClose,
          volume: c.volume,
          raw: c.raw
        });
      });
      displayCandles = haCandles;
    }

    // Build Primary Price Series based on ChartType
    let mainSeries: any;
    if (chartType === 'line') {
      mainSeries = chart.addSeries(LineSeries, { color: '#3b82f6', lineWidth: 2 });
      mainSeries.setData(displayCandles.map(c => ({ time: c.time, value: c.close })));
    } else if (chartType === 'area') {
      mainSeries = chart.addSeries(AreaSeries, {
        topColor: 'rgba(59, 130, 246, 0.4)',
        bottomColor: 'rgba(59, 130, 246, 0.0)',
        lineColor: '#3b82f6',
        lineWidth: 2,
      });
      mainSeries.setData(displayCandles.map(c => ({ time: c.time, value: c.close })));
    } else if (chartType === 'bars') {
      mainSeries = chart.addSeries(BarSeries, {
        upColor: '#10b981',
        downColor: '#ef4444',
      });
      mainSeries.setData(displayCandles);
    } else if (chartType === 'baseline') {
      const baseVal = displayCandles[0]?.close || 1000;
      mainSeries = chart.addSeries(BaselineSeries, {
        baseValue: { type: 'price', price: baseVal },
        topLineColor: '#10b981',
        bottomLineColor: '#ef4444',
      });
      mainSeries.setData(displayCandles.map(c => ({ time: c.time, value: c.close })));
    } else {
      // Candlestick / Heikin Ashi / Hollow
      mainSeries = chart.addSeries(CandlestickSeries, {
        upColor: chartType === 'hollow' ? 'transparent' : '#10b981',
        downColor: '#ef4444',
        borderUpColor: '#10b981',
        borderDownColor: '#ef4444',
        wickUpColor: '#10b981',
        wickDownColor: '#ef4444',
      });
      mainSeries.setData(displayCandles);
    }

    // Add Overlay Technical Indicators
    const getIndicatorData = (key: string) => {
      const res: any[] = [];
      formattedCandles.forEach(c => {
        const val = c.raw?.[key];
        if (val !== undefined && val !== null && !isNaN(val)) {
          res.push({ time: c.time, value: parseFloat(val) });
        }
      });
      return res;
    };

    if (indicatorConfig.ema20) {
      const s = chart.addSeries(LineSeries, { color: '#ec4899', lineWidth: 1.5, title: 'EMA 20' });
      s.setData(getIndicatorData('EMA_20'));
    }
    if (indicatorConfig.ema50) {
      const s = chart.addSeries(LineSeries, { color: '#3b82f6', lineWidth: 1.5, title: 'EMA 50' });
      s.setData(getIndicatorData('EMA_50'));
    }
    if (indicatorConfig.ema200) {
      const s = chart.addSeries(LineSeries, { color: '#f59e0b', lineWidth: 2, title: 'EMA 200' });
      s.setData(getIndicatorData('EMA_200'));
    }
    if (indicatorConfig.vwap) {
      const s = chart.addSeries(LineSeries, { color: '#8b5cf6', lineWidth: 1.5, title: 'VWAP' });
      s.setData(getIndicatorData('VWAP'));
    }
    if (indicatorConfig.bollinger) {
      const bUpper = chart.addSeries(LineSeries, { color: 'rgba(139, 92, 246, 0.4)', lineWidth: 1, title: 'BB Upper' });
      const bLower = chart.addSeries(LineSeries, { color: 'rgba(139, 92, 246, 0.4)', lineWidth: 1, title: 'BB Lower' });
      bUpper.setData(getIndicatorData('BB_High'));
      bLower.setData(getIndicatorData('BB_Low'));
    }
    if (indicatorConfig.supertrend) {
      const s = chart.addSeries(LineSeries, { color: '#10b981', lineWidth: 2, title: 'Supertrend' });
      s.setData(getIndicatorData('Supertrend'));
    }

    chart.timeScale().fitContent();

    const handleResize = () => {
      if (containerRef.current && chartRef.current) {
        chartRef.current.resize(containerRef.current.clientWidth, containerRef.current.clientHeight || 520);
      }
    };

    window.addEventListener('resize', handleResize);
    return () => {
      window.removeEventListener('resize', handleResize);
      if (chartRef.current) {
        chartRef.current.remove();
        chartRef.current = null;
      }
    };
  }, [chartData, chartType, indicatorConfig, theme, gridEnabled, scaleType]);

  // Handle Mouse Canvas Drawing Tool Interactivity
  const handleMouseDown = (e: React.MouseEvent<SVGSVGElement>) => {
    if (activeDrawingTool === 'select') return;
    const rect = svgRef.current?.getBoundingClientRect();
    if (!rect) return;
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    setIsDrawing(true);
    setStartPoint({ x, y });
    setCurrentPoint({ x, y });
    if (activeDrawingTool === 'brush') {
      setFreehandPoints([{ x, y }]);
    }
  };

  const handleMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    if (!isDrawing) return;
    const rect = svgRef.current?.getBoundingClientRect();
    if (!rect) return;
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    setCurrentPoint({ x, y });
    if (activeDrawingTool === 'brush') {
      setFreehandPoints(prev => [...prev, { x, y }]);
    }
  };

  const handleMouseUp = () => {
    if (!isDrawing || !startPoint || !currentPoint) return;

    if (activeDrawingTool !== 'select' && activeDrawingTool !== 'eraser') {
      const newDrawing = {
        type: activeDrawingTool,
        start: startPoint,
        end: currentPoint,
        points: activeDrawingTool === 'brush' ? freehandPoints : undefined,
        color: '#8b5cf6'
      };
      onAddDrawing(newDrawing);
    }

    setIsDrawing(false);
    setStartPoint(null);
    setCurrentPoint(null);
    setFreehandPoints([]);
  };

  return (
    <div className="relative w-full h-[540px] overflow-hidden rounded-xl bg-slate-950 border border-slate-800">
      {/* TradingView / Lightweight Chart Canvas */}
      <div ref={containerRef} className="w-full h-full" />

      {/* SVG Drawing Canvas Overlay */}
      <svg
        ref={svgRef}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        className={`absolute inset-0 w-full h-full ${
          activeDrawingTool !== 'select' ? 'cursor-crosshair z-20' : 'pointer-events-none z-10'
        }`}
      >
        {/* Render Saved Drawings */}
        {drawings.map((d, i) => {
          if (d.type === 'trendline' || d.type === 'ray' || d.type === 'arrow') {
            return (
              <line key={i} x1={d.start.x} y1={d.start.y} x2={d.end.x} y2={d.end.y} stroke="#8b5cf6" strokeWidth="2" />
            );
          } else if (d.type === 'horizontal') {
            return (
              <line key={i} x1="0" y1={d.start.y} x2="10000" y2={d.start.y} stroke="#ec4899" strokeWidth="1.5" strokeDasharray="4 4" />
            );
          } else if (d.type === 'vertical') {
            return (
              <line key={i} x1={d.start.x} y1="0" x2={d.start.x} y2="10000" stroke="#3b82f6" strokeWidth="1.5" strokeDasharray="4 4" />
            );
          } else if (d.type === 'rectangle') {
            const width = Math.abs(d.end.x - d.start.x);
            const height = Math.abs(d.end.y - d.start.y);
            const x = Math.min(d.start.x, d.end.x);
            const y = Math.min(d.start.y, d.end.y);
            return (
              <rect key={i} x={x} y={y} width={width} height={height} fill="rgba(139, 92, 246, 0.15)" stroke="#8b5cf6" strokeWidth="1.5" />
            );
          } else if (d.type === 'circle') {
            const rx = Math.abs(d.end.x - d.start.x) / 2;
            const ry = Math.abs(d.end.y - d.start.y) / 2;
            const cx = Math.min(d.start.x, d.end.x) + rx;
            const cy = Math.min(d.start.y, d.end.y) + ry;
            return (
              <ellipse key={i} cx={cx} cy={cy} rx={rx} ry={ry} fill="rgba(16, 185, 129, 0.15)" stroke="#10b981" strokeWidth="1.5" />
            );
          } else if (d.type === 'fibonacci') {
            const minY = Math.min(d.start.y, d.end.y);
            const maxY = Math.max(d.start.y, d.end.y);
            const diff = maxY - minY;
            const levels = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1.0];
            return (
              <g key={i}>
                {levels.map((lvl, idx) => {
                  const y = minY + diff * lvl;
                  return (
                    <g key={idx}>
                      <line x1="0" y1={y} x2="10000" y2={y} stroke="#f59e0b" strokeWidth="1" strokeDasharray="2 2" />
                      <text x="10" y={y - 3} fill="#f59e0b" fontSize="10">{(lvl * 100).toFixed(1)}%</text>
                    </g>
                  );
                })}
              </g>
            );
          }
          return null;
        })}

        {/* Live Active Drawing Drag Preview */}
        {isDrawing && startPoint && currentPoint && (
          <g>
            {activeDrawingTool === 'trendline' && (
              <line x1={startPoint.x} y1={startPoint.y} x2={currentPoint.x} y2={currentPoint.y} stroke="#a855f7" strokeWidth="2" strokeDasharray="3 3" />
            )}
            {activeDrawingTool === 'rectangle' && (
              <rect 
                x={Math.min(startPoint.x, currentPoint.x)} 
                y={Math.min(startPoint.y, currentPoint.y)} 
                width={Math.abs(currentPoint.x - startPoint.x)} 
                height={Math.abs(currentPoint.y - startPoint.y)} 
                fill="rgba(168, 85, 247, 0.2)" 
                stroke="#a855f7" 
                strokeWidth="1.5" 
              />
            )}
          </g>
        )}
      </svg>

    </div>
  );
}
