import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  Award,
  Building2,
  CalendarClock,
  ClipboardCheck,
  FileSpreadsheet,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Shield,
  UserCog,
  Users,
  Briefcase,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { DiasparkSidebarLogo } from '../components/DiasparkLogo';

export default function AdminLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const role = user?.role;
  const isAdminOrSuper = role === 'SUPER_ADMIN' || role === 'HR_ADMIN';

  const navItems = [
    { to: '/admin/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    ...(isAdminOrSuper
      ? [
          { to: '/admin/students', label: 'User Management', icon: Users },
          { to: '/admin/colleges', label: 'Colleges', icon: Building2 },
          { to: '/admin/drives', label: 'Campus Drives', icon: Briefcase },
        ]
      : []),
    ...(role === 'SUPER_ADMIN'
      ? [{ to: '/admin/employees', label: 'Admin Management', icon: UserCog }]
      : []),
    { to: '/admin/exams', label: 'Exam Management', icon: ClipboardCheck },
    { to: '/admin/security', label: 'Proctoring Settings', icon: Shield },
    { to: '/admin/results', label: 'Results', icon: Award },
    ...(isAdminOrSuper
      ? [
          { to: '/admin/live-monitoring', label: 'Proctoring Management', icon: Activity },
          { to: '/admin/reports', label: 'Excel Reports', icon: FileSpreadsheet },
          { to: '/admin/interviews', label: 'Interview Management', icon: CalendarClock },
          { to: '/admin/audit-logs', label: 'Audit Logs', icon: FileText },
        ]
      : []),
  ];

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const sidebarContent = (
    <div className="flex h-full flex-col border-r border-diaspark-800 bg-diaspark-900">
      <div className="border-b border-white/10 px-4 py-4">
        <DiasparkSidebarLogo variant="dark" />
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                isActive
                  ? 'bg-diaspark-600 text-white shadow-sm'
                  : 'text-diaspark-100 hover:bg-diaspark-800 hover:text-white'
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span className="truncate">{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-white/10 p-3">
        <div className="mb-2 rounded-lg bg-white/10 px-3 py-2">
          <p className="truncate text-xs font-semibold text-white">{user?.full_name}</p>
          <p className="truncate text-[11px] text-diaspark-200">
            {user?.role === 'SUPER_ADMIN'
              ? 'Super Admin'
              : user?.role === 'EXAMINER'
              ? 'Examiner'
              : 'Admin / HR'}
          </p>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium text-red-200 hover:bg-red-900/60 transition"
        >
          <LogOut className="h-4 w-4" />
          <span>Logout</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="admin-layout flex bg-slate-50/70">
      {/* Desktop Sidebar */}
      <aside className="hidden h-full w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-64">{sidebarContent}</div>
          <div
            className="flex-1 bg-slate-900/40"
            onClick={() => setMobileOpen(false)}
          />
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(!mobileOpen)}
              className="rounded-lg p-1.5 text-slate-600 hover:bg-diaspark-50 lg:hidden"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <span className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-diaspark-700">
              <span className="h-2 w-2 rounded-full bg-diaspark-600" />
              Diaspark Pvt. Ltd. — Recruitment Administration
            </span>
          </div>
          <div className="text-xs text-slate-500 hidden sm:block">{user?.email}</div>
        </header>

        <main className="min-h-0 flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
