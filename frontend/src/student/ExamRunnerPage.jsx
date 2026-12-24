import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Maximize2,
  Send,
  ShieldAlert,
  WifiOff,
} from 'lucide-react';
import { createExamEventId, studentExamApi } from '../services/endpoints';
import { useExamProctoring } from '../hooks/useExamProctoring';
import { useAuth } from '../context/AuthContext';
import { Button, Card, Modal, Spinner } from '../components/UI';
import { formatDateTime, formatDurationSeconds } from '../utils/formatters';

const SUBMISSION_CONFIRMATION =
  'Your aptitude assessment has been successfully submitted. Thank you for participating in the Diaspark Hiring recruitment process.';

export default function ExamRunnerPage() {
  const { examId } = useParams();
  const navigate = useNavigate();
  const { logout } = useAuth();

  const [phase, setPhase] = useState('INSTRUCTIONS'); // INSTRUCTIONS | ACTIVE | SUBMITTED
  const [accessState, setAccessState] = useState('LOADING');
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [networkError, setNetworkError] = useState(false);
  const [securityPaused, setSecurityPaused] = useState(false);
  const [paperExamMode, setPaperExamMode] = useState(false);
  const [paperStructuredMode, setPaperStructuredMode] = useState(false);
  const [paperFileUrl, setPaperFileUrl] = useState('');
  const [paperFileType, setPaperFileType] = useState('');
  const [paperFileLoading, setPaperFileLoading] = useState(false);
  const [paperFileError, setPaperFileError] = useState('');
  const [profileForm, setProfileForm] = useState({
    full_name: '',
    mobile_number: '',
    registration_number: '',
    branch: '',
    academic_year: '',
    graduation_year: '',
    cgpa: '',
    semester: '',
    marks_10th: '',
    marks_12th: '',
    college_name: '',
    email: '',
  });
  const [profileLoaded, setProfileLoaded] = useState(false);

  const [examMeta, setExamMeta] = useState(null);
  const [attemptId, setAttemptId] = useState(null);
  const [securitySettings, setSecuritySettings] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [currentIdx, setCurrentIdx] = useState(0);

  // Answers map: { [attempt_question_id]: { selected_option_id } }
  const [answersMap, setAnswersMap] = useState({});
  const [remainingSeconds, setRemainingSeconds] = useState(0);
  const [violationBanner, setViolationBanner] = useState(null);
  const [confirmSubmitOpen, setConfirmSubmitOpen] = useState(false);
  const [submittedMessage, setSubmittedMessage] = useState(
    'Your aptitude assessment has been successfully submitted. Thank you for participating in the Diaspark Hiring recruitment process.'
  );
  const [completionStatus, setCompletionStatus] = useState('SUBMITTED');
  const [consentChecked, setConsentChecked] = useState(false);

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const autoSubmittingRef = useRef(false);
  const faceCheckInFlightRef = useRef(false);
  const pendingAnswersRef = useRef({});
  const flushingAnswersRef = useRef(false);

  useEffect(() => {
    let active = true;
    Promise.all([
      studentExamApi.myExams(),
      studentExamApi.myProfile().catch(() => null),
    ])
      .then(([res, profileRes]) => {
        if (!active) return;
        if (profileRes?.data) {
          const p = profileRes.data;
          setProfileForm({
            full_name: p.full_name || '',
            mobile_number: p.mobile_number || '',
            registration_number: p.registration_number || '',
            branch: p.branch || '',
            academic_year: p.academic_year || '',
            graduation_year: p.graduation_year ? String(p.graduation_year) : '',
            cgpa: p.cgpa !== null && p.cgpa !== undefined ? String(p.cgpa) : '',
            semester: p.semester || '',
            marks_10th:
              p.marks_10th !== null && p.marks_10th !== undefined ? String(p.marks_10th) : '',
            marks_12th:
              p.marks_12th !== null && p.marks_12th !== undefined ? String(p.marks_12th) : '',
            college_name: p.college_name || '',
            email: p.email || '',
          });
          setProfileLoaded(true);
        }
        const match = (res.data || []).find((e) => String(e.exam_id) === String(examId));
        if (match) {
          setExamMeta(match);
          setPaperExamMode(Boolean(match.paper_exam_mode));
          if (match.paper_setup_required) {
            setErrorMsg(
              match.paper_setup_message ||
                'This uploaded-paper exam is not ready. Ask the administrator to complete its answer key.'
            );
            setAccessState('NOT_READY');
            return;
          }
          setAccessState('AUTHORIZED');
          if (['SUBMITTED', 'UNDER_REVIEW', 'DISQUALIFIED', 'EXPIRED', 'RESTRICTED'].includes(match.status)) {
            setPhase('SUBMITTED');
            setCompletionStatus(match.status);
            setSubmittedMessage(
              match.status === 'DISQUALIFIED'
                ? 'This examination attempt has been disqualified. Contact an administrator if you believe this is an error.'
                : match.status === 'UNDER_REVIEW' || match.status === 'RESTRICTED'
                ? 'This examination attempt is restricted and awaiting administrator review.'
                : match.status === 'EXPIRED'
                ? 'The examination window or attempt has expired.'
                : SUBMISSION_CONFIRMATION
            );
          }
        } else {
          setAccessState('DENIED');
        }
      })
      .catch((error) => {
        if (!active) return;
        setAccessState('ERROR');
        setErrorMsg(error.response?.data?.detail || 'Unable to verify examination access.');
      });
    return () => {
      active = false;
    };
  }, [examId]);

  const stopWebcam = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  }, []);

  const clearExamSession = useCallback(() => {
    sessionStorage.removeItem('diaspark_exam_session_token');
    sessionStorage.removeItem('diaspark_exam_attempt_id');
    sessionStorage.removeItem('diaspark_exam_route');
    if (attemptId) {
      sessionStorage.removeItem(`diaspark_pending_answers_${attemptId}`);
      sessionStorage.removeItem(`diaspark_pending_security_events_${attemptId}`);
    }
  }, [attemptId]);

  const handleExamTabSwitch = useCallback(async () => {
    sessionStorage.removeItem('diaspark_exam_session_token');
    sessionStorage.removeItem('diaspark_exam_attempt_id');
    sessionStorage.removeItem('diaspark_exam_route');
    await logout();
    navigate('/login', { replace: true });
  }, [logout, navigate]);

  const handleSecurityAutoSubmit = useCallback(async (result) => {
    clearExamSession();
    setCompletionStatus(result?.status || 'UNDER_REVIEW');
    setSubmittedMessage(
      result?.message || 'The examination was ended because a security policy was triggered.'
    );
    setSecurityPaused(false);
    setPhase('SUBMITTED');
    stopWebcam();
    if (document.fullscreenElement && document.exitFullscreen) {
      document.exitFullscreen().catch(() => {});
    }
    if (['FULLSCREEN_EXIT', 'SCREEN_CAPTURE_ATTEMPT'].includes(result?.eventType)) {
      await logout();
      navigate('/login', { replace: true });
    }
  }, [clearExamSession, logout, navigate, stopWebcam]);

  const handleSecurityEnforcementFailure = useCallback((error, eventType) => {
    console.error(`Unable to record ${eventType} examination violation`, error);
    setNetworkError(true);
    setSecurityPaused(true);
    setErrorMsg('A security check could not reach the server. Reconnect before continuing; the attempt remains server-controlled.');
  }, []);

  const handleProctorWarning = useCallback((info) => {
    setSecurityPaused(false);
    setViolationBanner(
      info.message
        ? info.message
        : info.violationCount !== undefined
        ? `Security activity recorded (${info.violationCount}/${info.maxViolations}).`
        : null
    );
  }, []);

  useEffect(() => () => stopWebcam(), [stopWebcam]);

  useEffect(() => {
    if (phase !== 'ACTIVE' || !paperExamMode || paperStructuredMode || !attemptId) return undefined;

    let active = true;
    let objectUrl;
    setPaperFileUrl('');
    setPaperFileType('');
    setPaperFileError('');
    setPaperFileLoading(true);

    studentExamApi
      .downloadAttemptPaper(attemptId)
      .then((response) => {
        objectUrl = URL.createObjectURL(response.data);
        if (!active) {
          URL.revokeObjectURL(objectUrl);
          return;
        }
        setPaperFileUrl(objectUrl);
        setPaperFileType(response.data.type || response.headers['content-type'] || '');
      })
      .catch(async (error) => {
        let message = error.response?.data?.detail;
        if (!message && error.response?.data instanceof Blob) {
          try {
            const payload = JSON.parse(await error.response.data.text());
            message = payload.detail;
          } catch {
            message = '';
          }
        }
        if (active) {
          setPaperFileError(
            message || 'Could not load the uploaded examination paper. Contact an administrator.'
          );
        }
      })
      .finally(() => {
        if (active) setPaperFileLoading(false);
      });

    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [attemptId, paperExamMode, phase]);

  const handleStartExam = async () => {
    setErrorMsg('');
    if (examMeta?.status === 'AVAILABLE' && profileLoaded) {
      const requiredFields = [
        ['full_name', 'Full name'],
        ['mobile_number', 'Mobile number'],
        ['registration_number', 'Registration number'],
        ['branch', 'Branch'],
        ['academic_year', 'Academic year'],
        ['graduation_year', 'Graduation year'],
      ];
      for (const [key, label] of requiredFields) {
        if (!String(profileForm[key] || '').trim()) {
          setErrorMsg(`${label} is required in your candidate details before starting the examination.`);
          return;
        }
      }
      if (String(profileForm.mobile_number).trim().length < 10) {
        setErrorMsg('Please enter a valid 10-digit mobile number.');
        return;
      }
    }
    setLoading(true);
    let fullscreenEntered = false;
    try {
      if (examMeta?.status === 'AVAILABLE' && profileLoaded) {
        await studentExamApi.confirmProfile({
          full_name: profileForm.full_name.trim(),
          mobile_number: profileForm.mobile_number.trim(),
          registration_number: profileForm.registration_number.trim(),
          branch: profileForm.branch.trim(),
          academic_year: profileForm.academic_year.trim(),
          graduation_year: Number(profileForm.graduation_year),
          cgpa: profileForm.cgpa !== '' ? Number(profileForm.cgpa) : null,
          semester: profileForm.semester?.trim() || null,
          marks_10th: profileForm.marks_10th !== '' ? Number(profileForm.marks_10th) : null,
          marks_12th: profileForm.marks_12th !== '' ? Number(profileForm.marks_12th) : null,
        });
      }
      const policy = examMeta?.security_settings || {};
      const proctoringEnabled = policy.enable_proctoring !== false;
      let cameraPermissionGranted = false;
      let microphonePermissionGranted = false;

      if (proctoringEnabled && policy.require_fullscreen) {
        if (!document.documentElement.requestFullscreen) {
          throw new Error('Fullscreen mode is required but unavailable in this browser.');
        }
        await document.documentElement.requestFullscreen();
        fullscreenEntered = true;
      }

      if (
        proctoringEnabled &&
        (policy.enable_webcam_monitoring || policy.require_microphone)
      ) {
        if (!navigator.mediaDevices?.getUserMedia) {
          throw new Error('This browser does not support the required camera or microphone permission.');
        }
        const stream = await navigator.mediaDevices.getUserMedia({
          video: Boolean(policy.enable_webcam_monitoring),
          audio: Boolean(policy.require_microphone),
        });
        cameraPermissionGranted = stream.getVideoTracks().some((track) => track.readyState === 'live');
        microphonePermissionGranted = stream.getAudioTracks().some((track) => track.readyState === 'live');
        if (policy.enable_webcam_monitoring && !cameraPermissionGranted) {
          stream.getTracks().forEach((track) => track.stop());
          throw new Error('A working camera is required for this examination.');
        }
        if (policy.require_microphone && !microphonePermissionGranted) {
          stream.getTracks().forEach((track) => track.stop());
          throw new Error('A working microphone is required for this examination.');
        }
        streamRef.current = stream;
      }

      const startRes = await studentExamApi.startExam(examId, {
        consent_given: consentChecked,
        is_mobile: window.innerWidth < 768,
        camera_permission_granted: cameraPermissionGranted,
        microphone_permission_granted: microphonePermissionGranted,
      });
      const data = startRes.data;
      if (data.exam_session_token) {
        sessionStorage.setItem('diaspark_exam_session_token', data.exam_session_token);
        sessionStorage.setItem('diaspark_exam_attempt_id', data.attempt_id);
        sessionStorage.setItem('diaspark_exam_route', `/student/exam/${examId}`);
      }
      setAttemptId(data.attempt_id);
      setSecuritySettings(data.security_settings);
      setRemainingSeconds(data.remaining_seconds);
      setExamMeta((current) => ({
        ...current,
        candidate_id: data.candidate_id,
        exam_code: data.exam_code,
        paper_exam_mode: Boolean(data.paper_exam_mode),
      }));

      const qRes = await studentExamApi.getAttemptQuestions(data.attempt_id);
      const qData = qRes.data;
      const isPaperMode = Boolean(qData.paper_exam_mode);
      const isStructuredPaper =
        isPaperMode && Boolean(qData.has_structured_questions);
      setPaperExamMode(isPaperMode);
      setPaperStructuredMode(isStructuredPaper);
      const loadedQuestions = isPaperMode
        ? (qData.paper_questions || []).map((question) => ({
            attempt_question_id: String(question.question_number),
            question_order: question.question_number,
            category_name: 'Uploaded Paper',
            question_text:
              question.question_text ||
              'Choose the correct option for this question in the uploaded paper.',
            marks: question.marks || 0,
            negative_marks: question.negative_marks || 0,
            options: ['A', 'B', 'C', 'D'].map((label) => ({
              option_id: label,
              option_label: label,
              option_text:
                question[`option_${label.toLowerCase()}`] ||
                `Option ${label}`,
            })),
            selected_option_id: question.selected_option,
            is_marked_for_review: question.is_marked_for_review,
          }))
        : qData.questions || [];
      setQuestions(loadedQuestions);
      setRemainingSeconds(qData.remaining_seconds ?? data.remaining_seconds);

      const initialAnswers = {};
      const pendingKey = `diaspark_pending_answers_${data.attempt_id}`;
      try {
        pendingAnswersRef.current = JSON.parse(sessionStorage.getItem(pendingKey) || '{}');
        Object.entries(pendingAnswersRef.current).forEach(([questionId, answer]) => {
          if (answer && typeof answer === 'object') {
            pendingAnswersRef.current[questionId] = {
              ...answer,
              is_marked_for_review: false,
            };
          }
        });
      } catch {
        pendingAnswersRef.current = {};
        sessionStorage.removeItem(pendingKey);
      }
      loadedQuestions.forEach((q) => {
        if (q.selected_option_id) {
          initialAnswers[q.attempt_question_id] = {
            selected_option_id: q.selected_option_id || null,
            is_marked_for_review: false,
          };
        }
      });
      Object.assign(initialAnswers, pendingAnswersRef.current);
      setAnswersMap(initialAnswers);
      setPhase('ACTIVE');
    } catch (err) {
      setErrorMsg(
        err.response?.data?.detail ||
          err.message ||
          'Unable to start examination.'
      );
      stopWebcam();
      if (fullscreenEntered && document.fullscreenElement && document.exitFullscreen) {
        document.exitFullscreen().catch(() => {});
      }
    } finally {
      setLoading(false);
    }
  };

  const finalizeSubmission = useCallback(
    async (submissionType = 'MANUAL') => {
      if (!attemptId || autoSubmittingRef.current) return;
      autoSubmittingRef.current = true;
      setLoading(true);
      try {
        const res = await studentExamApi.submitAttempt(attemptId, {
          submission_type: submissionType,
        });
        if (res.data?.message) setSubmittedMessage(res.data.message);
        setCompletionStatus('SUBMITTED');
        clearExamSession();
        stopWebcam();
        if (document.fullscreenElement && document.exitFullscreen) {
          document.exitFullscreen().catch(() => {});
        }
        setConfirmSubmitOpen(false);
        setPhase('SUBMITTED');
      } catch (err) {
        if (err.response?.status === 410) {
          clearExamSession();
          stopWebcam();
          setCompletionStatus('EXPIRED');
          setSubmittedMessage(err.response?.data?.detail || 'The examination time has expired.');
          setPhase('SUBMITTED');
          return;
        }
        autoSubmittingRef.current = false;
        setErrorMsg(err.response?.data?.detail || 'Submission error. Please retry.');
      } finally {
        setLoading(false);
      }
    },
    [attemptId, clearExamSession, paperExamMode, stopWebcam]
  );

  // Server-synced countdown timer
  useEffect(() => {
    if (phase !== 'ACTIVE') return;
    const interval = setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev <= 1) {
          clearInterval(interval);
          finalizeSubmission('MANUAL');
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(interval);
  }, [phase, finalizeSubmission]);

  // Anti-cheating proctoring listeners
  useExamProctoring({
    attemptId,
    securitySettings,
    active: phase === 'ACTIVE' && securitySettings?.enable_proctoring !== false,
    onWarning: handleProctorWarning,
    onAutoSubmit: handleSecurityAutoSubmit,
    onEnforcementFailure: handleSecurityEnforcementFailure,
    onTabSwitchDetected: handleExamTabSwitch,
  });

  useEffect(() => {
    if (phase !== 'ACTIVE' || !attemptId) return undefined;
    const heartbeat = async () => {
      try {
        await studentExamApi.heartbeat(attemptId);
        setNetworkError(false);
      } catch {
        setNetworkError(true);
      }
    };
    const interval = setInterval(heartbeat, 20_000);
    return () => clearInterval(interval);
  }, [phase, attemptId]);

  useEffect(() => {
    if (phase !== 'ACTIVE' || !attemptId) return undefined;
    const pendingKey = `diaspark_pending_answers_${attemptId}`;
    const flushPendingAnswers = async () => {
      if (flushingAnswersRef.current || !navigator.onLine) return;
      const pending = pendingAnswersRef.current;
      const entries = Object.entries(pending);
      if (entries.length === 0) return;
      flushingAnswersRef.current = true;
      try {
        for (const [attemptQuestionId, answer] of entries) {
          if (paperExamMode) {
            await studentExamApi.savePaperAnswer(attemptId, {
              question_number: Number(attemptQuestionId),
              selected_option: answer.selected_option_id,
              is_marked_for_review: false,
            });
          } else {
            await studentExamApi.saveAnswer(attemptId, {
              attempt_question_id: attemptQuestionId,
              selected_option_id: answer.selected_option_id,
              is_marked_for_review: false,
            });
          }
          delete pending[attemptQuestionId];
          sessionStorage.setItem(pendingKey, JSON.stringify(pending));
        }
        setNetworkError(false);
      } catch {
        setNetworkError(true);
      } finally {
        flushingAnswersRef.current = false;
      }
    };
    const interval = setInterval(flushPendingAnswers, 15_000);
    window.addEventListener('online', flushPendingAnswers);
    void flushPendingAnswers();
    return () => {
      clearInterval(interval);
      window.removeEventListener('online', flushPendingAnswers);
    };
  }, [phase, attemptId, paperExamMode]);

  useEffect(() => {
    if (
      phase !== 'ACTIVE' ||
      !securitySettings?.enable_proctoring ||
      !securitySettings?.enable_webcam_monitoring
    ) return undefined;
    const stream = streamRef.current;
    const videoTrack = stream?.getVideoTracks()[0];
    if (!videoTrack) return undefined;

    const onCameraEnded = async () => {
      const eventPayload = {
        event_id: createExamEventId(),
        event_type: 'CAMERA_DISCONNECTED',
        details: { reason: 'video_track_ended' },
      };
      try {
        const res = await studentExamApi.logActivity(attemptId, eventPayload);
        setSecurityPaused(false);
        if (res.data.terminated) {
          await handleSecurityAutoSubmit(res.data);
        } else {
          setViolationBanner('Camera connection lost. Reconnect it to continue the examination.');
        }
      } catch (error) {
        if (!error.response) {
          const pendingKey = `diaspark_pending_security_events_${attemptId}`;
          try {
            const pending = JSON.parse(sessionStorage.getItem(pendingKey) || '[]');
            if (!pending.some((event) => event.event_id === eventPayload.event_id)) {
              pending.push(eventPayload);
              sessionStorage.setItem(pendingKey, JSON.stringify(pending));
            }
          } catch (storageError) {
            console.error('Unable to queue camera-disconnect event', storageError);
          }
        }
        handleSecurityEnforcementFailure(error, 'CAMERA_DISCONNECTED');
      }
    };
    videoTrack.addEventListener('ended', onCameraEnded);
    return () => videoTrack.removeEventListener('ended', onCameraEnded);
  }, [
    attemptId,
    handleSecurityAutoSubmit,
    handleSecurityEnforcementFailure,
    phase,
    securitySettings?.enable_proctoring,
    securitySettings?.enable_webcam_monitoring,
  ]);

  useEffect(() => {
    if (
      phase !== 'ACTIVE' ||
      !securitySettings?.enable_proctoring ||
      !securitySettings?.enable_webcam_monitoring
    ) return undefined;
    const interval = setInterval(async () => {
      const video = videoRef.current;
      if (!video || video.readyState < 2 || faceCheckInFlightRef.current) return;
      faceCheckInFlightRef.current = true;
      try {
        const canvas = document.createElement('canvas');
        canvas.width = 320;
        canvas.height = 240;
        canvas.getContext('2d')?.drawImage(video, 0, 0, canvas.width, canvas.height);
        const imageData = canvas.toDataURL('image/jpeg', 0.45).split(',')[1];
        const res = await studentExamApi.checkFace(attemptId, imageData);
        if (res.data.warning) {
          setViolationBanner(
            res.data.message ||
              (res.data.face_count > 1
                ? 'More than one face was detected. Please ensure you are alone in the camera view.'
                : 'No face was detected. Please remain visible to the camera.')
          );
        }
        if (res.data.terminated) await handleSecurityAutoSubmit(res.data);
        setNetworkError(false);
      } catch (error) {
        if ([403, 409, 410].includes(error.response?.status)) {
          await handleSecurityAutoSubmit({
            status: error.response.status === 410 ? 'EXPIRED' : 'UNDER_REVIEW',
            message: error.response?.data?.detail || 'The examination session is no longer active.',
          });
        } else {
          setNetworkError(true);
        }
      } finally {
        faceCheckInFlightRef.current = false;
      }
    }, 15_000);
    return () => clearInterval(interval);
  }, [
    attemptId,
    handleSecurityAutoSubmit,
    phase,
    securitySettings?.enable_proctoring,
    securitySettings?.enable_webcam_monitoring,
  ]);

  useEffect(() => {
    if (
      phase !== 'ACTIVE' ||
      !securitySettings?.enable_proctoring ||
      !securitySettings?.enable_webcam_monitoring ||
      !videoRef.current ||
      !streamRef.current
    ) return;
    videoRef.current.srcObject = streamRef.current;
  }, [phase, securitySettings?.enable_proctoring, securitySettings?.enable_webcam_monitoring]);

  const currentQuestion = questions[currentIdx];

  const persistAnswer = async (attemptQuestionId, selectedOptionId) => {
    const answer = {
      selected_option_id: selectedOptionId,
      is_marked_for_review: false,
    };
    const pending = {
      ...pendingAnswersRef.current,
      [attemptQuestionId]: answer,
    };
    pendingAnswersRef.current = pending;
    sessionStorage.setItem(`diaspark_pending_answers_${attemptId}`, JSON.stringify(pending));
    setAnswersMap((prev) => ({ ...prev, [attemptQuestionId]: answer }));

    try {
      if (paperExamMode) {
        await studentExamApi.savePaperAnswer(attemptId, {
          question_number: Number(attemptQuestionId),
          selected_option: selectedOptionId,
          is_marked_for_review: false,
        });
      } else {
        await studentExamApi.saveAnswer(attemptId, {
          attempt_question_id: attemptQuestionId,
          selected_option_id: selectedOptionId,
          is_marked_for_review: false,
        });
      }
      delete pendingAnswersRef.current[attemptQuestionId];
      sessionStorage.setItem(
        `diaspark_pending_answers_${attemptId}`,
        JSON.stringify(pendingAnswersRef.current)
      );
      setNetworkError(false);
    } catch {
      setNetworkError(true);
    }
  };

  const stats = useMemo(() => {
    let answered = 0;
    questions.forEach((q) => {
      const a = answersMap[q.attempt_question_id];
      if (a?.selected_option_id) answered += 1;
    });
    return {
      total: questions.length,
      answered,
      unanswered: questions.length - answered,
    };
  }, [questions, answersMap]);

  if (accessState === 'LOADING') {
    return <Spinner label="Verifying your examination assignment..." />;
  }

  if (accessState === 'DENIED' || accessState === 'ERROR' || accessState === 'NOT_READY') {
    return (
      <div className="mx-auto max-w-2xl py-12">
        <Card className="text-center border-red-200">
          <ShieldAlert className="mx-auto h-10 w-10 text-red-600" />
          <h1 className="mt-4 text-2xl font-bold text-slate-900">
            {accessState === 'NOT_READY' ? 'Examination Not Ready' : 'Access Denied'}
          </h1>
          <p className="mt-3 text-sm text-slate-700">
            {errorMsg || 'This examination is not assigned to your candidate account.'}
          </p>
          <Link
            to="/student/exams"
            className="mt-6 inline-flex rounded-lg bg-diaspark-700 px-5 py-2.5 text-sm font-semibold text-white"
          >
            Return to My Examinations
          </Link>
        </Card>
      </div>
    );
  }

  if (phase === 'SUBMITTED') {
    const completionHeading = {
      DISQUALIFIED: 'Examination Disqualified',
      UNDER_REVIEW: 'Examination Under Review',
      RESTRICTED: 'Examination Access Restricted',
      EXPIRED: 'Examination Expired',
    }[completionStatus] || 'Assessment Submitted';
    return (
      <div className="mx-auto max-w-2xl py-12">
        <Card className="text-center border-diaspark-200">
          <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-diaspark-100 text-diaspark-700">
            <CheckCircle2 className="h-9 w-9" />
          </div>
          <h1 className="text-2xl font-bold text-slate-900">{completionHeading}</h1>
          <p className="mt-4 text-base leading-relaxed text-slate-700">{submittedMessage}</p>
          <div className="mt-8 flex justify-center">
            <Link
              to="/student/dashboard"
              className="rounded-lg bg-diaspark-700 px-6 py-2.5 text-sm font-semibold text-white hover:bg-diaspark-800"
            >
              Return to Candidate Dashboard
            </Link>
          </div>
        </Card>
      </div>
    );
  }

  if (phase === 'INSTRUCTIONS') {
    return (
      <div className="mx-auto max-w-3xl py-6">
        <Card
          title={examMeta?.title || 'Examination Instructions'}
          subtitle="Please read all instructions carefully before beginning your assessment"
        >
          {errorMsg && (
            <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {errorMsg}
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-3 mb-6">
            <div className="rounded-xl bg-diaspark-50 p-4 border border-diaspark-100">
              <p className="text-xs text-diaspark-700 font-medium">Duration</p>
              <p className="mt-1 text-lg font-bold text-diaspark-900">
                {examMeta?.duration_minutes ?? '—'} Minutes
              </p>
            </div>
            <div className="rounded-xl bg-diaspark-50 p-4 border border-diaspark-100">
              <p className="text-xs text-diaspark-700 font-medium">Questions</p>
              <p className="mt-1 text-lg font-bold text-diaspark-900">
                  {examMeta?.total_questions ?? '—'} MCQs
              </p>
            </div>
            <div className="rounded-xl bg-diaspark-50 p-4 border border-diaspark-100">
              <p className="text-xs text-diaspark-700 font-medium">Exam ID</p>
              <p className="mt-1 text-lg font-bold text-diaspark-900">{examMeta?.exam_code || '—'}</p>
            </div>
          </div>

          <div className="mb-5 rounded-xl border border-diaspark-200 bg-diaspark-50/50 p-4 text-xs text-diaspark-900">
            <p><strong>Candidate ID:</strong> {examMeta?.candidate_id || '—'}</p>
            <p className="mt-1">
              <strong>Availability:</strong> {examMeta?.status || 'ASSIGNED'}
              {' · '}
              <strong>Window:</strong>{' '}
              {examMeta
                ? `${formatDateTime(examMeta.start_window)} – ${formatDateTime(examMeta.end_window)}`
                : '—'}
            </p>
          </div>

          <div className="space-y-2.5 text-sm text-slate-700 bg-slate-50 rounded-xl p-5 border border-slate-200">
            <p className="font-semibold text-diaspark-900">Important Rules:</p>
            <p>1. Your question set and option sequence are uniquely randomized and locked to your attempt.</p>
            <p>2. The countdown timer is enforced by the server and continues during browser refreshes.</p>
            {examMeta?.security_settings?.enable_proctoring && (
              <>
                <p>3. Switching browser tabs, focusing another window, leaving fullscreen, or using a detected screenshot shortcut ends the attempt immediately and signs you out. Escape is blocked where the browser allows it.</p>
                <p>4. Copy/paste, text selection, and right-click are restricted in the exam interface where supported. These browser controls are best effort.</p>
                <p>5. The website cannot detect every screenshot method, including operating-system tools or photographs taken with another device.</p>
              </>
            )}
            {examMeta?.security_settings?.enable_proctoring &&
              examMeta?.security_settings?.enable_webcam_monitoring && (
              <p>6. Camera frames are sampled for face presence and multiple faces, processed by the exam server, and not stored. This detector can make mistakes and does not reliably determine gaze.</p>
            )}
            {examMeta?.security_settings?.enable_proctoring &&
              examMeta?.security_settings?.require_microphone && (
              <p>7. Microphone permission is required; audio is not recorded by this examination.</p>
            )}
            {examMeta?.instructions && (
              <div className="mt-3 border-t border-slate-200 pt-3 whitespace-pre-line text-xs text-slate-600">
                {examMeta.instructions}
              </div>
            )}
            {examMeta?.paper_exam_mode && (
              <p className="mt-3 border-t border-slate-200 pt-3 text-xs text-slate-600">
                Questions and answer choices from the uploaded examination paper will appear directly inside the assessment interface once you begin.
              </p>
            )}
          </div>

          {profileLoaded && (
            <div className="mt-5 rounded-xl border border-diaspark-200 bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                <div>
                  <h3 className="text-sm font-bold text-diaspark-900">
                    Candidate Details Verification
                  </h3>
                  <p className="text-xs text-slate-500">
                    {examMeta?.status === 'IN_PROGRESS'
                      ? 'Your candidate details are locked while an attempt is in progress.'
                      : 'Review and fill in your details below before starting the examination.'}
                  </p>
                </div>
                {profileForm.college_name && (
                  <span className="rounded-full bg-diaspark-50 px-3 py-1 text-xs font-semibold text-diaspark-800 border border-diaspark-200">
                    {profileForm.college_name}
                  </span>
                )}
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name *</label>
                  <input
                    type="text"
                    disabled={examMeta?.status === 'IN_PROGRESS'}
                    value={profileForm.full_name}
                    onChange={(e) => setProfileForm((p) => ({ ...p, full_name: e.target.value }))}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Mobile Number *</label>
                  <input
                    type="text"
                    disabled={examMeta?.status === 'IN_PROGRESS'}
                    value={profileForm.mobile_number}
                    onChange={(e) => setProfileForm((p) => ({ ...p, mobile_number: e.target.value }))}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Registration / Roll No *</label>
                  <input
                    type="text"
                    disabled={examMeta?.status === 'IN_PROGRESS'}
                    value={profileForm.registration_number}
                    onChange={(e) =>
                      setProfileForm((p) => ({ ...p, registration_number: e.target.value }))
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Branch *</label>
                  <input
                    type="text"
                    disabled={examMeta?.status === 'IN_PROGRESS'}
                    value={profileForm.branch}
                    onChange={(e) => setProfileForm((p) => ({ ...p, branch: e.target.value }))}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Academic Year *</label>
                  <input
                    type="text"
                    disabled={examMeta?.status === 'IN_PROGRESS'}
                    value={profileForm.academic_year}
                    onChange={(e) => setProfileForm((p) => ({ ...p, academic_year: e.target.value }))}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Graduation Year *</label>
                  <input
                    type="number"
                    min={2020}
                    max={2035}
                    disabled={examMeta?.status === 'IN_PROGRESS'}
                    value={profileForm.graduation_year}
                    onChange={(e) =>
                      setProfileForm((p) => ({ ...p, graduation_year: e.target.value }))
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Semester</label>
                  <input
                    type="text"
                    disabled={examMeta?.status === 'IN_PROGRESS'}
                    value={profileForm.semester}
                    onChange={(e) => setProfileForm((p) => ({ ...p, semester: e.target.value }))}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                    placeholder="e.g., 7th"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">CGPA</label>
                  <input
                    type="number"
                    step="0.01"
                    min={0}
                    max={10}
                    disabled={examMeta?.status === 'IN_PROGRESS'}
                    value={profileForm.cgpa}
                    onChange={(e) => setProfileForm((p) => ({ ...p, cgpa: e.target.value }))}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
                  />
                </div>
              </div>
            </div>
          )}

          <label className="mt-5 flex items-start gap-3 rounded-xl border border-diaspark-200 bg-diaspark-50/50 p-4 cursor-pointer">
            <input
              type="checkbox"
              checked={consentChecked}
              onChange={(e) => setConsentChecked(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-diaspark-600 text-diaspark-700 focus:ring-diaspark-600"
            />
            <span className="text-xs leading-relaxed text-slate-700">
              I have read and agree to the examination rules.
              {examMeta?.security_settings?.enable_proctoring
                ? ` I consent to configured browser monitoring${examMeta?.security_settings?.enable_webcam_monitoring ? ' and camera-frame processing' : ''} for this assessment.`
                : ''}.
            </span>
          </label>

          <div className="mt-6 flex items-center justify-between">
            <Link
              to="/student/exams"
              className="text-sm font-medium text-slate-600 hover:text-diaspark-800"
            >
              ← Back to My Examinations
            </Link>
            <Button
              onClick={handleStartExam}
              loading={loading}
              disabled={
                !consentChecked ||
                !['AVAILABLE', 'IN_PROGRESS'].includes(examMeta?.status)
              }
              size="lg"
            >
              Start Examination Now
            </Button>
          </div>
        </Card>
      </div>
    );
  }

  if (loading && questions.length === 0) {
    return <Spinner label="Preparing your randomized question paper..." />;
  }

  const currentAnswer = currentQuestion
    ? answersMap[currentQuestion.attempt_question_id] || {}
    : {};

  return (
    <div className="space-y-4">
      {networkError && (
        <div className="flex items-center justify-between rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs font-medium text-amber-900">
          <div className="flex items-center gap-2">
            <WifiOff className="h-4 w-4" />
            <span>{errorMsg || 'Connection interrupted. Unsaved answers are queued and will retry when you reconnect.'}</span>
          </div>
        </div>
      )}

      {violationBanner && (
        <div className="flex items-start justify-between gap-3 rounded-xl border border-red-300 bg-red-50 px-4 py-3 text-xs font-medium text-red-800">
          <div className="flex items-start gap-2.5">
            <ShieldAlert className="h-5 w-5 shrink-0 text-red-600" />
            <span>{violationBanner}</span>
          </div>
          <button
            type="button"
            onClick={() => setViolationBanner(null)}
            className="text-xs font-bold underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {securityPaused && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-slate-950/80 p-6">
          <div className="max-w-md rounded-2xl bg-white p-6 text-center shadow-xl">
            <ShieldAlert className="mx-auto h-10 w-10 text-amber-600" />
            <h2 className="mt-4 text-lg font-bold text-slate-900">Examination Paused</h2>
            <p className="mt-2 text-sm text-slate-700">
              A required security event could not be verified. Reconnect to the internet and keep this page open while it is retried.
            </p>
          </div>
        </div>
      )}

      <div className="pointer-events-none fixed right-4 top-20 z-40 rounded bg-white/70 px-2 py-1 text-[10px] font-semibold text-slate-600 shadow-sm">
        Candidate: {examMeta?.candidate_id || '—'} · Exam: {examMeta?.exam_code || '—'}
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Question Area */}
        <div className="lg:col-span-8 space-y-4">
          {paperExamMode && !paperStructuredMode && (
            <Card title="Uploaded Examination Paper">
              {paperFileLoading ? (
                <Spinner label="Loading the uploaded examination paper..." />
              ) : paperFileError ? (
                <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                  {paperFileError}
                </p>
              ) : paperFileUrl && paperFileType === 'application/pdf' ? (
                <iframe
                  title="Uploaded examination paper"
                  src={paperFileUrl}
                  className="h-[70vh] min-h-[420px] w-full rounded-lg border border-slate-200"
                />
              ) : paperFileUrl && paperFileType.startsWith('image/') ? (
                <img
                  src={paperFileUrl}
                  alt="Uploaded examination paper"
                  className="mx-auto max-h-[70vh] max-w-full rounded-lg object-contain"
                />
              ) : paperFileUrl ? (
                <p className="text-sm text-slate-600">
                  This uploaded paper format cannot be previewed. Contact your administrator for assistance.
                </p>
              ) : null}
            </Card>
          )}
          {currentQuestion && (
            <Card>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
                <div className="flex items-center gap-2">
                  <span className="rounded-lg bg-diaspark-700 px-3 py-1 text-xs font-bold text-white">
                    Question {currentIdx + 1} of {questions.length}
                  </span>
                  <span className="rounded-lg bg-diaspark-50 px-2.5 py-1 text-xs font-semibold text-diaspark-800 border border-diaspark-200">
                    {currentQuestion.category_name}
                  </span>
                </div>
                {!paperExamMode && (
                  <span className="text-xs font-medium text-slate-500">
                    Marks: +{currentQuestion.marks} / -{currentQuestion.negative_marks}
                  </span>
                )}
              </div>

              <div className="exam-question-content select-none py-5">
                <p className="text-base font-medium leading-relaxed text-slate-900 whitespace-pre-line">
                  {currentQuestion.question_text}
                </p>

                <div className="mt-6 space-y-3">
                  {currentQuestion.options.map((opt, oIdx) => {
                    const isSelected = currentAnswer.selected_option_id === opt.option_id;
                    const displayLetter = ['A', 'B', 'C', 'D'][oIdx] || opt.option_label;
                    return (
                      <button
                        key={opt.option_id}
                        type="button"
                        onClick={() =>
                          persistAnswer(
                            currentQuestion.attempt_question_id,
                            opt.option_id
                          )
                        }
                        className={`flex w-full items-start gap-3.5 rounded-xl border p-4 text-left transition ${
                          isSelected
                            ? 'border-diaspark-700 bg-diaspark-50 ring-2 ring-diaspark-600/20'
                            : 'border-slate-200 bg-white hover:border-diaspark-300 hover:bg-diaspark-50/30'
                        }`}
                      >
                        <span
                          className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                            isSelected
                              ? 'bg-diaspark-700 text-white'
                              : 'bg-slate-100 text-slate-700'
                          }`}
                        >
                          {displayLetter}
                        </span>
                        <span className="pt-0.5 text-sm text-slate-800">{opt.option_text}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
                <div className="flex items-center gap-2">
                  <Button
                    variant="outline"
                    disabled={currentIdx === 0}
                    onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
                  >
                    <ChevronLeft className="h-4 w-4" />
                    Previous
                  </Button>
                  {currentAnswer.selected_option_id && (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        persistAnswer(
                          currentQuestion.attempt_question_id,
                          null
                        )
                      }
                    >
                      Clear
                    </Button>
                  )}
                </div>

                {currentIdx < questions.length - 1 ? (
                  <Button onClick={() => setCurrentIdx((i) => Math.min(questions.length - 1, i + 1))}>
                    Next
                    <ChevronRight className="h-4 w-4" />
                  </Button>
                ) : (
                  <Button onClick={() => setConfirmSubmitOpen(true)}>
                    <Send className="h-4 w-4" />
                    Review & Submit
                  </Button>
                )}
              </div>
            </Card>
          )}
        </div>

        {/* Right: Timer, Webcam & Question Palette */}
        <div className="lg:col-span-4 space-y-4">
          <Card>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-slate-600">
                <Clock className="h-5 w-5 text-diaspark-700" />
                <span className="text-xs font-semibold uppercase tracking-wider">Time Remaining</span>
              </div>
              <span
                className={`text-2xl font-mono font-bold ${
                  remainingSeconds <= 120 ? 'text-red-600 animate-pulse' : 'text-diaspark-800'
                }`}
              >
                {formatDurationSeconds(remainingSeconds)}
              </span>
            </div>

            {securitySettings?.enable_proctoring &&
              securitySettings?.require_fullscreen &&
              !document.fullscreenElement && (
              <button
                type="button"
                onClick={() => document.documentElement.requestFullscreen?.().catch(() => {})}
                className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg border border-amber-300 bg-amber-50 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-100"
              >
                <Maximize2 className="h-3.5 w-3.5" />
                Re-enter Fullscreen Mode
              </button>
            )}
          </Card>

          {securitySettings?.enable_proctoring && securitySettings?.enable_webcam_monitoring && (
            <Card title="Webcam Proctoring">
              <div className="relative overflow-hidden rounded-xl bg-slate-900 aspect-video">
                <video ref={videoRef} autoPlay muted playsInline className="h-full w-full object-cover" />
                <div className="absolute bottom-2 left-2 flex items-center gap-1 rounded bg-black/60 px-2 py-0.5 text-[10px] text-white">
                  <Camera className="h-3 w-3 text-diaspark-400" />
                  Live
                </div>
              </div>
            </Card>
          )}

          <Card title="Question Navigator">
            <div className="grid grid-cols-5 gap-2">
              {questions.map((q, idx) => {
                const ans = answersMap[q.attempt_question_id];
                const isCurrent = idx === currentIdx;
                let style = 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50';
                if (ans?.selected_option_id) {
                  style = 'border-diaspark-600 bg-diaspark-600 text-white';
                }
                return (
                  <button
                    key={q.attempt_question_id}
                    type="button"
                    onClick={() => setCurrentIdx(idx)}
                    className={`h-9 rounded-lg border text-xs font-bold transition ${style} ${
                      isCurrent ? 'ring-2 ring-diaspark-900 ring-offset-1' : ''
                    }`}
                  >
                    {idx + 1}
                  </button>
                );
              })}
            </div>

            <div className="mt-4 grid grid-cols-2 gap-2 border-t border-slate-100 pt-3 text-[11px] text-slate-600">
              <div className="flex items-center gap-1.5">
                <span className="h-3 w-3 rounded bg-diaspark-600" />
                Answered ({stats.answered})
              </div>
              <div className="flex items-center gap-1.5">
                <span className="h-3 w-3 rounded bg-white border border-slate-300" />
                Pending ({stats.unanswered})
              </div>
            </div>

            <Button
              className="mt-4 w-full"
              onClick={() => setConfirmSubmitOpen(true)}
            >
              <Send className="h-4 w-4" />
              Finish & Submit Exam
            </Button>
          </Card>
        </div>
      </div>

      <Modal
        open={confirmSubmitOpen}
        onClose={() => setConfirmSubmitOpen(false)}
        title="Confirm Final Submission"
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <div className="flex items-start gap-3 rounded-xl bg-diaspark-50 p-4 text-sm text-diaspark-900">
            <AlertTriangle className="h-5 w-5 shrink-0 text-diaspark-700 mt-0.5" />
            <div>
              <p className="font-semibold">Once submitted, answers cannot be modified.</p>
              <p className="mt-1 text-xs text-diaspark-800">
                Answered: <strong>{stats.answered}</strong> / {stats.total} • Unanswered:{' '}
                <strong>{stats.unanswered}</strong>
              </p>
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setConfirmSubmitOpen(false)}>
              Continue Exam
            </Button>
            <Button loading={loading} onClick={() => finalizeSubmission('MANUAL')}>
              Confirm & Submit
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
