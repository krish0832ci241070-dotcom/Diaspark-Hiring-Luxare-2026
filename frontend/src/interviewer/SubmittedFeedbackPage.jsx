import React, { useEffect, useState } from 'react';
import { CheckCircle2 } from 'lucide-react';
import { interviewsApi } from '../services/endpoints';
import { Badge, Card, EmptyState, PageHeader, Spinner } from '../components/UI';
import { formatDateTime } from '../utils/formatters';

export default function SubmittedFeedbackPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    interviewsApi
      .mySubmitted()
      .then((res) => setItems(res.data || []))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading submitted feedback..." />;

  const decisionTone = {
    SELECTED: 'green',
    NEXT_ROUND: 'blue',
    ON_HOLD: 'amber',
    REJECTED: 'red',
  };

  return (
    <div>
      <PageHeader
        title="Submitted Feedback"
        subtitle="Audit history of candidate evaluations you have submitted."
      />

      {items.length === 0 ? (
        <EmptyState
          icon={CheckCircle2}
          title="No Evaluations Submitted Yet"
          description="Evaluations you submit from the Assigned Interviews or Evaluation Form page will appear here."
        />
      ) : (
        <div className="space-y-3">
          {items.map((ev) => (
            <Card key={ev.evaluation_id}>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-base font-bold text-slate-900">
                    {ev.student_name} ({ev.student_code})
                  </h3>
                  <p className="text-xs text-slate-500">
                    {ev.round_name} • Submitted {formatDateTime(ev.submitted_at)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone="slate">Overall: {ev.overall_score}/100</Badge>
                  <Badge tone={decisionTone[ev.decision] || 'slate'}>{ev.decision}</Badge>
                </div>
              </div>
              {ev.internal_remarks && (
                <p className="mt-3 rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
                  {ev.internal_remarks}
                </p>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
