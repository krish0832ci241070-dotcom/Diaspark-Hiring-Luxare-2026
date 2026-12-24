import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Plus, Trash2 } from 'lucide-react';
import { interviewsApi } from '../services/endpoints';
import { Button, Card, PageHeader, Spinner } from '../components/UI';

export default function EvaluationFormPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const initialScheduleId = searchParams.get('scheduleId') || '';

  const [assigned, setAssigned] = useState([]);
  const [scheduleId, setScheduleId] = useState(initialScheduleId);
  const [technicalScore, setTechnicalScore] = useState(75);
  const [communicationScore, setCommunicationScore] = useState(75);
  const [problemSolvingScore, setProblemSolvingScore] = useState(75);
  const [decision, setDecision] = useState('NEXT_ROUND');
  const [internalRemarks, setInternalRemarks] = useState('');
  const [feedbackItems, setFeedbackItems] = useState([
    { topic_or_question: 'Core Programming / DSA', score: 8, remarks: '' },
  ]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');

  useEffect(() => {
    interviewsApi
      .myAssigned()
      .then((res) => {
        const list = res.data || [];
        setAssigned(list);
        if (!initialScheduleId && list.length > 0) {
          setScheduleId(list[0].schedule_id);
        }
      })
      .finally(() => setLoading(false));
  }, [initialScheduleId]);

  const overallScore = Math.round(
    ((Number(technicalScore) + Number(communicationScore) + Number(problemSolvingScore)) / 3) * 100
  ) / 100;

  const addTopic = () => {
    setFeedbackItems((prev) => [...prev, { topic_or_question: '', score: 0, remarks: '' }]);
  };

  const removeTopic = (idx) => {
    setFeedbackItems((prev) => prev.filter((_, i) => i !== idx));
  };

  const updateTopic = (idx, field, val) => {
    setFeedbackItems((prev) =>
      prev.map((row, i) => (i === idx ? { ...row, [field]: val } : row))
    );
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!scheduleId) return;
    setSaving(true);
    setMessage('');
    try {
      await interviewsApi.submitEvaluation(scheduleId, {
        technical_score: Number(technicalScore),
        communication_score: Number(communicationScore),
        problem_solving_score: Number(problemSolvingScore),
        overall_score: overallScore,
        decision,
        internal_remarks: internalRemarks,
        feedback_items: feedbackItems.filter((f) => f.topic_or_question.trim()),
      });
      setMessage('Evaluation saved confidentially.');
      setTimeout(() => navigate('/interviewer/submitted'), 800);
    } catch (err) {
      setMessage(err.response?.data?.detail || 'Failed to submit evaluation.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Spinner label="Loading evaluation form..." />;

  return (
    <div>
      <PageHeader
        title="Interview Evaluation Form"
        subtitle="Scores, remarks, and hiring decisions remain strictly confidential to Diaspark employees."
      />

      <Card>
        {message && (
          <div className="mb-4 rounded-lg border border-diaspark-200 bg-diaspark-50 px-4 py-2.5 text-sm font-medium text-diaspark-900">
            {message}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700">
              Select Assigned Candidate Schedule
            </label>
            <select
              value={scheduleId}
              onChange={(e) => setScheduleId(e.target.value)}
              required
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-diaspark-600 focus:outline-none"
            >
              <option value="">-- Choose Candidate --</option>
              {assigned.map((a) => (
                <option key={a.schedule_id} value={a.schedule_id}>
                  {a.student_name} ({a.student_code}) — {a.round_name}
                </option>
              ))}
            </select>
          </div>

          <div className="grid gap-4 sm:grid-cols-4">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Technical (0-100)
              </label>
              <input
                type="number"
                min="0"
                max="100"
                value={technicalScore}
                onChange={(e) => setTechnicalScore(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                required
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Communication (0-100)
              </label>
              <input
                type="number"
                min="0"
                max="100"
                value={communicationScore}
                onChange={(e) => setCommunicationScore(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                required
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Problem Solving (0-100)
              </label>
              <input
                type="number"
                min="0"
                max="100"
                value={problemSolvingScore}
                onChange={(e) => setProblemSolvingScore(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                required
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Overall Score
              </label>
              <input
                type="text"
                readOnly
                value={overallScore}
                className="w-full rounded-lg border border-diaspark-200 bg-diaspark-50 px-3 py-2 text-sm font-bold text-diaspark-900"
              />
            </div>
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <label className="text-xs font-semibold text-slate-700">
                Topic / Question-wise Assessment
              </label>
              <Button type="button" variant="secondary" size="sm" onClick={addTopic}>
                <Plus className="h-3.5 w-3.5" />
                Add Question / Topic
              </Button>
            </div>

            <div className="space-y-2.5">
              {feedbackItems.map((row, idx) => (
                <div
                  key={idx}
                  className="grid gap-2 sm:grid-cols-12 rounded-xl border border-slate-200 p-3 bg-slate-50/50"
                >
                  <input
                    type="text"
                    placeholder="Topic or Interview Question"
                    value={row.topic_or_question}
                    onChange={(e) => updateTopic(idx, 'topic_or_question', e.target.value)}
                    className="sm:col-span-5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
                  />
                  <input
                    type="number"
                    min="0"
                    max="10"
                    placeholder="Score /10"
                    value={row.score}
                    onChange={(e) => updateTopic(idx, 'score', Number(e.target.value))}
                    className="sm:col-span-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
                  />
                  <input
                    type="text"
                    placeholder="Notes"
                    value={row.remarks}
                    onChange={(e) => updateTopic(idx, 'remarks', e.target.value)}
                    className="sm:col-span-4 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => removeTopic(idx)}
                    className="sm:col-span-1 flex items-center justify-center text-red-500 hover:text-red-700"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                Recommendation / Decision
              </label>
              <select
                value={decision}
                onChange={(e) => setDecision(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="SELECTED">Selected</option>
                <option value="NEXT_ROUND">Next Round</option>
                <option value="ON_HOLD">On Hold</option>
                <option value="REJECTED">Rejected</option>
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700">
              Confidential Interviewer Remarks
            </label>
            <textarea
              rows={4}
              value={internalRemarks}
              onChange={(e) => setInternalRemarks(e.target.value)}
              placeholder="Summarize strengths, gaps, and hiring recommendation..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-diaspark-600 focus:outline-none"
            />
          </div>

          <div className="flex justify-end">
            <Button type="submit" loading={saving} size="lg">
              Submit Confidential Evaluation
            </Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
