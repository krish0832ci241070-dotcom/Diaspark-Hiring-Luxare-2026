import React, { useEffect, useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import { collegesApi, examsApi, studentsApi } from '../services/endpoints';
import { Badge, Button, Card, PageHeader, Spinner } from '../components/UI';

const profileChangeFields = [
  ['full_name', 'Full Name'],
  ['mobile_number', 'Phone'],
  ['college_id', 'College'],
  ['registration_number', 'Registration Number'],
  ['branch', 'Branch'],
  ['academic_year', 'Academic Year'],
  ['graduation_year', 'Graduation Year'],
  ['cgpa', 'CGPA'],
  ['semester', 'Semester'],
  ['marks_10th', '10th Marks'],
  ['marks_12th', '12th Marks'],
];

export default function StudentsPage() {
  const [students, setStudents] = useState([]);
  const [profileChangeRequests, setProfileChangeRequests] = useState([]);
  const [colleges, setColleges] = useState([]);
  const [publishedExams, setPublishedExams] = useState([]);
  const [search, setSearch] = useState('');
  const [collegeFilter, setCollegeFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [branchFilter, setBranchFilter] = useState('');
  const [yearFilter, setYearFilter] = useState('');
  const [examFilter, setExamFilter] = useState('');
  const [sortConfig, setSortConfig] = useState(null);
  const [selectedStudentIds, setSelectedStudentIds] = useState([]);
  const [bulkExamId, setBulkExamId] = useState('');
  const [bulkAssigning, setBulkAssigning] = useState(false);
  const [bulkAssignMessage, setBulkAssignMessage] = useState('');
  const [bulkAssignError, setBulkAssignError] = useState('');
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [profileChangeError, setProfileChangeError] = useState('');
  // assign modal state
  const [assignModal, setAssignModal] = useState(null); // { student }
  const [assigningExams, setAssigningExams] = useState([]);
  const [assigning, setAssigning] = useState(false);
  const [assignMsg, setAssignMsg] = useState('');

  const filteredCandidates = useMemo(
    () =>
      students.filter((student) => {
        const assignedExamIds = student.assigned_exam_ids || [];
        return (
          (!statusFilter || student.account_status === statusFilter) &&
          (!branchFilter || student.branch === branchFilter) &&
          (!yearFilter || String(student.graduation_year) === yearFilter) &&
          (!examFilter ||
            (examFilter === 'unassigned'
              ? assignedExamIds.length === 0
              : assignedExamIds.includes(Number(examFilter))))
        );
      }),
    [students, statusFilter, branchFilter, yearFilter, examFilter]
  );
  const sortedCandidates = useMemo(() => {
    if (!sortConfig) return filteredCandidates;
    const { key, direction } = sortConfig;
    return [...filteredCandidates].sort((a, b) => {
      const left = key === 'branch_year'
        ? `${a.branch || ''} ${a.graduation_year || ''}`
        : a[key];
      const right = key === 'branch_year'
        ? `${b.branch || ''} ${b.graduation_year || ''}`
        : b[key];
      const comparison = String(left ?? '').localeCompare(
        String(right ?? ''),
        undefined,
        { numeric: true, sensitivity: 'base' }
      );
      return direction === 'asc' ? comparison : -comparison;
    });
  }, [filteredCandidates, sortConfig]);
  const selectableCandidateIds = sortedCandidates
    .filter((student) => student.is_active)
    .map((student) => student.id);
  const allCandidatesSelected =
    selectableCandidateIds.length > 0 &&
    selectableCandidateIds.every((id) => selectedStudentIds.includes(id));

  const load = () => {
    setLoading(true);
    setLoadError('');
    setSelectedStudentIds([]);
    Promise.all([
      studentsApi.list({ search: search || undefined, college_id: collegeFilter || undefined }),
      collegesApi.list(),
      examsApi.list(),
    ])
      .then(([sRes, cRes, eRes]) => {
        setStudents(sRes.data || []);
        setColleges(cRes.data || []);
        setPublishedExams((eRes.data || []).filter((e) => e.is_published));
      })
      .catch((err) => {
        setLoadError(err.response?.data?.detail || 'Unable to load candidate accounts.');
      })
      .finally(() => setLoading(false));

    setProfileChangeError('');
    studentsApi.profileChangeRequests()
      .then((response) => setProfileChangeRequests(response.data || []))
      .catch((err) => {
        setProfileChangeError(
          err.response?.data?.detail ||
            'Unable to load profile update requests.'
        );
      });
  };

  // Approve student AND open assign-exam modal right after
  const approveThenAssign = async (student) => {
    try {
      await studentsApi.update(student.id, { account_status: 'ACTIVE' });
      load();
      // Open assign modal with all published exams pre-selected
      setAssignModal({ student });
      setAssigningExams(publishedExams.map((e) => e.id));
      setAssignMsg('');
    } catch (err) {
      alert(err.response?.data?.detail || 'Unable to approve candidate.');
    }
  };

  const setCandidateActive = async (student, active) => {
    try {
      await studentsApi.update(student.id, { account_status: active ? 'ACTIVE' : 'INACTIVE' });
      load();
    } catch (err) {
      alert(err.response?.data?.detail || 'Unable to update candidate status.');
    }
  };

  const submitAssign = async () => {
    if (!assignModal || assigningExams.length === 0) return;
    setAssigning(true);
    setAssignMsg('');
    let assigned = 0;
    for (const examId of assigningExams) {
      try {
        const res = await examsApi.assignStudents(examId, [assignModal.student.id]);
        assigned += res.data?.assigned_count || 0;
      } catch {
        // skip duplicates silently
      }
    }
    setAssigning(false);
    setAssignMsg(`Done — assigned to ${assigned} exam(s). Student can now log in and start the exam.`);
    load();
  };

  const submitBulkAssign = async () => {
    if (!bulkExamId || selectedStudentIds.length === 0) return;
    setBulkAssigning(true);
    setBulkAssignMessage('');
    setBulkAssignError('');
    try {
      const response = await examsApi.assignStudents(
        Number(bulkExamId),
        selectedStudentIds
      );
      const assignedCount = response.data?.assigned_count || 0;
      const skippedCount = selectedStudentIds.length - assignedCount;
      setBulkAssignMessage(
        `Assigned to ${assignedCount} candidate(s). ${skippedCount} already had this exam.`
      );
      setSelectedStudentIds([]);
      load();
    } catch (error) {
      setBulkAssignError(
        error.response?.data?.detail || 'Unable to assign the exam to selected candidates.'
      );
    } finally {
      setBulkAssigning(false);
    }
  };

  const exportCandidates = () => {
    const rows = [
      ['Candidate ID', 'Name', 'Email', 'College', 'Branch', 'Graduation Year', 'Registration Number', 'Status', 'Assigned Exams'],
      ...sortedCandidates.map((student) => [
        student.student_code,
        student.full_name,
        student.email,
        student.college_name,
        student.branch,
        student.graduation_year,
        student.registration_number,
        student.account_status,
        (student.assigned_exam_ids || [])
          .map((id) => publishedExams.find((exam) => exam.id === id)?.title || `Exam ${id}`)
          .join('; '),
      ]),
    ];
    const csv = `\uFEFF${rows
      .map((row) =>
        row.map((value) => `"${String(value ?? '').replace(/"/g, '""')}"`).join(',')
      )
      .join('\r\n')}`;
    const url = window.URL.createObjectURL(
      new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    );
    const link = document.createElement('a');
    link.href = url;
    link.download = `candidates-${new Date().toISOString().slice(0, 10)}.csv`;
    link.click();
    window.URL.revokeObjectURL(url);
  };

  const toggleSort = (key) => {
    setSortConfig((current) =>
      current?.key === key
        ? { key, direction: current.direction === 'asc' ? 'desc' : 'asc' }
        : { key, direction: 'asc' }
    );
  };

  const toggleCandidateSelection = (studentId) => {
    setSelectedStudentIds((current) =>
      current.includes(studentId)
        ? current.filter((id) => id !== studentId)
        : [...current, studentId]
    );
  };

  const toggleVisibleSelection = () => {
    setSelectedStudentIds((current) =>
      allCandidatesSelected
        ? current.filter((id) => !selectableCandidateIds.includes(id))
        : [...new Set([...current, ...selectableCandidateIds])]
    );
  };

  const reviewProfileChange = async (requestId, decision) => {
    try {
      await studentsApi.reviewProfileChangeRequest(requestId, {
        decision,
        review_note: decision === 'APPROVE' ? 'Approved after administrator review' : 'Rejected after administrator review',
      });
      load();
    } catch (err) {
      alert(err.response?.data?.detail || 'Unable to review this profile change request.');
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [collegeFilter]);

  useEffect(() => {
    setSelectedStudentIds([]);
    setBulkAssignMessage('');
    setBulkAssignError('');
  }, [statusFilter, branchFilter, yearFilter, examFilter]);

  return (
    <div>
      <PageHeader
        title="User Management — Candidates"
        subtitle="Approve Google registrations, then assign exams. Both steps are required before a student can start."
        actions={
          <Button
            variant="secondary"
            disabled={filteredCandidates.length === 0}
            onClick={exportCandidates}
          >
            Export CSV ({filteredCandidates.length})
          </Button>
        }
      />

      {/* Assign Exam Modal */}
      {assignModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-slate-900">Assign Exam to {assignModal.student.full_name}</h2>
            <p className="mt-1 text-xs text-slate-500">
              Select which published exam(s) to assign. The student can start the exam immediately after.
            </p>
            <div className="mt-4 space-y-2">
              {publishedExams.length === 0 && (
                <p className="text-sm text-amber-800">No published exams available. Publish an exam first from Exam Management.</p>
              )}
              {publishedExams.map((exam) => (
                <label key={exam.id} className="flex items-center gap-3 rounded-lg border border-slate-200 p-3 cursor-pointer hover:bg-diaspark-50">
                  <input
                    type="checkbox"
                    checked={assigningExams.includes(exam.id)}
                    onChange={(e) =>
                      setAssigningExams((prev) =>
                        e.target.checked ? [...prev, exam.id] : prev.filter((id) => id !== exam.id)
                      )
                    }
                    className="h-4 w-4 rounded border-diaspark-600 text-diaspark-700"
                  />
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{exam.title}</p>
                    <p className="text-xs text-slate-500">{exam.exam_code} · {exam.duration_minutes} mins · {exam.total_questions} questions</p>
                  </div>
                </label>
              ))}
            </div>
            {assignMsg && (
              <p className="mt-3 rounded-lg bg-diaspark-50 p-3 text-sm font-semibold text-diaspark-900">{assignMsg}</p>
            )}
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="outline" onClick={() => { setAssignModal(null); setAssignMsg(''); }}>
                {assignMsg ? 'Close' : 'Skip for Now'}
              </Button>
              {!assignMsg && (
                <Button loading={assigning} disabled={assigningExams.length === 0} onClick={submitAssign}>
                  Assign Exam(s)
                </Button>
              )}
            </div>
          </div>
        </div>
      )}

      {loadError && (
        <p className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{loadError}</p>
      )}
      {profileChangeError && (
        <p className="mb-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">{profileChangeError}</p>
      )}

      {/* Pending Approvals */}
      {students.some((s) => s.account_status === 'PENDING_APPROVAL') && (
        <Card title="New Google Registrations — Approval Required" className="mb-5">
          <div className="space-y-4">
            {students
              .filter((s) => s.account_status === 'PENDING_APPROVAL')
              .map((student) => (
                <div key={student.id} className="rounded-xl border border-amber-200 bg-amber-50/50 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <p className="font-semibold text-slate-900">{student.student_code} · {student.full_name}</p>
                      <p className="text-xs text-slate-600">{student.email} · {student.mobile_number}</p>
                      <p className="mt-1 text-[11px] text-slate-500">Submitted {new Date(student.created_at).toLocaleString()}</p>
                    </div>
                    <Badge tone="amber">PENDING APPROVAL</Badge>
                  </div>
                  <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                    {[
                      ['College', student.college_name],
                      ['Reg. Number', student.registration_number],
                      ['Branch', student.branch],
                      ['Academic Year', student.academic_year],
                      ['Graduation Year', student.graduation_year],
                      ['CGPA', student.cgpa],
                      ['Semester', student.semester],
                      ['10th / 12th', `${student.marks_10th ?? '—'}% / ${student.marks_12th ?? '—'}%`],
                    ].map(([label, value]) => (
                      <div key={label} className="rounded-lg border border-slate-200 bg-white p-3 text-xs">
                        <p className="font-semibold text-slate-700">{label}</p>
                        <p className="mt-1 text-slate-600">{value ?? '—'}</p>
                      </div>
                    ))}
                  </div>
                  <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                    <p className="text-xs text-amber-800 font-medium">
                      ⚠ After approval you must also assign an exam — otherwise the student sees no exam button.
                    </p>
                    <Button size="sm" onClick={() => approveThenAssign(student)}>
                      Approve & Assign Exam →
                    </Button>
                  </div>
                </div>
              ))}
          </div>
        </Card>
      )}

      {/* Profile Change Requests */}
      {profileChangeRequests.length > 0 && (
        <Card title="Student Profile Changes — Approval Required" className="mb-5">
          <div className="space-y-4">
            {profileChangeRequests.map((request) => (
              <div key={request.id} className="rounded-xl border border-amber-200 bg-amber-50/50 p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="font-semibold text-slate-900">{request.student_code} · {request.full_name}</p>
                    <p className="text-xs text-slate-600">{request.email}</p>
                    <p className="mt-1 text-[11px] text-slate-500">Submitted {new Date(request.submitted_at).toLocaleString()}</p>
                  </div>
                  <Badge tone="amber">PENDING REVIEW</Badge>
                </div>
                <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                  {profileChangeFields.map(([key, label]) => {
                    const displayKey = key === 'college_id' ? 'college_name' : key;
                    const current = request.current_values?.[displayKey];
                    const proposed = request.proposed_values?.[displayKey];
                    return (
                      <div key={key} className="rounded-lg border border-slate-200 bg-white p-3 text-xs">
                        <p className="font-semibold text-slate-700">{label}</p>
                        <p className="mt-1 text-slate-500">Current: {current ?? '—'}</p>
                        <p className="text-diaspark-800">Requested: {proposed ?? '—'}</p>
                      </div>
                    );
                  })}
                </div>
                <div className="mt-4 flex justify-end gap-2">
                  <Button size="sm" variant="outline" onClick={() => reviewProfileChange(request.id, 'REJECT')}>Reject</Button>
                  <Button size="sm" onClick={() => reviewProfileChange(request.id, 'APPROVE')}>Approve Changes</Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Students Table */}
      <Card>
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Search by name, email, or Candidate ID..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && load()}
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm"
            />
          </div>
          <select
            value={collegeFilter}
            onChange={(e) => setCollegeFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Colleges</option>
            {colleges.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <Button variant="secondary" onClick={load}>Filter</Button>
        </div>

        <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          <select
            aria-label="Filter by account status"
            value={statusFilter}
            onChange={(event) => setStatusFilter(event.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All statuses</option>
            <option value="ACTIVE">Active</option>
            <option value="INACTIVE">Inactive</option>
            <option value="PENDING_APPROVAL">Pending approval</option>
          </select>
          <select
            aria-label="Filter by branch"
            value={branchFilter}
            onChange={(event) => setBranchFilter(event.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All branches</option>
            {[...new Set(students.map((student) => student.branch).filter(Boolean))]
              .sort((a, b) => a.localeCompare(b))
              .map((branch) => <option key={branch} value={branch}>{branch}</option>)}
          </select>
          <select
            aria-label="Filter by graduation year"
            value={yearFilter}
            onChange={(event) => setYearFilter(event.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All graduation years</option>
            {[...new Set(students.map((student) => student.graduation_year).filter(Boolean))]
              .sort((a, b) => a - b)
              .map((year) => <option key={year} value={year}>{year}</option>)}
          </select>
          <select
            aria-label="Filter by exam assignment"
            value={examFilter}
            onChange={(event) => setExamFilter(event.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">Any exam assignment</option>
            <option value="unassigned">No exam assigned</option>
            {publishedExams.map((exam) => (
              <option key={exam.id} value={exam.id}>{exam.title}</option>
            ))}
          </select>
        </div>

        {bulkAssignMessage && (
          <p role="status" className="mb-3 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
            {bulkAssignMessage}
          </p>
        )}
        {bulkAssignError && (
          <p role="alert" className="mb-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {bulkAssignError}
          </p>
        )}
        {selectedStudentIds.length > 0 && (
          <div className="mb-4 flex flex-wrap items-center gap-3 rounded-lg border border-diaspark-200 bg-diaspark-50 p-3">
            <span className="text-sm font-semibold text-diaspark-900">
              {selectedStudentIds.length} active candidate(s) selected
            </span>
            <select
              aria-label="Select exam for bulk assignment"
              value={bulkExamId}
              onChange={(event) => setBulkExamId(event.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Choose a published exam</option>
              {publishedExams.map((exam) => (
                <option key={exam.id} value={exam.id}>{exam.title}</option>
              ))}
            </select>
            <Button
              size="sm"
              loading={bulkAssigning}
              disabled={!bulkExamId}
              onClick={submitBulkAssign}
            >
              Assign to Selected
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={bulkAssigning}
              onClick={() => setSelectedStudentIds([])}
            >
              Clear Selection
            </Button>
          </div>
        )}

        {loading ? <Spinner label="Loading candidates..." /> : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-diaspark-50/70 text-xs font-semibold uppercase text-diaspark-900">
                    <th className="px-4 py-3">
                      <input
                        type="checkbox"
                        aria-label="Select all active candidates matching these filters"
                        checked={allCandidatesSelected}
                        onChange={toggleVisibleSelection}
                        disabled={selectableCandidateIds.length === 0}
                        className="h-4 w-4 rounded border-slate-300"
                      />
                    </th>
                    {[
                      ['student_code', 'Candidate ID'],
                      ['full_name', 'Name & Email'],
                      ['college_name', 'College'],
                      ['branch_year', 'Branch / Year'],
                      ['registration_number', 'Reg. No'],
                      ['account_status', 'Status'],
                    ].map(([key, label]) => (
                      <th
                        key={key}
                        aria-sort={
                          sortConfig?.key === key
                            ? sortConfig.direction === 'asc' ? 'ascending' : 'descending'
                            : 'none'
                        }
                        className="px-4 py-3"
                      >
                        <button
                          type="button"
                          onClick={() => toggleSort(key)}
                          className="hover:text-diaspark-700"
                        >
                          {label}{sortConfig?.key === key ? (sortConfig.direction === 'asc' ? ' ↑' : ' ↓') : ''}
                        </button>
                      </th>
                    ))}
                    <th className="px-4 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {sortedCandidates.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="px-4 py-8 text-center text-sm text-slate-500">
                        No candidates match these filters.
                      </td>
                    </tr>
                  ) : sortedCandidates.map((student) => (
                    <tr key={student.id} className="hover:bg-diaspark-50/30">
                      <td className="px-4 py-3">
                        <input
                          type="checkbox"
                          aria-label={`Select ${student.full_name}`}
                          checked={selectedStudentIds.includes(student.id)}
                          onChange={() => toggleCandidateSelection(student.id)}
                          disabled={!student.is_active}
                          className="h-4 w-4 rounded border-slate-300"
                        />
                      </td>
                      <td className="px-4 py-3 font-semibold text-diaspark-800">{student.student_code}</td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-900">{student.full_name}</div>
                        <div className="text-xs text-slate-500">{student.email}</div>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">{student.college_name}</td>
                      <td className="px-4 py-3 text-xs text-slate-600">{student.branch} • {student.graduation_year}</td>
                      <td className="px-4 py-3 text-xs text-slate-600">{student.registration_number}</td>
                      <td className="px-4 py-3">
                        <Badge tone={student.account_status === 'ACTIVE' ? 'green' : 'amber'}>
                          {student.account_status === 'PENDING_APPROVAL' ? 'PENDING' : student.account_status}
                        </Badge>
                      </td>
                      <td className="px-4 py-3 text-right">
                        {student.is_active ? (
                          <div className="flex items-center justify-end gap-2">
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => {
                                setAssignModal({ student });
                                setAssigningExams(publishedExams.map((exam) => exam.id));
                                setAssignMsg('');
                              }}
                            >
                              Assign Exam
                            </Button>
                            <Button size="sm" variant="outline" onClick={() => setCandidateActive(student, false)}>
                              Deactivate
                            </Button>
                          </div>
                        ) : (
                          <Button size="sm" onClick={() => approveThenAssign(student)}>
                            Approve & Assign →
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
