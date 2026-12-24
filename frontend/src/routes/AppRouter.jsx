import React, { useEffect, useRef } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { Spinner } from '../components/UI';
import { getHomeRouteForRole } from '../utils/formatters';
import { createExamEventId, studentExamApi } from '../services/endpoints';

import LoginPage from '../pages/LoginPage';
import StudentRegistrationPage from '../pages/StudentRegistrationPage';
import UnauthorizedPage from '../pages/UnauthorizedPage';
import NotFoundPage from '../pages/NotFoundPage';

import AdminLayout from '../layouts/AdminLayout';
import StudentLayout from '../layouts/StudentLayout';
import ExamFocusLayout from '../layouts/ExamFocusLayout';
import InterviewerLayout from '../layouts/InterviewerLayout';

import AdminDashboard from '../admin/AdminDashboard';
import CollegesPage from '../admin/CollegesPage';
import StudentsPage from '../admin/StudentsPage';
import CampusDrivesPage from '../admin/CampusDrivesPage';
import ExaminationsPage from '../admin/ExaminationsPage';
import LiveMonitoringPage from '../admin/LiveMonitoringPage';
import ResultsPage from '../admin/ResultsPage';
import ExcelReportsPage from '../admin/ExcelReportsPage';
import InterviewManagementPage from '../admin/InterviewManagementPage';
import SecuritySettingsPage from '../admin/SecuritySettingsPage';
import EmployeesPage from '../admin/EmployeesPage';
import AuditLogsPage from '../admin/AuditLogsPage';

import MyExamsPage from '../student/MyExamsPage';
import ExamRunnerPage from '../student/ExamRunnerPage';

import InterviewerDashboard from '../interviewer/InterviewerDashboard';
import AssignedInterviewsPage from '../interviewer/AssignedInterviewsPage';
import EvaluationFormPage from '../interviewer/EvaluationFormPage';
import SubmittedFeedbackPage from '../interviewer/SubmittedFeedbackPage';

function ProtectedRoute({ allowedRoles, children }) {
  const { user, loading } = useAuth();
  if (loading) return <Spinner label="Verifying session..." />;
  if (!user) return <Navigate to="/login" replace />;
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to="/unauthorized" replace />;
  }
  return children;
}

function RootRedirect() {
  const { user, loading } = useAuth();
  if (loading) return <Spinner label="Loading Diaspark Hiring..." />;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={getHomeRouteForRole(user.role)} replace />;
}

function ActiveExamNavigationGuard() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const logoutStarted = useRef(false);
  const examToken = sessionStorage.getItem('diaspark_exam_session_token');
  const attemptId = sessionStorage.getItem('diaspark_exam_attempt_id');
  const examRoute = sessionStorage.getItem('diaspark_exam_route');
  const mustLogout =
    user?.role === 'STUDENT' &&
    Boolean(examToken && attemptId && examRoute) &&
    location.pathname !== examRoute;

  useEffect(() => {
    if (!mustLogout || logoutStarted.current) return;
    logoutStarted.current = true;
    const endExamAndLogout = async () => {
      try {
        await studentExamApi.logActivity(attemptId, {
          event_id: createExamEventId(),
          event_type: 'TAB_SWITCH',
          details: { reason: 'navigated_away_from_exam' },
        });
      } catch (error) {
        console.error('Unable to record leaving the examination page', error);
      } finally {
        sessionStorage.removeItem('diaspark_exam_session_token');
        sessionStorage.removeItem('diaspark_exam_attempt_id');
        sessionStorage.removeItem('diaspark_exam_route');
        await logout();
        navigate('/login', { replace: true });
      }
    };
    void endExamAndLogout();
  }, [attemptId, logout, mustLogout, navigate]);

  if (!mustLogout) return null;
  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/85 p-6">
      <div className="max-w-md rounded-2xl bg-white p-6 text-center shadow-xl">
        <h2 className="text-lg font-bold text-slate-900">Exam session ended</h2>
        <p className="mt-2 text-sm text-slate-700">
          Leaving the examination page ends your attempt and signs you out.
        </p>
      </div>
    </div>
  );
}

export default function AppRouter() {
  return (
    <BrowserRouter>
      <ActiveExamNavigationGuard />
      <Routes>
        <Route path="/" element={<RootRedirect />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/student/register" element={<StudentRegistrationPage />} />
        <Route path="/unauthorized" element={<UnauthorizedPage />} />

        {/* Admin, HR & Examiner Routes */}
        <Route
          path="/admin"
          element={
            <ProtectedRoute allowedRoles={['SUPER_ADMIN', 'HR_ADMIN', 'EXAMINER']}>
              <AdminLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<Navigate to="dashboard" replace />} />
          <Route path="dashboard" element={<AdminDashboard />} />
          <Route
            path="colleges"
            element={
              <ProtectedRoute allowedRoles={['SUPER_ADMIN', 'HR_ADMIN']}>
                <CollegesPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="students"
            element={
              <ProtectedRoute allowedRoles={['SUPER_ADMIN', 'HR_ADMIN']}>
                <StudentsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="drives"
            element={
              <ProtectedRoute allowedRoles={['SUPER_ADMIN', 'HR_ADMIN']}>
                <CampusDrivesPage />
              </ProtectedRoute>
            }
          />
          <Route path="questions" element={<Navigate to="/admin/exams" replace />} />
          <Route path="exams" element={<ExaminationsPage />} />
          <Route
            path="live-monitoring"
            element={
              <ProtectedRoute allowedRoles={['SUPER_ADMIN', 'HR_ADMIN']}>
                <LiveMonitoringPage />
              </ProtectedRoute>
            }
          />
          <Route path="results" element={<ResultsPage />} />
          <Route
            path="reports"
            element={
              <ProtectedRoute allowedRoles={['SUPER_ADMIN', 'HR_ADMIN']}>
                <ExcelReportsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="interviews"
            element={
              <ProtectedRoute allowedRoles={['SUPER_ADMIN', 'HR_ADMIN']}>
                <InterviewManagementPage />
              </ProtectedRoute>
            }
          />
          <Route path="security" element={<SecuritySettingsPage />} />
          <Route
            path="employees"
            element={
              <ProtectedRoute allowedRoles={['SUPER_ADMIN']}>
                <EmployeesPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="audit-logs"
            element={
              <ProtectedRoute allowedRoles={['SUPER_ADMIN', 'HR_ADMIN']}>
                <AuditLogsPage />
              </ProtectedRoute>
            }
          />
        </Route>

        {/* Student Portal Routes */}
        <Route
          path="/student"
          element={
            <ProtectedRoute allowedRoles={['STUDENT']}>
              <StudentLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<Navigate to="exams" replace />} />
          <Route path="dashboard" element={<Navigate to="/student/exams" replace />} />
          <Route path="exams" element={<MyExamsPage />} />
        </Route>

        {/* Distraction-free Examination Runner Route */}
        <Route
          path="/student/exam"
          element={
            <ProtectedRoute allowedRoles={['STUDENT']}>
              <ExamFocusLayout />
            </ProtectedRoute>
          }
        >
          <Route path=":examId" element={<ExamRunnerPage />} />
        </Route>

        {/* Interviewer Routes */}
        <Route
          path="/interviewer"
          element={
            <ProtectedRoute allowedRoles={['INTERVIEWER']}>
              <InterviewerLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<Navigate to="dashboard" replace />} />
          <Route path="dashboard" element={<InterviewerDashboard />} />
          <Route path="assigned" element={<AssignedInterviewsPage />} />
          <Route path="evaluate" element={<EvaluationFormPage />} />
          <Route path="submitted" element={<SubmittedFeedbackPage />} />
        </Route>

        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </BrowserRouter>
  );
}
