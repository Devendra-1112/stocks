import React from 'react';
import { Shield, Layers, BarChart2 } from 'lucide-react';

interface DepthItem {
  price: number;
  qty: number;
  orders: number;
}

interface OrderBookProps {
  bids: DepthItem[];
  asks: DepthItem[];
  totalBuyQty: number;
  totalSellQty: number;
  upperCircuit: number;
  lowerCircuit: number;
  deliveryPct: number;
  turnoverCr: number;
  avgPrice: number;
  tradesCount: number;
}

export default function OrderBookPanel({
  bids,
  asks,
  totalBuyQty,
  totalSellQty,
  upperCircuit,
  lowerCircuit,
  deliveryPct,
  turnoverCr,
  avgPrice,
  tradesCount
}: OrderBookProps) {
  const maxBidQty = Math.max(...bids.map(b => b.qty), 1);
  const maxAskQty = Math.max(...asks.map(a => a.qty), 1);

  return (
    <div className="space-y-4 font-sans text-xs">
      
      {/* 5-Level Market Depth Table Header */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-2">
        <span className="font-bold text-slate-200 uppercase tracking-wider flex items-center gap-1.5">
          <Layers className="w-3.5 h-3.5 text-violet-400" />
          5-Level Market Depth (Order Book)
        </span>
        <span className="text-[10px] text-emerald-400 font-semibold bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
          Live Ticks
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2 bg-slate-950 p-2.5 rounded-xl border border-slate-800">
        
        {/* BUY DEPTH (BIDS) */}
        <div>
          <div className="flex justify-between text-[10px] font-bold text-slate-400 border-b border-slate-800 pb-1 mb-1.5">
            <span>BID ORDERS</span>
            <span>QTY</span>
            <span>PRICE</span>
          </div>

          <div className="space-y-1">
            {bids.slice(0, 5).map((b, idx) => {
              const widthPct = (b.qty / maxBidQty) * 100;
              return (
                <div key={idx} className="relative flex justify-between items-center py-0.5 text-[11px] font-mono overflow-hidden">
                  <div 
                    className="absolute right-0 top-0 bottom-0 bg-blue-500/10 rounded transition-all duration-300 pointer-events-none" 
                    style={{ width: `${widthPct}%` }}
                  />
                  <span className="text-slate-400 relative z-10">{b.orders}</span>
                  <span className="text-slate-300 font-semibold relative z-10">{b.qty.toLocaleString()}</span>
                  <span className="text-blue-400 font-bold relative z-10">₹{b.price.toFixed(2)}</span>
                </div>
              );
            })}
          </div>

          <div className="flex justify-between items-center text-[11px] font-bold text-blue-400 border-t border-slate-800 pt-1.5 mt-1.5">
            <span>Total Bids</span>
            <span>{totalBuyQty.toLocaleString()}</span>
          </div>
        </div>

        {/* SELL DEPTH (ASKS) */}
        <div>
          <div className="flex justify-between text-[10px] font-bold text-slate-400 border-b border-slate-800 pb-1 mb-1.5">
            <span>PRICE</span>
            <span>QTY</span>
            <span>ASK ORDERS</span>
          </div>

          <div className="space-y-1">
            {asks.slice(0, 5).map((a, idx) => {
              const widthPct = (a.qty / maxAskQty) * 100;
              return (
                <div key={idx} className="relative flex justify-between items-center py-0.5 text-[11px] font-mono overflow-hidden">
                  <div 
                    className="absolute left-0 top-0 bottom-0 bg-red-500/10 rounded transition-all duration-300 pointer-events-none" 
                    style={{ width: `${widthPct}%` }}
                  />
                  <span className="text-red-400 font-bold relative z-10">₹{a.price.toFixed(2)}</span>
                  <span className="text-slate-300 font-semibold relative z-10">{a.qty.toLocaleString()}</span>
                  <span className="text-slate-400 relative z-10">{a.orders}</span>
                </div>
              );
            })}
          </div>

          <div className="flex justify-between items-center text-[11px] font-bold text-red-400 border-t border-slate-800 pt-1.5 mt-1.5">
            <span>Total Asks</span>
            <span>{totalSellQty.toLocaleString()}</span>
          </div>
        </div>

      </div>

      {/* Circuit Limits & Delivery Stats Cards */}
      <div className="grid grid-cols-2 gap-2 text-[11px]">
        <div className="bg-slate-900/80 p-2.5 rounded-xl border border-slate-800 space-y-1">
          <span className="text-slate-400 text-[10px] uppercase font-bold tracking-wider">Upper Circuit (+10%)</span>
          <div className="text-emerald-400 font-extrabold text-sm">₹{upperCircuit.toFixed(2)}</div>
        </div>

        <div className="bg-slate-900/80 p-2.5 rounded-xl border border-slate-800 space-y-1">
          <span className="text-slate-400 text-[10px] uppercase font-bold tracking-wider">Lower Circuit (-10%)</span>
          <div className="text-red-400 font-extrabold text-sm">₹{lowerCircuit.toFixed(2)}</div>
        </div>
      </div>

      <div className="bg-slate-900/60 p-3 rounded-xl border border-slate-800 grid grid-cols-2 gap-3 text-slate-300">
        <div>
          <span className="text-slate-500 text-[10px] uppercase font-bold block">Delivery %</span>
          <span className="font-extrabold text-amber-400 text-sm">{deliveryPct}%</span>
        </div>
        <div>
          <span className="text-slate-500 text-[10px] uppercase font-bold block">Turnover</span>
          <span className="font-extrabold text-slate-200 text-sm">₹{turnoverCr} Cr</span>
        </div>
        <div>
          <span className="text-slate-500 text-[10px] uppercase font-bold block">Avg Price</span>
          <span className="font-semibold text-slate-300">₹{avgPrice.toFixed(2)}</span>
        </div>
        <div>
          <span className="text-slate-500 text-[10px] uppercase font-bold block">Total Trades</span>
          <span className="font-semibold text-slate-300">{tradesCount.toLocaleString()}</span>
        </div>
      </div>

    </div>
  );
}
