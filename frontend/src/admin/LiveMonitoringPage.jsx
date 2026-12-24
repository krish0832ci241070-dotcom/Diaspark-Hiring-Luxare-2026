import React, { useEffect, useState } from 'react';
import { Activity, Download, RefreshCw, ShieldAlert } from 'lucide-react';
import { securityApi } from '../services/endpoints';
import { useMonitoringWebSocket } from '../hooks/useWebSocket';
import { Badge, Button, Card, PageHeader, Spinner } from '../components/UI';
import { formatDateTime } from '../utils/formatters';

export default function LiveMonitoringPage() {
  const [attempts, setAttempts] = useState([]);
  const [events, setEvents] = useState([]);
  const [restrictions, setRestrictions] = useState([]);
  const [loading, setLoading] = useState(true);
  const { events: liveWsEvents, connected } = useMonitoringWebSocket(true);

  const load = () => {
    setLoading(true);
    Promise.all([securityApi.liveAttempts(), securityApi.events(), securityApi.restrictions()])
      .then(([aRes, eRes, rRes]) => {
        setAttempts(aRes.data || []);
        setEvents(eRes.data || []);
        setRestrictions(rRes.data || []);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    const timer = setInterval(load, 15000);
    return () => clearInterval(timer);
  }, []);

  const handleForceSubmit = async (attemptId) => {
    if (!window.confirm('Force submit and evaluate this student attempt now?')) return;
    await securityApi.forceSubmit(attemptId);
    load();
  };

  const handleReview = async (attemptId, decision) => {
    const prompt =
      decision === 'DISQUALIFY'
        ? 'Disqualify this candidate and restrict this examination attempt?'
        : 'Restore this candidate’s eligibility to start a new attempt?';
    if (!window.confirm(prompt)) return;
    await securityApi.reviewAttempt(attemptId, {
      decision,
      review_note: decision === 'RESTORE' ? 'Restored after administrator review' : 'Disqualified after administrator review',
    });
    load();
  };

  const handleExport = async () => {
    const res = await securityApi.exportEvents();
    const url = URL.createObjectURL(res.data);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'exam-security-events.csv';
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Proctoring Management"
        subtitle="Track active student attempts, tab-switch counts, focus losses, and proctoring signals."
        actions={
          <div className="flex items-center gap-3">
            <Badge tone={connected ? 'green' : 'amber'}>
              {connected ? 'WebSocket Live' : 'Polling Fallback'}
            </Badge>
            <Button variant="secondary" size="sm" onClick={load}>
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh
            </Button>
            <Button variant="secondary" size="sm" onClick={handleExport}>
              <Download className="h-3.5 w-3.5" />
              Export Events
            </Button>
          </div>
        }
      />

      <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs leading-relaxed text-amber-900">
        Browser monitoring is best effort. A web page cannot reliably identify external AI apps or block OS-level
        screenshots and photographs. Face alerts require candidate consent and should be reviewed by an Admin.
      </div>

      <Card title="Ongoing Examination Attempts">
        {loading && attempts.length === 0 ? (
          <Spinner label="Loading live attempts..." />
        ) : attempts.length === 0 ? (
          <p className="text-sm text-slate-500">No students are currently in an active examination.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-diaspark-50/70 text-xs font-semibold uppercase text-diaspark-900">
                  <th className="px-4 py-3">Student</th>
                  <th className="px-4 py-3">Exam</th>
                  <th className="px-4 py-3">Started</th>
                  <th className="px-4 py-3">Violations</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {attempts.map((a) => (
                  <tr key={a.attempt_id}>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{a.student_name}</div>
                      <div className="text-xs text-slate-500">{a.student_code}</div>
                    </td>
                    <td className="px-4 py-3 text-xs font-medium text-slate-700">{a.exam_title}</td>
                    <td className="px-4 py-3 text-xs text-slate-500">{formatDateTime(a.started_at)}</td>
                    <td className="px-4 py-3">
                      <Badge tone={a.violation_count > 0 ? 'red' : 'green'}>
                        {a.violation_count} violations
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex justify-end gap-2">
                        <Button variant="danger" size="sm" onClick={() => handleForceSubmit(a.attempt_id)}>
                          Force Submit
                        </Button>
                        <Button variant="danger" size="sm" onClick={() => handleReview(a.attempt_id, 'DISQUALIFY')}>
                          Disqualify
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="Candidate Restrictions & Reviews" subtitle="Review flagged attempts, disqualify candidates, or restore eligibility">
        {restrictions.length === 0 ? (
          <p className="text-sm text-slate-500">No candidate restrictions have been recorded.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-diaspark-50/70 text-xs font-semibold uppercase text-diaspark-900">
                  <th className="px-4 py-3">Candidate</th>
                  <th className="px-4 py-3">Examination</th>
                  <th className="px-4 py-3">Reason</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Restricted</th>
                  <th className="px-4 py-3 text-right">Review</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {restrictions.map((restriction) => (
                  <tr key={restriction.id}>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{restriction.student_name}</div>
                      <div className="text-xs text-slate-500">{restriction.candidate_id}</div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-700">
                      {restriction.exam_code} — {restriction.exam_title}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">{restriction.reason}</td>
                    <td className="px-4 py-3">
                      <Badge tone={restriction.status === 'DISQUALIFIED' ? 'red' : 'amber'}>
                        {restriction.status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500">
                      {formatDateTime(restriction.restricted_at)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {restriction.is_active ? (
                        <div className="flex justify-end gap-2">
                          {restriction.status !== 'DISQUALIFIED' && (
                            <Button
                              variant="danger"
                              size="sm"
                              onClick={() => handleReview(restriction.attempt_id, 'DISQUALIFY')}
                            >
                              Disqualify
                            </Button>
                          )}
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => handleReview(restriction.attempt_id, 'RESTORE')}
                          >
                            Restore Eligibility
                          </Button>
                        </div>
                      ) : (
                        <span className="text-xs text-slate-500">Reviewed</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="Recent Security & Proctoring Alerts" subtitle="Recorded browser events and best-effort camera face checks">
        <div className="space-y-2 max-h-96 overflow-y-auto">
          {[...liveWsEvents, ...events].slice(0, 30).map((ev, idx) => (
            <div
              key={ev.id || idx}
              className="flex items-center justify-between rounded-xl border border-slate-200 px-4 py-2.5 text-xs"
            >
              <div className="flex items-center gap-2.5">
                {ev.severity === 'CRITICAL' ? (
                  <ShieldAlert className="h-4 w-4 text-red-600" />
                ) : (
                  <Activity className="h-4 w-4 text-amber-600" />
                )}
                <div>
                  <span className="font-bold text-slate-900">{ev.student_name || 'Candidate'}</span>{' '}
                  <span className="text-slate-600">— {ev.event_type}</span>
                  {ev.details_json && (
                    <div className="mt-0.5 max-w-xl truncate text-[10px] text-slate-500">{ev.details_json}</div>
                  )}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={ev.severity === 'CRITICAL' ? 'red' : 'amber'}>{ev.severity}</Badge>
                {ev.admin_review_status && <span className="text-slate-500">{ev.admin_review_status}</span>}
                <span className="text-slate-400">{formatDateTime(ev.occurred_at)}</span>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
