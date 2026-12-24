import React from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  CalendarCheck,
  CheckCircle2,
  ClipboardEdit,
  LayoutDashboard,
  LogOut,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { DiasparkSidebarLogo } from '../components/DiasparkLogo';

export default function InterviewerLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const links = [
    { to: '/interviewer/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/interviewer/assigned', label: 'Assigned Interviews', icon: CalendarCheck },
    { to: '/interviewer/evaluate', label: 'Evaluation Forms', icon: ClipboardEdit },
    { to: '/interviewer/submitted', label: 'Submitted Feedback', icon: CheckCircle2 },
  ];

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="flex min-h-screen bg-slate-50/70">
      <aside className="hidden w-64 shrink-0 border-r border-diaspark-800 bg-diaspark-900 md:flex md:flex-col">
        <div className="border-b border-white/10 px-4 py-4">
          <DiasparkSidebarLogo variant="dark" />
        </div>
        <nav className="flex-1 space-y-1 px-3 py-4">
          {links.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? 'bg-diaspark-600 text-white shadow-sm'
                    : 'text-diaspark-100 hover:bg-diaspark-800 hover:text-white'
                }`
              }
            >
              <Icon className="h-4 w-4" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-white/10 p-3">
          <div className="mb-2 rounded-lg bg-white/10 px-3 py-2">
            <p className="truncate text-xs font-semibold text-white">{user?.full_name}</p>
            <p className="truncate text-[11px] text-diaspark-200">Interviewer / Evaluator</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium text-red-200 hover:bg-red-900/60"
          >
            <LogOut className="h-4 w-4" />
            <span>Logout</span>
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-3">
          <span className="text-xs font-semibold uppercase tracking-wider text-diaspark-700">
            Diaspark Hiring — Interviewer Workspace
          </span>
          <button
            type="button"
            onClick={handleLogout}
            className="md:hidden text-xs font-medium text-red-600"
          >
            Logout
          </button>
        </header>
        <main className="flex-1 p-4 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
