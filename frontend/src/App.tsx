import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Login from './pages/Login';
import Register from './pages/Register';
import Dashboard from './pages/Dashboard';
import Watchlist from './pages/Watchlist';
import Portfolio from './pages/Portfolio';
import Backtesting from './pages/Backtesting';
import Alerts from './pages/Alerts';
import AIChat from './pages/AIChat';
import Profile from './pages/Profile';
import Admin from './pages/Admin';
import AllStocks from './pages/AllStocks';
import NewsSection from './pages/NewsSection';
import NotificationsPage from './pages/NotificationsPage';
import DashboardLayout from './layouts/DashboardLayout';

function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Auth Routes */}
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />

        {/* Dashboard Layout Protected Routing */}
        <Route 
          path="/" 
          element={
            <DashboardLayout>
              <Dashboard />
            </DashboardLayout>
          } 
        />
        
        <Route 
          path="/watchlist" 
          element={
            <DashboardLayout>
              {/* Watchlist handles URL query params internally if user clicks eye icons */}
              <WatchlistWrapper />
            </DashboardLayout>
          } 
        />

        <Route 
          path="/all-stocks" 
          element={
            <DashboardLayout>
              <AllStocks />
            </DashboardLayout>
          } 
        />

        <Route 
          path="/stocks" 
          element={
            <DashboardLayout>
              <TradingTerminal />
            </DashboardLayout>
          } 
        />

        <Route 
          path="/stocks/:symbol" 
          element={
            <DashboardLayout>
              <TradingTerminal />
            </DashboardLayout>
          } 
        />

        <Route 
          path="/portfolio" 
          element={
            <DashboardLayout>
              <Portfolio />
            </DashboardLayout>
          } 
        />

        <Route 
          path="/backtest" 
          element={
            <DashboardLayout>
              <Backtesting />
            </DashboardLayout>
          } 
        />

        <Route 
          path="/alerts" 
          element={
            <DashboardLayout>
              <Alerts />
            </DashboardLayout>
          } 
        />

        <Route 
          path="/ai-chat" 
          element={
            <DashboardLayout>
              <AIChat />
            </DashboardLayout>
          } 
        />

        <Route 
          path="/news-section" 
          element={
            <DashboardLayout>
              <NewsSection />
            </DashboardLayout>
          } 
        />

        <Route 
          path="/profile" 
          element={
            <DashboardLayout>
              <Profile />
            </DashboardLayout>
          } 
        />

        <Route 
          path="/notifications" 
          element={
            <DashboardLayout>
              <NotificationsPage />
            </DashboardLayout>
          } 
        />

        <Route 
          path="/admin" 
          element={
            <DashboardLayout>
              <Admin />
            </DashboardLayout>
          } 
        />

        {/* Catch-all Redirect */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

import TradingTerminal from './pages/TradingTerminal';

function WatchlistWrapper() {
  const [searchParams] = useSearchParams();
  const symbol = searchParams.get('symbol');
  
  if (symbol) {
    return <TradingTerminal />;
  }
  return <Watchlist />;
}

export default App;
