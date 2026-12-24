import React, { useEffect, useState } from 'react';
import { CalendarClock, MapPin, Video } from 'lucide-react';
import { studentExamApi } from '../services/endpoints';
import { Badge, Card, EmptyState, PageHeader, Spinner } from '../components/UI';
import { formatDateTime } from '../utils/formatters';

export default function StudentInterviewSchedulePage() {
  const [schedules, setSchedules] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    studentExamApi
      .myInterviews()
      .then((res) => setSchedules(res.data || []))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading interview schedules..." />;

  return (
    <div>
      <PageHeader
        title="My Interview Schedule"
        subtitle="Published interview slots and instructions shared by Diaspark HR."
      />

      {schedules.length === 0 ? (
        <EmptyState
          icon={CalendarClock}
          title="No Interview Scheduled Yet"
          description="When Diaspark HR publishes an interview schedule for you, the date, time, and joining instructions will appear here."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {schedules.map((s) => (
            <Card key={s.schedule_id}>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <Badge tone="green">{s.interview_type}</Badge>
                  <h3 className="mt-2 text-base font-bold text-slate-900">{s.round_name}</h3>
                </div>
                <Badge tone="slate">{s.status}</Badge>
              </div>

              <div className="mt-4 space-y-2 text-xs text-slate-600">
                <div className="flex items-center gap-2">
                  <CalendarClock className="h-4 w-4 text-diaspark-700" />
                  <span>
                    {formatDateTime(s.scheduled_start)} – {formatDateTime(s.scheduled_end)}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {s.mode === 'ONLINE' ? (
                    <Video className="h-4 w-4 text-diaspark-700" />
                  ) : (
                    <MapPin className="h-4 w-4 text-diaspark-700" />
                  )}
                  <span>
                    {s.mode}: {s.meeting_link_or_room || 'To be announced'}
                  </span>
                </div>
              </div>

              {s.student_instructions && (
                <div className="mt-4 rounded-lg bg-diaspark-50/70 p-3 text-xs text-slate-700 border border-diaspark-100">
                  <p className="font-semibold text-diaspark-900 mb-1">Instructions:</p>
                  <p className="whitespace-pre-line">{s.student_instructions}</p>
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
