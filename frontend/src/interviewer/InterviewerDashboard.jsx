import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarCheck, CheckCircle2, Clock } from 'lucide-react';
import { interviewsApi } from '../services/endpoints';
import { Badge, Card, PageHeader, Spinner, StatCard } from '../components/UI';
import { formatDateTime } from '../utils/formatters';

export default function InterviewerDashboard() {
  const [assigned, setAssigned] = useState([]);
  const [submitted, setSubmitted] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.allSettled([interviewsApi.myAssigned(), interviewsApi.mySubmitted()])
      .then(([aRes, sRes]) => {
        if (aRes.status === 'fulfilled') setAssigned(aRes.value.data || []);
        if (sRes.status === 'fulfilled') setSubmitted(sRes.value.data || []);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading interviewer workspace..." />;

  const pendingCount = assigned.filter((a) => !a.already_evaluated).length;

  return (
    <div>
      <PageHeader
        title="Interviewer Dashboard"
        subtitle="Manage your assigned candidate interviews and record confidential evaluations."
      />

      <div className="grid gap-4 sm:grid-cols-3 mb-6">
        <StatCard label="Assigned Interviews" value={assigned.length} icon={CalendarCheck} tone="green" />
        <StatCard label="Pending Evaluations" value={pendingCount} icon={Clock} tone="amber" />
        <StatCard label="Submitted Feedback" value={submitted.length} icon={CheckCircle2} tone="emerald" />
      </div>

      <Card
        title="Upcoming Assigned Candidates"
        actions={
          <Link to="/interviewer/assigned" className="text-xs font-semibold text-diaspark-700 hover:underline">
            View All
          </Link>
        }
      >
        {assigned.length === 0 ? (
          <p className="text-sm text-slate-500">No candidates are currently assigned to you.</p>
        ) : (
          <div className="space-y-3">
            {assigned.slice(0, 6).map((item) => (
              <div
                key={item.schedule_id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-4"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-bold text-slate-900">{item.student_name}</p>
                    <Badge tone="green">{item.interview_type}</Badge>
                  </div>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {item.college_name} • {item.branch} • {formatDateTime(item.scheduled_start)}
                  </p>
                </div>
                <Link
                  to={`/interviewer/evaluate?scheduleId=${item.schedule_id}`}
                  className="rounded-lg bg-diaspark-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-diaspark-800"
                >
                  {item.already_evaluated ? 'Update Evaluation' : 'Evaluate Candidate'}
                </Link>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
