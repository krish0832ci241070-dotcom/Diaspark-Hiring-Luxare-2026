import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight, Award, BookOpen, Briefcase, CalendarClock,
  CheckCircle2, Clock, ClipboardList, Eye, GraduationCap,
  MapPin, Play, RotateCcw, ShieldCheck, Sparkles,
  Star, TrendingUp, Users, Zap, AlertTriangle,
} from 'lucide-react';
import { studentExamApi } from '../services/endpoints';
import { Spinner } from '../components/UI';
import { formatDate, formatDateTime } from '../utils/formatters';
import { useAuth } from '../context/AuthContext';

/* ── helpers ── */
const statusColor = (s) => ({
  AVAILABLE:   'bg-emerald-100 text-emerald-700 border-emerald-200',
  IN_PROGRESS: 'bg-amber-100  text-amber-700  border-amber-200',
  ASSIGNED:    'bg-blue-100   text-blue-700   border-blue-200',
  SUBMITTED:   'bg-slate-100  text-slate-600  border-slate-200',
  EXPIRED:     'bg-red-100    text-red-600    border-red-200',
  UNDER_REVIEW:'bg-purple-100 text-purple-700 border-purple-200',
  DISQUALIFIED:'bg-red-100    text-red-700    border-red-200',
}[s] || 'bg-slate-100 text-slate-600 border-slate-200');

const statusDot = (s) => ({
  AVAILABLE:   'bg-emerald-500',
  IN_PROGRESS: 'bg-amber-500 animate-pulse',
  ASSIGNED:    'bg-blue-500',
  SUBMITTED:   'bg-slate-400',
  EXPIRED:     'bg-red-500',
}[s] || 'bg-slate-400');

/* ── Progress ring ── */
function Ring({ pct, size = 64, stroke = 6, color = '#6366f1' }) {
  const r = (size - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const dash = circ * Math.min(1, Math.max(0, pct / 100));
  return (
    <svg width={size} height={size} className="-rotate-90">
      <circle cx={size/2} cy={size/2} r={r} fill="none" stroke="#e2e8f0" strokeWidth={stroke} />
      <circle cx={size/2} cy={size/2} r={r} fill="none" stroke={color} strokeWidth={stroke}
        strokeDasharray={circ} strokeDashoffset={circ - dash}
        strokeLinecap="round" style={{ transition: 'stroke-dashoffset .8s ease' }} />
    </svg>
  );
}

/* ── Stat card ── */
function StatCard({ icon: Icon, label, value, sub, gradient, ring, ringColor }) {
  return (
    <div className={`relative overflow-hidden rounded-2xl p-5 text-white shadow-lg ${gradient}`}>
      <div className="pointer-events-none absolute -right-4 -top-4 h-24 w-24 rounded-full bg-white/10" />
      <div className="pointer-events-none absolute -bottom-3 right-6 h-16 w-16 rounded-full bg-white/5" />
      <div className="relative flex items-start justify-between">
        <div>
          <span className="inline-flex items-center justify-center rounded-xl bg-white/20 p-2.5 mb-3">
            <Icon className="h-5 w-5" />
          </span>
          <p className="text-[11px] font-semibold uppercase tracking-widest text-white/70">{label}</p>
          <p className="mt-1 text-3xl font-extrabold tabular-nums">{value}</p>
          <p className="mt-1 text-[11px] text-white/60">{sub}</p>
        </div>
        {ring !== undefined && (
          <div className="relative shrink-0">
            <Ring pct={ring} size={60} stroke={5} color="rgba(255,255,255,0.9)" />
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
              <span className="text-[10px] font-bold text-white">{ring}%</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

/* ── Exam card ── */
function ExamCard({ exam }) {
  const canStart  = exam.status === 'AVAILABLE' && exam.can_start;
  const inProgress= exam.status === 'IN_PROGRESS';

  return (
    <div className="group relative overflow-hidden rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:shadow-md hover:border-indigo-200">
      {/* coloured left stripe */}
      <div className={`absolute left-0 top-0 h-full w-1 rounded-l-2xl ${
        inProgress ? 'bg-amber-400' : canStart ? 'bg-emerald-400' : 'bg-slate-200'
      }`} />

      <div className="ml-3">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-[10px] font-bold uppercase tracking-widest text-indigo-600">{exam.exam_code}</span>
              <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${statusColor(exam.status)}`}>
                <span className={`h-1.5 w-1.5 rounded-full ${statusDot(exam.status)}`} />
                {exam.status}
              </span>
            </div>
            <h3 className="mt-1 text-sm font-bold text-slate-900 leading-snug">{exam.title}</h3>
            {exam.description && <p className="mt-1 text-[11px] text-slate-500 line-clamp-1">{exam.description}</p>}
          </div>
        </div>

        <div className="mt-3 grid grid-cols-2 gap-2 rounded-xl bg-slate-50 p-3 text-[11px] text-slate-600">
          <div className="flex items-center gap-1.5">
            <Clock className="h-3.5 w-3.5 text-indigo-400" />
            <span>{exam.duration_minutes} minutes</span>
          </div>
          <div className="flex items-center gap-1.5">
            <BookOpen className="h-3.5 w-3.5 text-indigo-400" />
            <span>{exam.total_questions} questions</span>
          </div>
          <div className="col-span-2 flex items-center gap-1.5 text-slate-500">
            <CalendarClock className="h-3.5 w-3.5 text-indigo-400 shrink-0" />
            <span>Window: {formatDateTime(exam.start_window)} – {formatDateTime(exam.end_window)}</span>
          </div>
        </div>

        <div className="mt-4 flex items-center justify-between">
          <div className="flex items-center gap-1 text-[10px] text-slate-400">
            <ShieldCheck className="h-3.5 w-3.5 text-indigo-400" />
            Proctored assessment
          </div>
          {(canStart || inProgress) ? (
            <Link to={`/student/exam/${exam.exam_id}`}
              className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold text-white shadow-sm transition hover:scale-105 hover:shadow-md ${
                inProgress
                  ? 'bg-gradient-to-r from-amber-500 to-orange-500'
                  : 'bg-gradient-to-r from-indigo-600 to-purple-600'
              }`}>
              {inProgress ? <RotateCcw className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              {inProgress ? 'Resume Exam' : 'Start Exam'}
            </Link>
          ) : (
            <Link to="/student/exams"
              className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline">
              View details <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}

/* ── Interview card ── */
function InterviewCard({ iv }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm hover:shadow-md transition hover:border-indigo-200">
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 flex-col items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-purple-600 text-white shadow-sm">
          <span className="text-sm font-extrabold leading-none">{new Date(iv.scheduled_start).getDate()}</span>
          <span className="text-[8px] font-bold uppercase">{new Date(iv.scheduled_start).toLocaleDateString(undefined,{month:'short'})}</span>
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-bold text-slate-800">{iv.round_name}</p>
          <p className="text-[11px] text-slate-500">
            {new Date(iv.scheduled_start).toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'})} –
            {new Date(iv.scheduled_end).toLocaleTimeString(undefined,{hour:'2-digit',minute:'2-digit'})}
          </p>
          <div className="mt-1 flex items-center gap-2">
            <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-700">{iv.interview_type}</span>
            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">{iv.mode}</span>
          </div>
          {iv.meeting_link_or_room && (
            <p className="mt-1.5 text-[11px] text-indigo-600 font-medium truncate">{iv.meeting_link_or_room}</p>
          )}
        </div>
      </div>
    </div>
  );
}

/* ── main ── */
export default function StudentDashboard() {
  const { user } = useAuth();
  const [drive,      setDrive]      = useState(null);
  const [exams,      setExams]      = useState([]);
  const [interviews, setInterviews] = useState([]);
  const [loading,    setLoading]    = useState(true);

  useEffect(() => {
    Promise.allSettled([
      studentExamApi.myDrive(),
      studentExamApi.myExams(),
      studentExamApi.myInterviews(),
    ]).then(([dR, eR, iR]) => {
      if (dR.status === 'fulfilled') setDrive(dR.value.data);
      if (eR.status === 'fulfilled') setExams(eR.value.data || []);
      if (iR.status === 'fulfilled') setInterviews(iR.value.data || []);
    }).finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading your dashboard…" />;

  const total      = exams.length;
  const available  = exams.filter((e) => e.status === 'AVAILABLE' || e.status === 'IN_PROGRESS').length;
  const submitted  = exams.filter((e) => e.status === 'SUBMITTED').length;
  const submitPct  = total ? Math.round((submitted / total) * 100) : 0;
  const hour       = new Date().getHours();
  const greeting   = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening';
  const firstName  = user?.full_name?.split(' ')[0] || 'Candidate';

  return (
    <div className="space-y-6">

      {/* ── Hero banner ── */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-indigo-700 via-purple-700 to-pink-600 px-7 py-8 text-white shadow-xl">
        <div className="pointer-events-none absolute -right-10 -top-10 h-56 w-56 rounded-full border border-white/10" />
        <div className="pointer-events-none absolute -right-2  -top-2  h-40 w-40 rounded-full border border-white/10" />
        <div className="pointer-events-none absolute -bottom-8 left-1/4 h-40 w-40 rounded-full bg-white/5 blur-2xl" />

        <div className="relative flex flex-wrap items-center justify-between gap-5">
          <div>
            <div className="mb-2 inline-flex items-center gap-1.5 rounded-full border border-white/20 bg-white/10 px-3 py-1 text-[10px] font-bold uppercase tracking-widest text-white/80">
              <Sparkles className="h-3 w-3 text-yellow-300" /> Candidate Portal
            </div>
            <h1 className="text-2xl font-extrabold sm:text-3xl">
              {greeting}, <span className="text-yellow-300">{firstName}</span> 👋
            </h1>
            <p className="mt-1.5 text-sm text-white/70 max-w-md">
              Welcome to Diaspark Hiring. Your assessments and interview schedules are ready below.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <Link to="/student/exams"
                className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2 text-xs font-bold text-indigo-700 shadow-sm hover:bg-indigo-50 transition">
                <ClipboardList className="h-4 w-4" /> My Examinations
              </Link>
              {available > 0 && (
                <span className="inline-flex items-center gap-1.5 rounded-xl border border-white/30 bg-white/15 px-4 py-2 text-xs font-bold text-white backdrop-blur">
                  <Zap className="h-3.5 w-3.5 text-yellow-300" /> {available} exam{available > 1 ? 's' : ''} ready to start
                </span>
              )}
            </div>
          </div>

          {/* avatar + ring */}
          <div className="hidden items-center justify-center md:flex">
            <div className="relative">
              <Ring pct={submitPct} size={110} stroke={7} color="rgba(253,224,71,0.9)" />
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                <GraduationCap className="h-8 w-8 text-yellow-300" />
                <span className="mt-0.5 text-xs font-bold text-white">{submitPct}%</span>
                <span className="text-[9px] text-white/60">done</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* ── KPI stat cards ── */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard icon={ClipboardList} label="Total Exams"       value={total}
          sub="assigned to you"
          gradient="bg-gradient-to-br from-indigo-600 to-indigo-800" ring={submitPct} />
        <StatCard icon={Zap}           label="Ready to Start"    value={available}
          sub="available now"
          gradient="bg-gradient-to-br from-emerald-500 to-teal-700" />
        <StatCard icon={CheckCircle2}  label="Submitted"         value={submitted}
          sub="completed exams"
          gradient="bg-gradient-to-br from-purple-600 to-pink-600" />
        <StatCard icon={CalendarClock} label="Interviews"        value={interviews.length}
          sub="scheduled for you"
          gradient="bg-gradient-to-br from-amber-500 to-orange-600" />
      </div>

      {/* ── Drive info strip ── */}
      {drive && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-indigo-100 bg-gradient-to-r from-indigo-50 to-purple-50 px-6 py-4 shadow-sm">
          <div className="flex items-center gap-4">
            <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
              <Briefcase className="h-5 w-5" />
            </span>
            <div>
              <p className="text-[10px] font-bold uppercase tracking-widest text-indigo-500">Your Campus Drive</p>
              <p className="text-sm font-bold text-slate-800">{drive.title}</p>
              <p className="text-[11px] text-slate-500 flex items-center gap-3 mt-0.5">
                <span className="flex items-center gap-1"><CalendarClock className="h-3 w-3" />{formatDate(drive.drive_date)}</span>
                <span className="flex items-center gap-1"><MapPin className="h-3 w-3" />{drive.location}</span>
                <span className="font-semibold text-indigo-600">{drive.drive_code}</span>
              </p>
            </div>
          </div>
          <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-700">Active</span>
        </div>
      )}

      {/* ── Main content grid ── */}
      <div className="grid gap-5 xl:grid-cols-3">

        {/* Exams list — 2 cols */}
        <div className="space-y-4 xl:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-800 flex items-center gap-2">
              <ClipboardList className="h-5 w-5 text-indigo-500" /> My Examinations
            </h2>
            <Link to="/student/exams" className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline">
              View all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {exams.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-white py-14 text-center shadow-sm">
              <ClipboardList className="h-10 w-10 text-slate-200 mb-3" />
              <p className="text-sm font-semibold text-slate-500">No examinations assigned yet</p>
              <p className="mt-1 text-xs text-slate-400">Your admin will assign assessments soon.</p>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {exams.slice(0, 4).map((exam) => <ExamCard key={exam.exam_id} exam={exam} />)}
            </div>
          )}
        </div>

        {/* Right column */}
        <div className="space-y-4">

          {/* Interview schedule */}
          <div>
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-800 flex items-center gap-2">
                <CalendarClock className="h-5 w-5 text-indigo-500" /> Interviews
              </h2>
            </div>
            {interviews.length === 0 ? (
              <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-white py-8 text-center shadow-sm">
                <CalendarClock className="h-8 w-8 text-slate-200 mb-2" />
                <p className="text-xs font-semibold text-slate-500">No interviews scheduled yet</p>
              </div>
            ) : (
              <div className="space-y-3">
                {interviews.slice(0, 3).map((iv) => <InterviewCard key={iv.schedule_id} iv={iv} />)}
              </div>
            )}
          </div>

          {/* Code of conduct card */}
          <div className="rounded-2xl border border-indigo-100 bg-gradient-to-br from-indigo-50 to-purple-50 p-5 shadow-sm">
            <div className="mb-3 flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-indigo-600" />
              <p className="text-sm font-bold text-indigo-900">Exam Code of Conduct</p>
            </div>
            <div className="space-y-2.5 text-[11px] text-slate-700">
              {[
                { icon: Star,         text: 'Each candidate receives a uniquely randomized paper.' },
                { icon: Eye,          text: 'Tab switches and focus loss are monitored and logged.' },
                { icon: AlertTriangle,text: 'Switching tabs during exam triggers immediate logout.' },
                { icon: ShieldCheck,  text: 'Copy-paste, screenshots and right-click are blocked.' },
                { icon: Award,        text: 'Results remain confidential with Diaspark HR.' },
              ].map(({ icon: Icon, text }, i) => (
                <div key={i} className="flex items-start gap-2">
                  <Icon className="h-3.5 w-3.5 shrink-0 text-indigo-500 mt-0.5" />
                  <span>{text}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Quick progress summary */}
          <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm">
            <p className="mb-4 text-sm font-bold text-slate-800 flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-indigo-500" /> Your Progress
            </p>
            <div className="space-y-3">
              {[
                { label: 'Exams completed', val: submitted,  total, color: '#6366f1' },
                { label: 'Exams remaining', val: available,  total, color: '#10b981' },
                { label: 'Interviews',      val: interviews.length, total: Math.max(interviews.length, 1), color: '#f59e0b' },
              ].map(({ label, val, total: t, color }) => (
                <div key={label}>
                  <div className="flex justify-between text-[11px] mb-1">
                    <span className="text-slate-600">{label}</span>
                    <span className="font-bold text-slate-800">{val}</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full rounded-full transition-all duration-700"
                      style={{ width: `${t ? Math.min(100,(val/t)*100) : 0}%`, background: color }} />
                  </div>
                </div>
              ))}
            </div>
            {exams.length === 0 && (
              <p className="mt-4 text-center text-xs text-slate-400">No data yet — exams appear after admin assigns them.</p>
            )}
          </div>

        </div>
      </div>
    </div>
  );
}
