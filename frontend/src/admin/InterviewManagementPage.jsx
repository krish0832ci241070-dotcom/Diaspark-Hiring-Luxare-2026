import React, { useEffect, useState } from 'react';
import { CalendarPlus, Plus, UserCheck } from 'lucide-react';
import { drivesApi, interviewsApi, studentsApi } from '../services/endpoints';
import { Badge, Button, Card, Modal, PageHeader, Spinner } from '../components/UI';
import { formatDateTime } from '../utils/formatters';

export default function InterviewManagementPage() {
  const [rounds, setRounds] = useState([]);
  const [drives, setDrives] = useState([]);
  const [students, setStudents] = useState([]);
  const [interviewers, setInterviewers] = useState([]);
  const [evalResults, setEvalResults] = useState([]);
  const [loading, setLoading] = useState(true);

  const [roundModal, setRoundModal] = useState(false);
  const [roundForm, setRoundForm] = useState({
    drive_id: '',
    round_name: '',
    round_order: 1,
    interview_type: 'TECHNICAL',
    description: '',
  });

  const [scheduleModalRound, setScheduleModalRound] = useState(null);
  const [schedForm, setSchedForm] = useState({
    student_ids: [],
    scheduled_start: '2026-12-29T10:00',
    scheduled_end: '2026-12-29T10:45',
    mode: 'IN_PERSON',
    meeting_link_or_room: 'Diaspark Conference Room A',
    student_instructions: 'Carry a copy of your resume and college ID.',
    is_published_to_student: true,
    interviewer_id: '',
  });

  const load = () => {
    setLoading(true);
    Promise.all([
      interviewsApi.listRounds(),
      drivesApi.list(),
      studentsApi.list(),
      interviewsApi.listInterviewers(),
      interviewsApi.adminResults(),
    ])
      .then(([rRes, dRes, sRes, iRes, eRes]) => {
        setRounds(rRes.data || []);
        setDrives(dRes.data || []);
        setStudents(sRes.data || []);
        setInterviewers(iRes.data || []);
        setEvalResults(eRes.data || []);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreateRound = async (e) => {
    e.preventDefault();
    await interviewsApi.createRound({
      ...roundForm,
      round_order: Number(roundForm.round_order),
    });
    setRoundModal(false);
    load();
  };

  const handleSchedule = async (e) => {
    e.preventDefault();
    if (!scheduleModalRound || schedForm.student_ids.length === 0) return;
    const res = await interviewsApi.assignStudents(scheduleModalRound.id, {
      student_ids: schedForm.student_ids,
      scheduled_start: schedForm.scheduled_start,
      scheduled_end: schedForm.scheduled_end,
      mode: schedForm.mode,
      meeting_link_or_room: schedForm.meeting_link_or_room,
      student_instructions: schedForm.student_instructions,
      is_published_to_student: schedForm.is_published_to_student,
    });
    if (schedForm.interviewer_id && res.data?.schedule_ids?.length) {
      for (const sid of res.data.schedule_ids) {
        await interviewsApi.assignInterviewer(sid, {
          interviewer_id: schedForm.interviewer_id,
        });
      }
    }
    setScheduleModalRound(null);
    load();
  };

  if (loading) return <Spinner label="Loading interview management..." />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interview Management"
        subtitle="Create Technical, HR, Managerial, and Final rounds, schedule candidates, assign interviewers, and review confidential decisions."
        actions={
          <Button onClick={() => setRoundModal(true)}>
            <Plus className="h-4 w-4" />
            Create Interview Round
          </Button>
        }
      />

      <div className="grid gap-4 md:grid-cols-2">
        {rounds.map((r) => (
          <Card key={r.id}>
            <div className="flex items-start justify-between gap-2">
              <div>
                <Badge tone="green">{r.interview_type}</Badge>
                <h3 className="mt-2 text-base font-bold text-slate-900">{r.round_name}</h3>
                <p className="text-xs text-slate-500">
                  Order #{r.round_order} • {r.drive_title}
                </p>
              </div>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  setScheduleModalRound(r);
                  setSchedForm((p) => ({ ...p, student_ids: [] }));
                }}
              >
                <CalendarPlus className="h-3.5 w-3.5" />
                Schedule Candidates
              </Button>
            </div>
            {r.description && <p className="mt-3 text-xs text-slate-600">{r.description}</p>}
          </Card>
        ))}
      </div>

      <Card title="Confidential Interview Evaluations & Decisions">
        {evalResults.length === 0 ? (
          <p className="text-sm text-slate-500">No interview evaluations recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-diaspark-50/70 text-xs font-semibold uppercase text-diaspark-900">
                  <th className="px-4 py-3">Candidate</th>
                  <th className="px-4 py-3">Round</th>
                  <th className="px-4 py-3">Interviewer</th>
                  <th className="px-4 py-3">Scores (T / C / PS)</th>
                  <th className="px-4 py-3">Overall</th>
                  <th className="px-4 py-3">Decision</th>
                  <th className="px-4 py-3">Submitted</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {evalResults.map((ev) => (
                  <tr key={ev.evaluation_id}>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{ev.student_name}</div>
                      <div className="text-xs text-slate-500">{ev.student_code}</div>
                    </td>
                    <td className="px-4 py-3 text-xs font-medium">{ev.round_name}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      <span className="inline-flex items-center gap-1">
                        <UserCheck className="h-3.5 w-3.5 text-diaspark-700" />
                        {ev.interviewer_name}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {ev.technical_score} / {ev.communication_score} / {ev.problem_solving_score}
                    </td>
                    <td className="px-4 py-3 font-bold text-diaspark-800">{ev.overall_score}</td>
                    <td className="px-4 py-3">
                      <Badge
                        tone={
                          ev.decision === 'SELECTED'
                            ? 'green'
                            : ev.decision === 'REJECTED'
                            ? 'red'
                            : 'amber'
                        }
                      >
                        {ev.decision}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500">{formatDateTime(ev.submitted_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal open={roundModal} onClose={() => setRoundModal(false)} title="Create Interview Round">
        <form onSubmit={handleCreateRound} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold">Campus Drive *</label>
            <select
              required
              value={roundForm.drive_id}
              onChange={(e) => setRoundForm({ ...roundForm, drive_id: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">-- Select Drive --</option>
              {drives.map((d) => (
                <option key={d.id} value={d.id}>{d.title}</option>
              ))}
            </select>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">Round Name *</label>
              <input
                required
                value={roundForm.round_name}
                onChange={(e) => setRoundForm({ ...roundForm, round_name: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Interview Type *</label>
              <select
                value={roundForm.interview_type}
                onChange={(e) => setRoundForm({ ...roundForm, interview_type: e.target.value })}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="TECHNICAL">Technical</option>
                <option value="HR">HR</option>
                <option value="MANAGERIAL">Managerial</option>
                <option value="FINAL">Final</option>
              </select>
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Round Order</label>
            <input
              type="number"
              min="1"
              value={roundForm.round_order}
              onChange={(e) => setRoundForm({ ...roundForm, round_order: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setRoundModal(false)}>Cancel</Button>
            <Button type="submit">Create Round</Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(scheduleModalRound)}
        onClose={() => setScheduleModalRound(null)}
        title={`Schedule Candidates — ${scheduleModalRound?.round_name || ''}`}
      >
        <form onSubmit={handleSchedule} className="space-y-4">
          <div className="max-h-40 overflow-y-auto space-y-1.5 rounded-lg border border-slate-200 p-2.5">
            {students.map((s) => (
              <label key={s.id} className="flex items-center justify-between text-xs">
                <span>{s.full_name} ({s.student_code})</span>
                <input
                  type="checkbox"
                  checked={schedForm.student_ids.includes(s.id)}
                  onChange={(e) =>
                    setSchedForm((p) => ({
                      ...p,
                      student_ids: e.target.checked
                        ? [...p.student_ids, s.id]
                        : p.student_ids.filter((id) => id !== s.id),
                    }))
                  }
                />
              </label>
            ))}
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">Start Time *</label>
              <input
                type="datetime-local"
                required
                value={schedForm.scheduled_start}
                onChange={(e) => setSchedForm({ ...schedForm, scheduled_start: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">End Time *</label>
              <input
                type="datetime-local"
                required
                value={schedForm.scheduled_end}
                onChange={(e) => setSchedForm({ ...schedForm, scheduled_end: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold">Assign Interviewer</label>
              <select
                value={schedForm.interviewer_id}
                onChange={(e) => setSchedForm({ ...schedForm, interviewer_id: e.target.value })}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">-- Optional --</option>
                {interviewers.map((i) => (
                  <option key={i.id} value={i.id}>
                    {i.full_name} ({i.designation})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Room / Meeting Link</label>
              <input
                value={schedForm.meeting_link_or_room}
                onChange={(e) => setSchedForm({ ...schedForm, meeting_link_or_room: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs font-medium">
            <input
              type="checkbox"
              checked={schedForm.is_published_to_student}
              onChange={(e) =>
                setSchedForm({ ...schedForm, is_published_to_student: e.target.checked })
              }
            />
            Publish schedule & instructions to student portal
          </label>

          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setScheduleModalRound(null)}>
              Cancel
            </Button>
            <Button type="submit">Save Schedule</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
