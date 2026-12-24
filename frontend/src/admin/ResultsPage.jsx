import React, { useEffect, useState } from 'react';
import { Eye, Search, Edit3 } from 'lucide-react';
import { adminResultsApi } from '../services/endpoints';
import { Badge, Button, Card, Modal, PageHeader, Spinner } from '../components/UI';
import { formatDurationSeconds } from '../utils/formatters';

export default function ResultsPage() {
  const [results, setResults] = useState([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  const [reviewData, setReviewData] = useState(null);
  const [overrideMarks, setOverrideMarks] = useState('');
  const [hrRemarks, setHrRemarks] = useState('');
  const [overrideReason, setOverrideReason] = useState('');
  const [proctoringStatus, setProctoringStatus] = useState('CLEAR');
  const [savingReview, setSavingReview] = useState(false);

  const load = () => {
    setLoading(true);
    setLoadError('');
    adminResultsApi
      .list({
        search: search || undefined,
        pass_fail_status: statusFilter || undefined,
      })
      .then((res) => setResults(res.data || []))
      .catch((err) => {
        setResults([]);
        setLoadError(err.response?.data?.detail || 'Could not load examination results. Please try again.');
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter]);

  const openAnswerReview = async (row) => {
    const res = await adminResultsApi.answers(row.attempt_id);
    setReviewData(res.data);
    setOverrideMarks(String(row.obtained_marks));
    setHrRemarks(row.hr_remarks || '');
    setProctoringStatus(row.proctoring_review_status || 'PENDING');
    setOverrideReason('');
  };

  const handleSaveOverride = async (e) => {
    e.preventDefault();
    if (!reviewData) return;
    setSavingReview(true);
    try {
      await adminResultsApi.manualReview(reviewData.attempt_id, {
        obtained_marks: Number(overrideMarks),
        hr_remarks: hrRemarks,
        override_reason: overrideReason,
        proctoring_review_status: proctoringStatus,
      });
      setReviewData(null);
      load();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to save manual review.');
    } finally {
      setSavingReview(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Examination Results & Question-wise Review"
        subtitle="Confidential HR evaluation view. Inspect every candidate response, compare with answer keys, and record audited mark overrides."
      />

      <Card>
        <div className="mb-4 flex flex-wrap gap-3">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Search student name, ID, or exam..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && load()}
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Status</option>
            <option value="PASS">Passed</option>
            <option value="FAIL">Failed</option>
          </select>
          <Button variant="secondary" onClick={load}>
            Search
          </Button>
        </div>

        {loadError ? (
          <p role="alert" className="rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700">
            {loadError}
          </p>
        ) : loading ? (
          <Spinner label="Loading evaluation results..." />
        ) : results.length === 0 ? (
          <p className="rounded-lg bg-slate-50 px-4 py-6 text-center text-sm text-slate-500">
            No examination results match these filters. Results appear after candidates submit an exam.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 bg-diaspark-50/70 text-xs font-semibold uppercase text-diaspark-900">
                  <th className="px-4 py-3">Candidate</th>
                  <th className="px-4 py-3">College / Branch</th>
                  <th className="px-4 py-3">Examination</th>
                  <th className="px-4 py-3">Score</th>
                  <th className="px-4 py-3">%</th>
                  <th className="px-4 py-3">Result</th>
                  <th className="px-4 py-3">Violations</th>
                  <th className="px-4 py-3 text-right">Review</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {results.map((r) => (
                  <tr key={r.attempt_id} className="hover:bg-diaspark-50/30">
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{r.student_name}</div>
                      <div className="text-xs text-slate-500">{r.student_code}</div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      <div>{r.college_name}</div>
                      <div className="text-slate-400">{r.branch}</div>
                    </td>
                    <td className="px-4 py-3 text-xs font-medium text-slate-700">{r.exam_title}</td>
                    <td className="px-4 py-3 font-semibold text-slate-900">
                      {r.obtained_marks} / {r.total_marks}
                    </td>
                    <td className="px-4 py-3 font-semibold text-diaspark-800">{r.percentage}%</td>
                    <td className="px-4 py-3">
                      <Badge tone={r.pass_fail_status === 'PASS' ? 'green' : 'red'}>
                        {r.pass_fail_status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <Badge tone={r.violation_count > 0 ? 'amber' : 'slate'}>
                        {r.violation_count} • {r.proctoring_review_status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Button variant="secondary" size="sm" onClick={() => openAnswerReview(r)}>
                        <Eye className="h-3.5 w-3.5" />
                        Answer Review
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={Boolean(reviewData)}
        onClose={() => setReviewData(null)}
        title={`Answer Review — ${reviewData?.student_name || ''} (${reviewData?.exam_title || ''})`}
        maxWidth="max-w-4xl"
      >
        {reviewData && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 rounded-xl bg-diaspark-50 p-4 text-xs">
              <div>
                <span className="text-slate-500">Correct / Wrong</span>
                <p className="font-bold text-slate-900">
                  {reviewData.correct_answers} / {reviewData.incorrect_answers}
                </p>
              </div>
              <div>
                <span className="text-slate-500">Unanswered</span>
                <p className="font-bold text-slate-900">{reviewData.unanswered_questions}</p>
              </div>
              <div>
                <span className="text-slate-500">Negative Marks</span>
                <p className="font-bold text-red-600">-{reviewData.negative_marks}</p>
              </div>
              <div>
                <span className="text-slate-500">Time Taken</span>
                <p className="font-bold text-slate-900">
                  {formatDurationSeconds(reviewData.time_taken_seconds)}
                </p>
              </div>
            </div>

            <div className="space-y-3 max-h-[42vh] overflow-y-auto pr-1">
              {(reviewData.questions || []).map((q, idx) => (
                <div key={q.attempt_question_id} className="rounded-xl border border-slate-200 p-4 text-xs">
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <span className="font-bold text-diaspark-800">
                      Q{idx + 1}. {q.category_name}
                    </span>
                    <Badge
                      tone={
                        q.is_unanswered ? 'slate' : q.is_correct ? 'green' : 'red'
                      }
                    >
                      {q.is_unanswered
                        ? 'Unanswered (0)'
                        : q.is_correct
                        ? `Correct (+${q.marks_awarded})`
                        : `Incorrect (${q.marks_awarded})`}
                    </Badge>
                  </div>
                  <p className="text-sm font-medium text-slate-900 mb-2">{q.question_text}</p>
                  <div className="grid gap-2 sm:grid-cols-2">
                    <div className="rounded-lg bg-slate-50 p-2">
                      <span className="font-semibold text-slate-500">Student Selected: </span>
                      <span className="text-slate-900">
                        {q.selected_option_text || 'Not Answered'}
                      </span>
                    </div>
                    <div className="rounded-lg bg-diaspark-50 p-2 border border-diaspark-200">
                      <span className="font-semibold text-diaspark-800">Correct Answer: </span>
                      <span className="text-diaspark-950 font-medium">{q.correct_option_text}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            <form onSubmit={handleSaveOverride} className="rounded-xl border border-diaspark-200 bg-diaspark-50/40 p-4 space-y-3">
              <div className="flex items-center gap-2 text-sm font-bold text-diaspark-900">
                <Edit3 className="h-4 w-4" />
                HR Manual Review & Audited Mark Override
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold">Obtained Marks</label>
                  <input
                    type="number"
                    step="0.25"
                    required
                    value={overrideMarks}
                    onChange={(e) => setOverrideMarks(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Proctoring Review</label>
                  <select
                    value={proctoringStatus}
                    onChange={(e) => setProctoringStatus(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  >
                    <option value="PENDING">Pending</option>
                    <option value="CLEAR">Clear</option>
                    <option value="FLAGGED">Flagged</option>
                    <option value="DISQUALIFIED">Disqualified</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold">Override Reason *</label>
                  <input
                    required
                    placeholder="Mandatory audit reason"
                    value={overrideReason}
                    onChange={(e) => setOverrideReason(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold">HR Remarks</label>
                <textarea
                  rows={2}
                  value={hrRemarks}
                  onChange={(e) => setHrRemarks(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                />
              </div>
              <div className="flex justify-end">
                <Button type="submit" loading={savingReview}>
                  Save Audited Evaluation
                </Button>
              </div>
            </form>
          </div>
        )}
      </Modal>
    </div>
  );
}
