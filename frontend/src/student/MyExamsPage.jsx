import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ClipboardList, Clock, Shield, UserRound } from 'lucide-react';
import { collegesApi, studentExamApi } from '../services/endpoints';
import { Badge, Button, Card, EmptyState, PageHeader, Spinner } from '../components/UI';
import { formatDateTime } from '../utils/formatters';

const emptyProfileForm = {
  full_name: '',
  mobile_number: '',
  college_id: '',
  registration_number: '',
  branch: '',
  academic_year: '',
  graduation_year: '',
  cgpa: '',
  semester: '',
  marks_10th: '',
  marks_12th: '',
};

const profileFields = [
  ['Full Name', 'full_name'],
  ['Phone', 'mobile_number'],
  ['College', 'college_name'],
  ['Registration Number', 'registration_number'],
  ['Branch', 'branch'],
  ['Academic Year', 'academic_year'],
  ['Graduation Year', 'graduation_year'],
  ['CGPA', 'cgpa'],
  ['Semester', 'semester'],
  ['10th Marks (%)', 'marks_10th'],
  ['12th Marks (%)', 'marks_12th'],
];

export default function MyExamsPage() {
  const [exams, setExams] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [profile, setProfile] = useState(null);
  const [profileForm, setProfileForm] = useState(emptyProfileForm);
  const [colleges, setColleges] = useState([]);
  const [profileLoading, setProfileLoading] = useState(true);
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileError, setProfileError] = useState('');
  const [profileMessage, setProfileMessage] = useState('');
  const [showProfileForm, setShowProfileForm] = useState(false);

  useEffect(() => {
    studentExamApi
      .myExams()
      .then((res) => setExams(res.data || []))
      .catch((err) => {
        setErrorMsg(
          err.response?.data?.detail || 'Unable to load your assigned examinations.'
        );
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    Promise.all([studentExamApi.myProfile(), collegesApi.publicList()])
      .then(([profileRes, collegeRes]) => {
        const currentProfile = profileRes.data;
        setProfile(currentProfile);
        setColleges(collegeRes.data || []);
        setProfileForm({
          full_name: currentProfile.full_name || '',
          mobile_number: currentProfile.mobile_number || '',
          college_id: currentProfile.college_id || '',
          registration_number: currentProfile.registration_number || '',
          branch: currentProfile.branch || '',
          academic_year: currentProfile.academic_year || '',
          graduation_year: currentProfile.graduation_year || '',
          cgpa: currentProfile.cgpa ?? '',
          semester: currentProfile.semester || '',
          marks_10th: currentProfile.marks_10th ?? '',
          marks_12th: currentProfile.marks_12th ?? '',
        });
        if (!currentProfile.profile_complete) setShowProfileForm(true);
      })
      .catch((error) => {
        setProfileError(
          error.response?.data?.detail || 'Unable to load candidate profile details.'
        );
      })
      .finally(() => setProfileLoading(false));
  }, []);

  const submitProfileChange = async (event) => {
    event.preventDefault();
    setProfileSaving(true);
    setProfileError('');
    setProfileMessage('');
    try {
      const response = await studentExamApi.requestProfileChange({
        ...profileForm,
        graduation_year: Number(profileForm.graduation_year),
        cgpa: Number(profileForm.cgpa),
        marks_10th: Number(profileForm.marks_10th),
        marks_12th: Number(profileForm.marks_12th),
      });
      setProfile((current) => ({
        ...current,
        latest_profile_change: {
          status: 'PENDING',
          submitted_at: new Date().toISOString(),
          review_note: null,
        },
      }));
      setProfileMessage(response.data.message);
      setShowProfileForm(false);
      const examResponse = await studentExamApi.myExams();
      setExams(examResponse.data || []);
    } catch (error) {
      setProfileError(
        error.response?.data?.detail || 'Unable to submit profile changes for approval.'
      );
    } finally {
      setProfileSaving(false);
    }
  };

  if (loading) return <Spinner label="Loading assigned examinations..." />;

  const profilePending = profile?.latest_profile_change?.status === 'PENDING';
  const profileReady = Boolean(profile?.profile_complete) && !profilePending;

  return (
    <div>
      <PageHeader
        title="My Examinations"
        subtitle="Select an assigned examination below to review instructions and begin."
      />

      <Card
        title="Candidate Profile"
        subtitle="Verify your details before starting an examination. Candidate ID and login email are admin-controlled."
        className="mb-5"
      >
        {profileLoading ? (
          <Spinner label="Loading candidate details..." />
        ) : profileError && !profile ? (
          <p className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {profileError}
          </p>
        ) : profile ? (
          <>
            <div className="mb-4 grid gap-2 rounded-lg bg-diaspark-50 p-3 text-xs sm:grid-cols-2">
              <p><strong>Candidate ID:</strong> {profile.student_code}</p>
              <p><strong>Email:</strong> {profile.email}</p>
            </div>

            {profilePending && (
              <p className="mb-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
                Your profile update is waiting for Admin approval. Examinations cannot be started until it is reviewed.
              </p>
            )}
            {profile.latest_profile_change?.status === 'REJECTED' && (
              <p className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
                Your previous profile request was rejected.
                {profile.latest_profile_change.review_note
                  ? ` Admin note: ${profile.latest_profile_change.review_note}`
                  : ' Please correct the details and submit another request.'}
              </p>
            )}
            {profileMessage && (
              <p className="mb-4 rounded-lg border border-diaspark-200 bg-diaspark-50 p-3 text-sm text-diaspark-900">
                {profileMessage}
              </p>
            )}
            {profileError && (
              <p className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                {profileError}
              </p>
            )}

            {!showProfileForm ? (
              <>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {profileFields.map(([label, key]) => (
                    <div key={key} className="rounded-lg border border-slate-200 p-3">
                      <p className="text-[11px] font-medium text-slate-500">{label}</p>
                      <p className="mt-1 text-sm font-semibold text-slate-800">
                        {profile[key] ?? '—'}
                      </p>
                    </div>
                  ))}
                </div>
                {!profile.profile_complete && (
                  <p className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
                    Complete all required details and get Admin approval before starting an exam.
                  </p>
                )}
                {!profilePending && (
                  <div className="mt-4 flex justify-end">
                    <Button variant="outline" onClick={() => setShowProfileForm(true)}>
                      <UserRound className="h-4 w-4" />
                      Request Profile Update
                    </Button>
                  </div>
                )}
              </>
            ) : (
              <form onSubmit={submitProfileChange} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">Full Name *</label>
                  <input required minLength={2} maxLength={150} value={profileForm.full_name}
                    onChange={(event) => setProfileForm({ ...profileForm, full_name: event.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">Phone *</label>
                  <input required minLength={10} maxLength={15} value={profileForm.mobile_number}
                    onChange={(event) => setProfileForm({ ...profileForm, mobile_number: event.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">College *</label>
                  <select required value={profileForm.college_id}
                    onChange={(event) => setProfileForm({ ...profileForm, college_id: event.target.value })}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm">
                    <option value="">Select college</option>
                    {colleges.map((college) => (
                      <option key={college.id} value={college.id}>{college.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">Registration Number *</label>
                  <input required minLength={2} maxLength={100} value={profileForm.registration_number}
                    onChange={(event) => setProfileForm({ ...profileForm, registration_number: event.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">Branch *</label>
                  <input required minLength={2} maxLength={100} value={profileForm.branch}
                    onChange={(event) => setProfileForm({ ...profileForm, branch: event.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">Academic Year *</label>
                  <input required minLength={2} maxLength={30} value={profileForm.academic_year}
                    onChange={(event) => setProfileForm({ ...profileForm, academic_year: event.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">Graduation Year *</label>
                  <input required type="number" min="2020" max="2035" value={profileForm.graduation_year}
                    onChange={(event) => setProfileForm({ ...profileForm, graduation_year: event.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">CGPA (0–10) *</label>
                  <input required type="number" min="0" max="10" step="0.01" value={profileForm.cgpa}
                    onChange={(event) => setProfileForm({ ...profileForm, cgpa: event.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">Current Semester *</label>
                  <input required maxLength={20} value={profileForm.semester}
                    onChange={(event) => setProfileForm({ ...profileForm, semester: event.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">10th Marks (%) *</label>
                  <input required type="number" min="0" max="100" step="0.01" value={profileForm.marks_10th}
                    onChange={(event) => setProfileForm({ ...profileForm, marks_10th: event.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">12th Marks (%) *</label>
                  <input required type="number" min="0" max="100" step="0.01" value={profileForm.marks_12th}
                    onChange={(event) => setProfileForm({ ...profileForm, marks_12th: event.target.value })}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
                </div>
                <div className="sm:col-span-2 lg:col-span-3 flex flex-wrap items-center justify-between gap-3">
                  <p className="text-xs text-amber-800">
                    Candidate ID and email cannot be changed here. Submitted edits require Admin approval.
                  </p>
                  <div className="flex gap-2">
                    {profile.profile_complete && (
                      <Button type="button" variant="outline" onClick={() => setShowProfileForm(false)}>
                        Cancel
                      </Button>
                    )}
                    <Button type="submit" loading={profileSaving}>
                      Submit for Admin Approval
                    </Button>
                  </div>
                </div>
              </form>
            )}
          </>
        ) : null}
      </Card>

      {errorMsg ? (
        <EmptyState
          icon={Shield}
          title="Candidate Access Pending or Restricted"
          description={errorMsg}
        />
      ) : exams.length === 0 ? (
        <EmptyState
          icon={ClipboardList}
          title="No Examinations Assigned"
          description="You currently have no active aptitude or technical examinations assigned."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {exams.map((exam) => {
            const canStart =
              exam.status === 'AVAILABLE' &&
              exam.can_start &&
              profileReady &&
              !exam.profile_review_pending &&
              exam.registration_eligible;
            const canResume = exam.status === 'IN_PROGRESS' && exam.can_start;
            const isAccessible = canStart || canResume;

            return (
              <Card key={exam.exam_id} className="flex flex-col justify-between">
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <span className="text-xs font-semibold text-diaspark-700">{exam.exam_code}</span>
                      <h3 className="mt-0.5 text-lg font-bold text-slate-900">{exam.title}</h3>
                      <p className="mt-1 text-[11px] text-slate-500">
                        Candidate ID: {exam.candidate_id} · Exam ID: {exam.exam_id}
                      </p>
                    </div>
                    <Badge tone={isAccessible ? 'amber' : exam.status === 'DISQUALIFIED' ? 'red' : 'green'}>
                      {exam.status || exam.assignment_status}
                    </Badge>
                  </div>
                  {exam.description && (
                    <p className="mt-2 text-sm text-slate-600">{exam.description}</p>
                  )}
                  {exam.paper_exam_mode && (
                    <p className="mt-3 rounded-lg border border-diaspark-200 bg-diaspark-50 p-3 text-xs text-diaspark-900">
                      Uploaded paper exam: open the paper after starting, then submit A-D answers online for automatic marking.
                    </p>
                  )}
                  {exam.paper_setup_required && (
                    <p role="alert" className="mt-3 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
                      {exam.paper_setup_message || 'The administrator must finish setting up this paper exam before it can start.'}
                    </p>
                  )}
                  {['AVAILABLE', 'ASSIGNED'].includes(exam.status) && !exam.registration_eligible && (
                    <p className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                      Candidate details had to be submitted by {formatDateTime(exam.registration_deadline_at)} (24 hours before the exam window opened).
                    </p>
                  )}

                  <div className="mt-4 grid grid-cols-2 gap-2 rounded-xl bg-diaspark-50/70 p-3 text-xs text-slate-700">
                    <div className="flex items-center gap-1.5">
                      <Clock className="h-3.5 w-3.5 text-diaspark-700" />
                      <span>Duration: {exam.duration_minutes} mins</span>
                    </div>
                    <div>Questions: {exam.total_questions}</div>
                    <div className="col-span-2 text-slate-500">
                      Window (IST): {formatDateTime(exam.start_window)} – {formatDateTime(exam.end_window)}
                    </div>
                  </div>
                </div>

                <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4">
                  <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                    <Shield className="h-3.5 w-3.5 text-diaspark-700" />
                    Proctored Assessment
                  </span>

                  {isAccessible ? (
                    <Link
                      to={`/student/exam/${exam.exam_id}`}
                      className="rounded-lg bg-diaspark-700 px-4 py-2 text-xs font-semibold text-white hover:bg-diaspark-800 transition"
                    >
                      {canResume ? 'Resume Examination' : 'Review Rules & Start'}
                    </Link>
                  ) : exam.status === 'AVAILABLE' && exam.paper_setup_required ? (
                    <span className="text-right text-xs font-medium text-amber-800">
                      Paper setup incomplete
                    </span>
                  ) : exam.status === 'AVAILABLE' && !canStart && (
                    profilePending || exam.profile_review_pending || !profileReady
                  ) ? (
                    <button
                      type="button"
                      onClick={() => setShowProfileForm(true)}
                      className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-2 text-xs font-semibold text-amber-900"
                    >
                      {profilePending || exam.profile_review_pending
                        ? 'Awaiting Profile Approval'
                        : 'Complete Candidate Profile'}
                    </button>
                  ) : exam.status === 'AVAILABLE' && !canStart && !exam.registration_eligible ? (
                    <span className="text-right text-xs font-medium text-amber-800">
                      Registration deadline passed
                    </span>
                  ) : (
                    <span className="text-xs font-medium text-slate-600">
                      {exam.status === 'UNDER_REVIEW'
                        ? 'Pending administrator review'
                        : exam.status === 'RESTRICTED'
                          ? 'Access restricted'
                          : exam.status === 'DISQUALIFIED'
                            ? 'Disqualified'
                            : exam.status === 'EXPIRED'
                              ? 'Examination window expired'
                              : exam.status === 'SUBMITTED'
                                ? 'Submission recorded'
                                : 'Not currently available'}
                    </span>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
