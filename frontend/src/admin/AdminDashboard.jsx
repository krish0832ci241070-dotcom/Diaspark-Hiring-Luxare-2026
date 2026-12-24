import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Activity,
  AlertCircle,
  ArrowRight,
  ArrowUpRight,
  BriefcaseBusiness,
  CalendarDays,
  CheckCircle2,
  ClipboardList,
  GraduationCap,
  Layers3,
  RefreshCw,
  ShieldCheck,
  Upload,
  Users,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Link } from 'react-router-dom';
import { adminSystemApi, drivesApi } from '../services/endpoints';
import { Spinner } from '../components/UI';
import { useAuth } from '../context/AuthContext';

const chartColors = {
  primary: '#0f766e',
  secondary: '#8b5cf6',
  amber: '#f59e0b',
  blue: '#3b82f6',
  green: '#16a34a',
  slate: '#94a3b8',
};

const tooltipStyle = {
  contentStyle: {
    border: '1px solid #e2e8f0',
    borderRadius: 12,
    boxShadow: '0 12px 32px rgba(15, 23, 42, .12)',
    fontSize: 12,
  },
};

const formatCount = (value) => {
  const count = Number(value);
  return Number.isFinite(count) ? count.toLocaleString() : '0';
};

const formatPercent = (value) => {
  const percentage = Number(value);
  return `${Number.isFinite(percentage) ? percentage.toFixed(1) : '0.0'}%`;
};

const formatDate = (value, options) => {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Date unavailable' : date.toLocaleDateString(undefined, options);
};

const formatRelativeTime = (value) => {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return 'Time unavailable';

  const seconds = Math.round((date.getTime() - Date.now()) / 1000);
  const formatter = new Intl.RelativeTimeFormat(undefined, { numeric: 'auto' });
  const units = [
    ['year', 31536000],
    ['month', 2592000],
    ['week', 604800],
    ['day', 86400],
    ['hour', 3600],
    ['minute', 60],
  ];

  for (const [unit, interval] of units) {
    if (Math.abs(seconds) >= interval) {
      return formatter.format(Math.round(seconds / interval), unit);
    }
  }
  return 'just now';
};

const activityLabels = {
  LOGIN: 'Signed in',
  LOGOUT: 'Signed out',
  CREATE_DRIVE: 'Created a campus drive',
  ASSIGN_STUDENTS_EXAM: 'Assigned candidates to an exam',
  PUBLISH_EXAM: 'Published an examination',
  CREATE_EMPLOYEE: 'Added an administrator',
  GOOGLE_CANDIDATE_REGISTRATION_SUBMITTED: 'Candidate registration submitted',
};

function Panel({ children, className = '' }) {
  return (
    <section className={`rounded-2xl border border-slate-200/80 bg-white shadow-sm ${className}`}>
      {children}
    </section>
  );
}

function PanelHeading({ eyebrow, title, action }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-slate-400">{eyebrow}</p>
        <h2 className="mt-1 text-base font-bold tracking-tight text-slate-900">{title}</h2>
      </div>
      {action}
    </div>
  );
}

function MetricCard({ label, value, note, icon: Icon, tone }) {
  const tones = {
    teal: 'bg-teal-50 text-teal-700 ring-teal-100',
    violet: 'bg-violet-50 text-violet-700 ring-violet-100',
    amber: 'bg-amber-50 text-amber-700 ring-amber-100',
    blue: 'bg-blue-50 text-blue-700 ring-blue-100',
    green: 'bg-emerald-50 text-emerald-700 ring-emerald-100',
    slate: 'bg-slate-100 text-slate-700 ring-slate-200',
  };

  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm transition duration-200 hover:-translate-y-0.5 hover:shadow-md sm:p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-xs font-medium text-slate-500">{label}</p>
          <p className="mt-3 text-2xl font-bold tracking-tight text-slate-950 sm:text-3xl">{value}</p>
        </div>
        <span className={`rounded-xl p-2.5 ring-1 ${tones[tone]}`}>
          <Icon className="h-5 w-5" />
        </span>
      </div>
      <p className="mt-3 text-xs text-slate-500">{note}</p>
    </div>
  );
}

function AnalyticsPanel({ trend }) {
  const [range, setRange] = useState('30');
  const visibleTrend = range === 'all' ? trend : trend.slice(-Number(range));

  return (
    <Panel className="p-5 sm:p-6">
      <PanelHeading
        eyebrow="Recruitment activity"
        title="Registrations & exam assignments"
        action={
          <div className="flex rounded-lg bg-slate-100 p-1" aria-label="Chart date range">
            {[
              ['7', '7D'],
              ['30', '30D'],
              ['all', 'All'],
            ].map(([value, label]) => (
              <button
                key={value}
                type="button"
                onClick={() => setRange(value)}
                aria-pressed={range === value}
                className={`rounded-md px-2.5 py-1.5 text-xs font-semibold transition ${
                  range === value
                    ? 'bg-white text-teal-800 shadow-sm'
                    : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        }
      />
      <div className="mt-5 flex flex-wrap gap-x-5 gap-y-2 text-xs">
        <span className="inline-flex items-center gap-2 font-medium text-slate-600">
          <span className="h-2.5 w-2.5 rounded-full bg-teal-600" />
          Candidate registrations
        </span>
        <span className="inline-flex items-center gap-2 font-medium text-slate-600">
          <span className="h-2.5 w-2.5 rounded-full bg-violet-500" />
          Exam assignments
        </span>
      </div>
      {visibleTrend.length ? (
        <div className="mt-3 h-64 min-w-0">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={visibleTrend} margin={{ top: 12, right: 8, bottom: 0, left: -20 }}>
              <defs>
                <linearGradient id="registrationFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={chartColors.primary} stopOpacity={0.2} />
                  <stop offset="95%" stopColor={chartColors.primary} stopOpacity={0} />
                </linearGradient>
                <linearGradient id="assignmentFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={chartColors.secondary} stopOpacity={0.16} />
                  <stop offset="95%" stopColor={chartColors.secondary} stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="#eef2f6" strokeDasharray="4 5" vertical={false} />
              <XAxis
                dataKey="date"
                tickFormatter={(value) => formatDate(`${value}T00:00:00`, { month: 'short', day: 'numeric' })}
                tick={{ fill: '#94a3b8', fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                minTickGap={28}
              />
              <YAxis allowDecimals={false} tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
              <Tooltip
                {...tooltipStyle}
                labelFormatter={(value) => formatDate(`${value}T00:00:00`, { dateStyle: 'medium' })}
              />
              <Area
                type="monotone"
                dataKey="registrations"
                name="Registrations"
                stroke={chartColors.primary}
                strokeWidth={2.5}
                fill="url(#registrationFill)"
                activeDot={{ r: 4, strokeWidth: 0 }}
              />
              <Area
                type="monotone"
                dataKey="exam_assignments"
                name="Exam assignments"
                stroke={chartColors.secondary}
                strokeWidth={2.5}
                fill="url(#assignmentFill)"
                activeDot={{ r: 4, strokeWidth: 0 }}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="mt-5 flex h-64 items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-4 text-center text-sm text-slate-500">
          Registration and assignment activity will appear here.
        </div>
      )}
    </Panel>
  );
}

function ExamStatusPanel({ kpis }) {
  const statuses = [
    { name: 'Pending', value: Number(kpis.pending_examinations) || 0, color: chartColors.amber },
    { name: 'In progress', value: Number(kpis.ongoing_examinations) || 0, color: chartColors.blue },
    { name: 'Submitted', value: Number(kpis.submitted_examinations) || 0, color: chartColors.primary },
  ];
  const chartData = statuses.filter((status) => status.value > 0);
  const total = statuses.reduce((sum, status) => sum + status.value, 0);

  return (
    <Panel className="p-5 sm:p-6">
      <PanelHeading eyebrow="Assessment pipeline" title="Exam assignment status" />
      {total ? (
        <>
          <div className="relative mx-auto mt-3 h-52 max-w-[240px]">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={chartData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={62}
                  outerRadius={84}
                  paddingAngle={4}
                  stroke="none"
                >
                  {chartData.map((item) => <Cell key={item.name} fill={item.color} />)}
                </Pie>
                <Tooltip {...tooltipStyle} />
              </PieChart>
            </ResponsiveContainer>
            <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-3xl font-bold tracking-tight text-slate-900">{formatCount(total)}</span>
              <span className="mt-1 text-xs text-slate-500">assignments</span>
            </div>
          </div>
          <div className="mt-2 space-y-3">
            {statuses.map((status) => (
              <div key={status.name} className="flex items-center justify-between gap-3 text-sm">
                <span className="inline-flex items-center gap-2 text-slate-600">
                  <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: status.color }} />
                  {status.name}
                </span>
                <span className="font-semibold tabular-nums text-slate-900">{formatCount(status.value)}</span>
              </div>
            ))}
          </div>
        </>
      ) : (
        <div className="mt-5 flex h-64 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-4 text-center">
          <ClipboardList className="h-7 w-7 text-slate-300" />
          <p className="mt-3 text-sm font-medium text-slate-700">No exam assignments yet</p>
          <p className="mt-1 text-xs text-slate-500">Assignment activity will be summarized here.</p>
        </div>
      )}
    </Panel>
  );
}

function DriveParticipationPanel({ drives }) {
  const participation = [...drives]
    .sort((first, second) => (Number(second.students) || 0) - (Number(first.students) || 0))
    .slice(0, 6);

  return (
    <Panel className="p-5 sm:p-6">
      <PanelHeading eyebrow="Campus recruitment" title="Drive participation" />
      {participation.some((drive) => Number(drive.students) > 0) ? (
        <div className="mt-5 h-60 min-w-0">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={participation} margin={{ top: 8, right: 4, bottom: 0, left: -18 }}>
              <CartesianGrid stroke="#eef2f6" strokeDasharray="4 5" vertical={false} />
              <XAxis
                dataKey="drive"
                tick={{ fill: '#94a3b8', fontSize: 10 }}
                axisLine={false}
                tickLine={false}
                interval={0}
              />
              <YAxis allowDecimals={false} tick={{ fill: '#94a3b8', fontSize: 10 }} axisLine={false} tickLine={false} />
              <Tooltip {...tooltipStyle} />
              <Bar dataKey="students" name="Candidates" fill={chartColors.primary} radius={[6, 6, 0, 0]} maxBarSize={42} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="mt-5 flex h-60 items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-4 text-center text-sm text-slate-500">
          Candidate participation will appear when registrations are available.
        </div>
      )}
    </Panel>
  );
}

function CollegePerformancePanel({ colleges }) {
  const topColleges = [...colleges]
    .sort((first, second) => (Number(second.avg_percentage) || 0) - (Number(first.avg_percentage) || 0))
    .slice(0, 6);

  return (
    <Panel className="p-5 sm:p-6">
      <PanelHeading eyebrow="Candidate outcomes" title="College average score" />
      {topColleges.length ? (
        <div className="mt-5 space-y-4">
          {topColleges.map((college, index) => {
            const score = Math.max(0, Math.min(100, Number(college.avg_percentage) || 0));
            const color = [chartColors.primary, chartColors.secondary, chartColors.blue, chartColors.amber][index % 4];
            return (
              <div key={college.college}>
                <div className="mb-1.5 flex items-center justify-between gap-3 text-sm">
                  <span className="truncate font-medium text-slate-700">{college.college}</span>
                  <span className="shrink-0 font-semibold tabular-nums text-slate-900">{formatPercent(college.avg_percentage)}</span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                  <div className="h-full rounded-full transition-all" style={{ width: `${score}%`, backgroundColor: color }} />
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="mt-5 flex h-60 items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-4 text-center text-sm text-slate-500">
          College scores will appear after exam results are evaluated.
        </div>
      )}
    </Panel>
  );
}

function UpcomingDrivesPanel({ drives, error }) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const upcoming = drives
    .map((drive) => ({ ...drive, parsedDate: new Date(`${drive.drive_date}T00:00:00`) }))
    .filter((drive) => drive.is_active && !Number.isNaN(drive.parsedDate.getTime()) && drive.parsedDate >= today)
    .sort((first, second) => first.parsedDate - second.parsedDate)
    .slice(0, 4);

  return (
    <Panel className="p-5 sm:p-6">
      <PanelHeading
        eyebrow="What's next"
        title="Upcoming campus drives"
        action={
          <Link to="/admin/drives" className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:text-teal-900">
            All drives <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        }
      />
      {error ? (
        <p role="status" className="mt-5 rounded-xl bg-amber-50 p-3 text-sm text-amber-800">{error}</p>
      ) : upcoming.length ? (
        <div className="mt-4 divide-y divide-slate-100">
          {upcoming.map((drive) => (
            <div key={drive.id} className="flex items-center gap-3 py-3 first:pt-0 last:pb-0">
              <div className="flex h-12 w-12 shrink-0 flex-col items-center justify-center rounded-xl bg-teal-50 text-teal-800">
                <span className="text-base font-bold leading-none">{drive.parsedDate.toLocaleDateString(undefined, { day: '2-digit' })}</span>
                <span className="mt-1 text-[10px] font-semibold uppercase">{drive.parsedDate.toLocaleDateString(undefined, { month: 'short' })}</span>
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold text-slate-800">{drive.title}</p>
                <p className="mt-1 truncate text-xs text-slate-500">{drive.location || drive.drive_code || 'Campus drive'}</p>
              </div>
              <span className="hidden shrink-0 text-xs font-medium text-slate-400 sm:block">
                {formatDate(drive.drive_date, { year: 'numeric' })}
              </span>
            </div>
          ))}
        </div>
      ) : (
        <div className="mt-5 flex min-h-32 items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-4 text-center text-sm text-slate-500">
          No upcoming active drives. Create a drive to plan your next recruitment event.
        </div>
      )}
    </Panel>
  );
}

function RecentActivityPanel({ logs, error }) {
  return (
    <Panel className="p-5 sm:p-6">
      <PanelHeading
        eyebrow="Audit trail"
        title="Recent activity"
        action={
          <Link to="/admin/audit-logs" className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:text-teal-900">
            View logs <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        }
      />
      {error ? (
        <p role="status" className="mt-5 rounded-xl bg-amber-50 p-3 text-sm text-amber-800">{error}</p>
      ) : logs.length ? (
        <div className="mt-4 divide-y divide-slate-100">
          {logs.slice(0, 5).map((log, index) => (
            <div key={log.id || `${log.action}-${log.created_at}-${index}`} className="flex items-start gap-3 py-3 first:pt-0 last:pb-0">
              <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-600">
                <Activity className="h-4 w-4" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium text-slate-800">
                  {activityLabels[log.action] || (log.action || 'Activity').toLowerCase().replace(/_/g, ' ')}
                </p>
                <p className="mt-1 truncate text-xs text-slate-500">{log.actor_email || 'System'}{log.entity_type ? ` · ${log.entity_type}` : ''}</p>
              </div>
              <span className="shrink-0 text-[11px] text-slate-400">{formatRelativeTime(log.created_at)}</span>
            </div>
          ))}
        </div>
      ) : (
        <div className="mt-5 flex min-h-32 items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-4 text-center text-sm text-slate-500">
          Administrative activity will appear here.
        </div>
      )}
    </Panel>
  );
}

export default function AdminDashboard() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [drives, setDrives] = useState([]);
  const [logs, setLogs] = useState([]);
  const [driveId, setDriveId] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [analyticsError, setAnalyticsError] = useState('');
  const [drivesError, setDrivesError] = useState('');
  const [activityError, setActivityError] = useState('');

  const isRecruitmentAdmin = user?.role === 'SUPER_ADMIN' || user?.role === 'HR_ADMIN';

  const loadAnalytics = useCallback(async (isRefresh = false) => {
    if (isRefresh) setRefreshing(true);
    else setLoading(true);
    setAnalyticsError('');

    if (startDate && endDate && startDate > endDate) {
      setAnalyticsError('The start date must be on or before the end date.');
      setLoading(false);
      setRefreshing(false);
      return;
    }

    try {
      const response = await adminSystemApi.analytics({
        drive_id: driveId || undefined,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
      });
      setData(response.data);
    } catch (error) {
      setAnalyticsError(error.response?.data?.detail || 'Dashboard analytics could not be loaded. Please try again.');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [driveId, endDate, startDate]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  useEffect(() => {
    let active = true;

    if (!isRecruitmentAdmin) {
      return () => {
        active = false;
      };
    }

    drivesApi.list()
      .then((response) => {
        if (active) setDrives(response.data || []);
      })
      .catch((error) => {
        if (active) setDrivesError(error.response?.data?.detail || 'Unable to load campus drives.');
      });

    adminSystemApi.auditLogs()
      .then((response) => {
        if (active) setLogs(response.data || []);
      })
      .catch((error) => {
        if (active) setActivityError(error.response?.data?.detail || 'Unable to load recent activity.');
      });

    return () => {
      active = false;
    };
  }, [isRecruitmentAdmin]);

  const kpis = data?.kpis || {};
  const charts = data?.charts || {};
  const trend = charts.recruitment_trend || [];
  const driveData = charts.drive_participation || [];
  const collegePerformance = charts.college_performance || [];
  const evaluatedCount = (Number(kpis.passed_students) || 0) + (Number(kpis.failed_students) || 0);
  const passRate = evaluatedCount ? ((Number(kpis.passed_students) || 0) / evaluatedCount) * 100 : 0;
  const assignedCount =
    (Number(kpis.pending_examinations) || 0) +
    (Number(kpis.ongoing_examinations) || 0) +
    (Number(kpis.submitted_examinations) || 0);

  const metrics = useMemo(() => [
    {
      label: 'Candidates',
      value: formatCount(kpis.total_students),
      note: 'Registered on the platform',
      icon: Users,
      tone: 'teal',
    },
    {
      label: 'Examinations',
      value: formatCount(kpis.total_examinations),
      note: isRecruitmentAdmin ? 'Created in the system' : 'Assigned to your scope',
      icon: ClipboardList,
      tone: 'violet',
    },
    {
      label: 'Active drives',
      value: formatCount(kpis.active_drives),
      note: `${formatCount(kpis.total_colleges)} active colleges`,
      icon: BriefcaseBusiness,
      tone: 'amber',
    },
    {
      label: 'In progress',
      value: formatCount(kpis.ongoing_examinations),
      note: 'Candidates taking an exam',
      icon: Activity,
      tone: 'blue',
    },
    {
      label: 'Exam submissions',
      value: formatCount(kpis.submitted_examinations),
      note: `${formatCount(assignedCount)} total assignments`,
      icon: CheckCircle2,
      tone: 'green',
    },
    {
      label: 'Pass rate',
      value: formatPercent(passRate),
      note: `${formatCount(evaluatedCount)} results evaluated`,
      icon: GraduationCap,
      tone: 'slate',
    },
  ], [assignedCount, evaluatedCount, isRecruitmentAdmin, kpis.active_drives, kpis.ongoing_examinations, kpis.submitted_examinations, kpis.total_colleges, kpis.total_examinations, kpis.total_students, passRate]);

  const clearFilters = () => {
    setDriveId('');
    setStartDate('');
    setEndDate('');
  };

  if (loading && !data && !analyticsError) {
    return <Spinner label="Loading recruitment overview…" />;
  }

  const greetingHour = new Date().getHours();
  const greeting = greetingHour < 12 ? 'Good morning' : greetingHour < 17 ? 'Good afternoon' : 'Good evening';
  const firstName = user?.full_name?.trim().split(/\s+/)[0] || 'Admin';

  return (
    <div className="mx-auto max-w-[1600px] space-y-6 pb-6">
      <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-diaspark-950 via-diaspark-900 to-slate-900 p-6 text-white shadow-xl sm:p-8">
        <div aria-hidden="true" className="absolute -right-14 -top-20 h-64 w-64 rounded-full bg-teal-300/10 blur-3xl" />
        <div aria-hidden="true" className="absolute bottom-[-5rem] right-1/3 h-48 w-48 rounded-full bg-emerald-300/10 blur-3xl" />
        <div className="relative flex flex-col gap-6 xl:flex-row xl:items-end xl:justify-between">
          <div>
            <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1.5 text-[11px] font-semibold text-emerald-100">
              <ShieldCheck className="h-3.5 w-3.5" />
              RECRUITMENT OPERATIONS
            </div>
            <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
              {greeting}, {firstName}
            </h1>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-emerald-100/80 sm:text-base">
              A clear view of your candidates, examinations, campus drives, and outcomes.
            </p>
            <p className="mt-4 inline-flex items-center gap-2 text-xs text-emerald-100/70">
              <CalendarDays className="h-4 w-4" />
              {new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })}
              <span className="ml-1 inline-flex items-center gap-1.5 rounded-full bg-emerald-400/15 px-2.5 py-1 font-medium text-emerald-100">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-300" />
                Admin overview
              </span>
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            {isRecruitmentAdmin && (
              <Link
                to="/admin/students"
                className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/10 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-white/15 focus:outline-none focus:ring-2 focus:ring-white/60"
              >
                <Upload className="h-4 w-4" />
                Import candidates
              </Link>
            )}
            <Link
              to="/admin/exams"
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-300 px-4 py-2.5 text-sm font-bold text-diaspark-950 shadow-lg shadow-black/10 transition hover:bg-emerald-200 focus:outline-none focus:ring-2 focus:ring-white/70"
            >
              <Layers3 className="h-4 w-4" />
              Manage examinations
            </Link>
            {isRecruitmentAdmin && (
              <Link
                to="/admin/reports"
                className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-transparent px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-white/10 focus:outline-none focus:ring-2 focus:ring-white/60"
              >
                Excel reports
                <ArrowRight className="h-4 w-4" />
              </Link>
            )}
          </div>
        </div>
      </section>

      <Panel className="p-4 sm:p-5">
        <div className="flex flex-col gap-3 xl:flex-row xl:items-end xl:justify-between">
          <div>
            <p className="text-sm font-semibold text-slate-900">Analytics filters</p>
            <p className="mt-1 text-xs text-slate-500">
              Refine results by {isRecruitmentAdmin ? 'campus drive and ' : ''}evaluation date.
            </p>
          </div>
          <div className="flex flex-wrap items-end gap-3">
            {isRecruitmentAdmin && (
              <label className="grid gap-1.5 text-xs font-medium text-slate-600">
                Campus drive
                <select
                  value={driveId}
                  onChange={(event) => setDriveId(event.target.value)}
                  className="min-w-44 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 outline-none transition focus:border-teal-500 focus:ring-2 focus:ring-teal-100"
                >
                  <option value="">All drives</option>
                  {drives.map((drive) => <option key={drive.id} value={drive.id}>{drive.title}</option>)}
                </select>
              </label>
            )}
            <label className="grid gap-1.5 text-xs font-medium text-slate-600">
              From
              <input
                type="date"
                value={startDate}
                onChange={(event) => setStartDate(event.target.value)}
                className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 outline-none transition focus:border-teal-500 focus:ring-2 focus:ring-teal-100"
              />
            </label>
            <label className="grid gap-1.5 text-xs font-medium text-slate-600">
              To
              <input
                type="date"
                value={endDate}
                onChange={(event) => setEndDate(event.target.value)}
                className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 outline-none transition focus:border-teal-500 focus:ring-2 focus:ring-teal-100"
              />
            </label>
            {(driveId || startDate || endDate) && (
              <button type="button" onClick={clearFilters} className="rounded-lg px-3 py-2 text-sm font-semibold text-slate-500 hover:bg-slate-100 hover:text-slate-800">
                Clear
              </button>
            )}
            <button
              type="button"
              onClick={() => void loadAnalytics(true)}
              disabled={refreshing}
              className="inline-flex items-center gap-2 rounded-lg bg-teal-800 px-3.5 py-2 text-sm font-semibold text-white transition hover:bg-teal-900 disabled:cursor-not-allowed disabled:opacity-60"
            >
              <RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
        </div>
      </Panel>

      {analyticsError && (
        <div role="alert" className="flex items-start gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{analyticsError}</span>
        </div>
      )}

      <section aria-label="Recruitment metrics" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-6">
        {metrics.map((metric) => <MetricCard key={metric.label} {...metric} />)}
      </section>

      <section className="grid gap-5 xl:grid-cols-5">
        <div className="xl:col-span-3">
          <AnalyticsPanel trend={trend} />
        </div>
        <div className="xl:col-span-2">
          <ExamStatusPanel kpis={kpis} />
        </div>
      </section>

      <section className="grid gap-5 lg:grid-cols-2">
        <DriveParticipationPanel drives={driveData} />
        <CollegePerformancePanel colleges={collegePerformance} />
      </section>

      {isRecruitmentAdmin && (
        <section className="grid gap-5 xl:grid-cols-2">
          <UpcomingDrivesPanel drives={drives} error={drivesError} />
          <RecentActivityPanel logs={logs} error={activityError} />
        </section>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-teal-100 bg-teal-50/70 px-4 py-3.5">
        <div className="flex items-center gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-white text-teal-700 shadow-sm">
            <ArrowUpRight className="h-4 w-4" />
          </span>
          <div>
            <p className="text-sm font-semibold text-slate-800">Keep your hiring pipeline moving</p>
            <p className="mt-0.5 text-xs text-slate-500">Review candidate progress and follow up on pending assignments.</p>
          </div>
        </div>
        <Link to="/admin/results" className="inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold text-teal-800 transition hover:bg-white">
          Review results <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
    </div>
  );
}
