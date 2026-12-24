import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarCheck, ExternalLink, User } from 'lucide-react';
import { interviewsApi } from '../services/endpoints';
import { Badge, Button, Card, EmptyState, Modal, PageHeader, Spinner } from '../components/UI';
import { formatDateTime } from '../utils/formatters';

export default function AssignedInterviewsPage() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedCandidate, setSelectedCandidate] = useState(null);

  useEffect(() => {
    interviewsApi
      .myAssigned()
      .then((res) => setItems(res.data || []))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading assigned interviews..." />;

  return (
    <div>
      <PageHeader
        title="Assigned Interviews"
        subtitle="Candidates assigned to you by Diaspark HR. Access is strictly scoped to your assignments."
      />

      {items.length === 0 ? (
        <EmptyState
          icon={CalendarCheck}
          title="No Assigned Interviews"
          description="HR has not assigned any interview schedules to you yet."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {items.map((item) => (
            <Card key={item.schedule_id}>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <Badge tone="green">{item.round_name}</Badge>
                  <h3 className="mt-2 text-base font-bold text-slate-900">{item.student_name}</h3>
                  <p className="text-xs text-slate-500">
                    {item.student_code} • {item.college_name} ({item.branch})
                  </p>
                </div>
                <Badge tone={item.already_evaluated ? 'green' : 'amber'}>
                  {item.already_evaluated ? 'Evaluated' : 'Pending'}
                </Badge>
              </div>

              <div className="mt-4 rounded-xl bg-diaspark-50/60 p-3 text-xs text-slate-700 space-y-1">
                <p>
                  <strong>Slot:</strong> {formatDateTime(item.scheduled_start)} –{' '}
                  {formatDateTime(item.scheduled_end)}
                </p>
                <p>
                  <strong>Mode:</strong> {item.mode} ({item.meeting_link_or_room || 'TBD'})
                </p>
              </div>

              <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setSelectedCandidate(item)}
                >
                  <User className="h-3.5 w-3.5" />
                  Candidate Profile
                </Button>
                <Link
                  to={`/interviewer/evaluate?scheduleId=${item.schedule_id}`}
                  className="rounded-lg bg-diaspark-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-diaspark-800"
                >
                  {item.already_evaluated ? 'Edit Evaluation' : 'Open Evaluation Form'}
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={Boolean(selectedCandidate)}
        onClose={() => setSelectedCandidate(null)}
        title="Candidate Profile"
        maxWidth="max-w-lg"
      >
        {selectedCandidate && (
          <div className="space-y-3 text-sm">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <p className="text-xs text-slate-500">Full Name</p>
                <p className="font-semibold">{selectedCandidate.student_name}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Student ID</p>
                <p className="font-semibold">{selectedCandidate.student_code}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Email</p>
                <p className="font-semibold">{selectedCandidate.student_email}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">College</p>
                <p className="font-semibold">{selectedCandidate.college_name}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Branch & Year</p>
                <p className="font-semibold">
                  {selectedCandidate.branch} ({selectedCandidate.graduation_year})
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">CGPA</p>
                <p className="font-semibold">{selectedCandidate.cgpa ?? '—'}</p>
              </div>
            </div>
            {selectedCandidate.resume_url && (
              <a
                href={selectedCandidate.resume_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-diaspark-700 hover:underline"
              >
                Open Resume <ExternalLink className="h-3.5 w-3.5" />
              </a>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
