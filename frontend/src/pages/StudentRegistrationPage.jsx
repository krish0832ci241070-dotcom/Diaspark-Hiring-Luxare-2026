import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  GoogleAuthProvider,
  onAuthStateChanged,
  signInWithPopup,
  signOut,
} from 'firebase/auth';
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Chrome,
  GraduationCap,
  ShieldCheck,
  UserRound,
} from 'lucide-react';
import { authApi } from '../services/endpoints';
import { firebaseAuth, firebaseConfigError, googleProvider } from '../services/firebase';
import { DiasparkBrandIcon } from '../components/DiasparkLogo';
import { Button, Spinner } from '../components/UI';

const initialForm = {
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

const inputClass =
  'w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 shadow-sm outline-none transition placeholder:text-slate-400 focus:border-diaspark-500 focus:ring-4 focus:ring-diaspark-100';

export default function StudentRegistrationPage() {
  const location = useLocation();
  const [colleges, setColleges] = useState([]);
  const [loadingColleges, setLoadingColleges] = useState(true);
  const [googleUser, setGoogleUser] = useState(() => firebaseAuth?.currentUser || null);
  const [googleAccessToken, setGoogleAccessToken] = useState(
    () => location.state?.googleAccessToken || '',
  );
  // Pre-fill email from sessionStorage if the user came via the login page Google button
  const [pendingEmail] = useState(() => {
    const stored = sessionStorage.getItem('diaspark_google_reg_email') || '';
    if (stored) sessionStorage.removeItem('diaspark_google_reg_email');
    return stored;
  });
  const [form, setForm] = useState(initialForm);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);

  useEffect(() => {
    authApi.registrationColleges()
      .then((response) => setColleges(response.data || []))
      .catch((requestError) => {
        setError(requestError.response?.data?.detail || 'Unable to load college options.');
      })
      .finally(() => setLoadingColleges(false));
  }, []);

  useEffect(() => {
    if (!firebaseAuth) return undefined;
    return onAuthStateChanged(firebaseAuth, setGoogleUser);
  }, []);

  useEffect(() => {
    if (googleUser?.displayName) {
      setForm((current) => ({
        ...current,
        full_name: current.full_name || googleUser.displayName,
      }));
    }
  }, [googleUser]);

  const updateField = (field, value) => {
    setForm((current) => ({ ...current, [field]: value }));
  };

  const signInWithGoogle = async () => {
    setError('');
    if (!firebaseAuth || !googleProvider) {
      setError(firebaseConfigError || 'Google sign-in is not configured in this build.');
      return;
    }
    try {
      const credential = await signInWithPopup(firebaseAuth, googleProvider);
      const googleCredential = GoogleAuthProvider.credentialFromResult(credential);
      setGoogleUser(credential.user);
      setGoogleAccessToken(googleCredential?.accessToken || '');
      setForm((current) => ({
        ...current,
        full_name: current.full_name || credential.user.displayName || '',
      }));
    } catch (signInError) {
      setError(signInError.message || 'Google sign-in could not be completed.');
    }
  };

  const submitRegistration = async (event) => {
    event.preventDefault();
    if (!googleUser) {
      setError('Continue with Google before submitting your candidate details.');
      return;
    }
    setSubmitting(true);
    setError('');
    try {
      const response = await authApi.registerWithGoogle({
        id_token: await googleUser.getIdToken(),
        ...(googleAccessToken ? { google_access_token: googleAccessToken } : {}),
        ...form,
        graduation_year: Number(form.graduation_year),
        cgpa: Number(form.cgpa),
        marks_10th: Number(form.marks_10th),
        marks_12th: Number(form.marks_12th),
      });
      setResult(response.data);
      if (firebaseAuth) {
        try {
          await signOut(firebaseAuth);
        } catch (signOutError) {
          console.error('Unable to clear Firebase session after candidate registration', signOutError);
        }
      }
    } catch (requestError) {
      setError(requestError.response?.data?.detail || 'Candidate registration could not be submitted.');
    } finally {
      setSubmitting(false);
    }
  };

  const steps = [
    { number: '01', label: 'Verify account', complete: Boolean(googleUser), icon: ShieldCheck },
    { number: '02', label: 'Candidate details', complete: Boolean(result), icon: UserRound },
    { number: '03', label: 'Admin review', complete: Boolean(result), icon: CheckCircle2 },
  ];

  return (
    <div className="min-h-screen bg-[#f5f8f6]">
      <header className="border-b border-slate-200/80 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3.5 sm:px-6 lg:px-8">
          <Link to="/login" className="flex items-center gap-3 rounded-lg focus:outline-none focus:ring-2 focus:ring-diaspark-500 focus:ring-offset-2">
            <DiasparkBrandIcon size={42} className="shrink-0 rounded-lg shadow-sm" />
            <span>
              <span className="block text-sm font-bold tracking-wide text-diaspark-900">DIASPARK HIRING</span>
              <span className="mt-0.5 block text-[10px] font-medium tracking-wide text-slate-500">LUXARE BY DIASPARK</span>
            </span>
          </Link>
          <Link to="/login" className="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-semibold text-slate-600 transition hover:bg-slate-100 hover:text-diaspark-800">
            Already registered? <span className="text-diaspark-800">Sign in</span>
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6 sm:py-10 lg:px-8">
        <div className="mb-7 text-center">
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-diaspark-700">Candidate portal</p>
          <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-950 sm:text-3xl">
            Candidate registration
          </h1>
          <p className="mx-auto mt-2 max-w-2xl text-sm leading-6 text-slate-600">
            Share your academic profile to be considered for Diaspark recruitment opportunities.
            Admin approval and an exam assignment are required before account access.
          </p>
        </div>

        {!result && (
          <div className="mb-6 grid gap-2 sm:grid-cols-3">
            {steps.map(({ number, label, complete, icon: Icon }, index) => {
              const active = !googleUser ? index === 0 : index === 1;
              return (
                <div
                  key={number}
                  className={`flex items-center gap-3 rounded-xl border px-4 py-3 ${
                    active
                      ? 'border-diaspark-200 bg-white shadow-sm'
                      : complete
                      ? 'border-emerald-100 bg-emerald-50/70'
                      : 'border-slate-200 bg-white/70'
                  }`}
                >
                  <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${
                    complete ? 'bg-emerald-100 text-emerald-700' : active ? 'bg-diaspark-700 text-white' : 'bg-slate-100 text-slate-400'
                  }`}>
                    <Icon className="h-4 w-4" />
                  </span>
                  <span>
                    <span className="block text-[10px] font-bold uppercase tracking-wider text-slate-400">Step {number}</span>
                    <span className={`mt-0.5 block text-xs font-semibold ${active || complete ? 'text-slate-800' : 'text-slate-500'}`}>
                      {label}
                    </span>
                  </span>
                  {complete && <CheckCircle2 className="ml-auto h-4 w-4 text-emerald-600" />}
                </div>
              );
            })}
          </div>
        )}

        {result ? (
          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl shadow-slate-900/5">
            <div className="h-1.5 bg-gradient-to-r from-diaspark-700 via-emerald-500 to-luxareGold" />
            <div className="mx-auto max-w-xl px-6 py-10 text-center sm:px-10">
              <span className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-700 ring-1 ring-emerald-100">
                <CheckCircle2 className="h-8 w-8" />
              </span>
              <p className="mt-6 text-xs font-bold uppercase tracking-[0.18em] text-emerald-700">Submission received</p>
              <h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-950">Details submitted for review</h2>
              <p className="mt-3 text-sm leading-6 text-slate-600">{result.message}</p>
              <div className="mt-6 rounded-xl border border-diaspark-100 bg-diaspark-50/70 px-4 py-3">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-diaspark-700">Candidate ID</p>
                <p className="mt-1 font-mono text-lg font-bold tracking-wide text-diaspark-950">{result.student_code}</p>
              </div>
              <p className="mt-5 text-xs leading-5 text-slate-500">
                Submit your details at least 24 hours before the exam window opens. You can sign in after Admin approval.
              </p>
              <Link
                to="/login"
                className="mt-7 inline-flex items-center gap-2 rounded-xl bg-diaspark-800 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-diaspark-900 focus:outline-none focus:ring-2 focus:ring-diaspark-500 focus:ring-offset-2"
              >
                Return to sign in <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </section>
        ) : (
          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl shadow-slate-900/5">
            <div className="h-1.5 bg-gradient-to-r from-diaspark-700 via-emerald-500 to-luxareGold" />
            <div className="p-5 sm:p-8">
              {error && (
                <div role="alert" className="mb-6 flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              {!googleUser ? (
                <div className="mx-auto max-w-xl py-5 text-center sm:py-8">
                  <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-diaspark-50 text-diaspark-700 ring-1 ring-diaspark-100">
                    <ShieldCheck className="h-7 w-7" />
                  </span>
                  <h2 className="mt-5 text-xl font-bold tracking-tight text-slate-900">Verify your Google account</h2>
                  <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-600">
                    Use your Google email as your candidate sign-in. Your profile details will be shared with Diaspark administrators for review.
                  </p>
                  {pendingEmail && (
                    <div className="mx-auto mt-5 max-w-md rounded-xl border border-diaspark-100 bg-diaspark-50/70 p-4 text-left">
                      <p className="text-[10px] font-bold uppercase tracking-wider text-diaspark-700">Email to verify</p>
                      <p className="mt-1 text-sm font-semibold text-diaspark-950">{pendingEmail}</p>
                      <p className="mt-1 text-xs text-slate-600">Continue with this Google account to proceed.</p>
                    </div>
                  )}
                  <Button onClick={signInWithGoogle} loading={loadingColleges} className="mt-6">
                    <Chrome className="h-4 w-4" />
                    Continue with Google
                  </Button>
                  <p className="mt-4 text-xs text-slate-500">Your verified email cannot be changed during registration.</p>
                </div>
              ) : (
                <>
                  <div className="mb-7 flex flex-col gap-3 rounded-xl border border-emerald-100 bg-emerald-50/70 p-4 sm:flex-row sm:items-center sm:justify-between">
                    <div className="flex items-start gap-3">
                      <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-white text-emerald-700 shadow-sm">
                        <CheckCircle2 className="h-4 w-4" />
                      </span>
                      <div>
                        <p className="text-sm font-semibold text-emerald-950">Google account verified</p>
                        <p className="mt-0.5 break-all text-xs text-emerald-800">{googleUser.email}</p>
                      </div>
                    </div>
                    <span className="inline-flex items-center gap-1.5 self-start rounded-full bg-white px-3 py-1.5 text-[11px] font-semibold text-emerald-800 ring-1 ring-emerald-100 sm:self-auto">
                      <ShieldCheck className="h-3.5 w-3.5" /> Secure sign-in
                    </span>
                  </div>

                  {loadingColleges ? (
                    <Spinner label="Loading college options..." />
                  ) : (
                    <form onSubmit={submitRegistration} className="space-y-8">
                      <section>
                        <div className="mb-4 flex items-center gap-3 border-b border-slate-100 pb-3">
                          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-diaspark-50 text-diaspark-700">
                            <UserRound className="h-4 w-4" />
                          </span>
                          <div>
                            <h2 className="text-sm font-bold text-slate-900">Personal & institution details</h2>
                            <p className="mt-0.5 text-xs text-slate-500">Tell us who you are and where you study.</p>
                          </div>
                        </div>
                        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2 lg:grid-cols-3">
                          <label className="grid gap-1.5 text-xs font-semibold text-slate-700">
                            Full name <span className="text-red-500">*</span>
                            <input
                              required
                              minLength={2}
                              maxLength={150}
                              autoComplete="name"
                              value={form.full_name}
                              onChange={(event) => updateField('full_name', event.target.value)}
                              className={inputClass}
                            />
                          </label>
                          <label className="grid gap-1.5 text-xs font-semibold text-slate-700">
                            Phone number <span className="text-red-500">*</span>
                            <input
                              required
                              type="tel"
                              minLength={10}
                              maxLength={15}
                              autoComplete="tel"
                              value={form.mobile_number}
                              onChange={(event) => updateField('mobile_number', event.target.value)}
                              className={inputClass}
                            />
                          </label>
                          <label className="grid gap-1.5 text-xs font-semibold text-slate-700">
                            College <span className="text-red-500">*</span>
                            <select
                              required
                              value={form.college_id}
                              onChange={(event) => updateField('college_id', event.target.value)}
                              className={inputClass}
                            >
                              <option value="">Select your college</option>
                              {colleges.map((college) => (
                                <option key={college.id} value={college.id}>{college.name}</option>
                              ))}
                            </select>
                          </label>
                          <label className="grid gap-1.5 text-xs font-semibold text-slate-700">
                            Registration number <span className="text-red-500">*</span>
                            <input
                              required
                              minLength={2}
                              maxLength={100}
                              value={form.registration_number}
                              onChange={(event) => updateField('registration_number', event.target.value)}
                              className={inputClass}
                            />
                          </label>
                          <label className="grid gap-1.5 text-xs font-semibold text-slate-700">
                            Branch / specialization <span className="text-red-500">*</span>
                            <input
                              required
                              minLength={2}
                              maxLength={100}
                              value={form.branch}
                              onChange={(event) => updateField('branch', event.target.value)}
                              className={inputClass}
                            />
                          </label>
                          <label className="grid gap-1.5 text-xs font-semibold text-slate-700">
                            Academic year <span className="text-red-500">*</span>
                            <input
                              required
                              minLength={2}
                              maxLength={30}
                              placeholder="e.g. 2025–2026"
                              value={form.academic_year}
                              onChange={(event) => updateField('academic_year', event.target.value)}
                              className={inputClass}
                            />
                          </label>
                        </div>
                      </section>

                      <section>
                        <div className="mb-4 flex items-center gap-3 border-b border-slate-100 pb-3">
                          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-700">
                            <GraduationCap className="h-4 w-4" />
                          </span>
                          <div>
                            <h2 className="text-sm font-bold text-slate-900">Academic profile</h2>
                            <p className="mt-0.5 text-xs text-slate-500">Provide your current academic standing and marks.</p>
                          </div>
                        </div>
                        <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2 lg:grid-cols-3">
                          <label className="grid gap-1.5 text-xs font-semibold text-slate-700">
                            Graduation year <span className="text-red-500">*</span>
                            <input
                              required
                              type="number"
                              min="2020"
                              max="2035"
                              value={form.graduation_year}
                              onChange={(event) => updateField('graduation_year', event.target.value)}
                              className={inputClass}
                            />
                          </label>
                          <label className="grid gap-1.5 text-xs font-semibold text-slate-700">
                            CGPA (0–10) <span className="text-red-500">*</span>
                            <input
                              required
                              type="number"
                              min="0"
                              max="10"
                              step="0.01"
                              value={form.cgpa}
                              onChange={(event) => updateField('cgpa', event.target.value)}
                              className={inputClass}
                            />
                          </label>
                          <label className="grid gap-1.5 text-xs font-semibold text-slate-700">
                            Current semester <span className="text-red-500">*</span>
                            <input
                              required
                              maxLength={20}
                              placeholder="e.g. 6th semester"
                              value={form.semester}
                              onChange={(event) => updateField('semester', event.target.value)}
                              className={inputClass}
                            />
                          </label>
                          <label className="grid gap-1.5 text-xs font-semibold text-slate-700">
                            10th marks (%) <span className="text-red-500">*</span>
                            <input
                              required
                              type="number"
                              min="0"
                              max="100"
                              step="0.01"
                              value={form.marks_10th}
                              onChange={(event) => updateField('marks_10th', event.target.value)}
                              className={inputClass}
                            />
                          </label>
                          <label className="grid gap-1.5 text-xs font-semibold text-slate-700">
                            12th marks (%) <span className="text-red-500">*</span>
                            <input
                              required
                              type="number"
                              min="0"
                              max="100"
                              step="0.01"
                              value={form.marks_12th}
                              onChange={(event) => updateField('marks_12th', event.target.value)}
                              className={inputClass}
                            />
                          </label>
                        </div>
                      </section>

                      <div className="flex flex-col gap-4 border-t border-slate-100 pt-5 sm:flex-row sm:items-center sm:justify-between">
                        <div className="flex max-w-xl items-start gap-2.5 rounded-xl bg-amber-50 px-3.5 py-3 text-xs leading-5 text-amber-900 ring-1 ring-amber-100">
                          <BookOpen className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
                          <p>Submit at least 24 hours before the exam window opens. Access requires Admin approval and an exam assignment.</p>
                        </div>
                        <Button type="submit" loading={submitting} size="lg" className="shrink-0">
                          Submit for review <ArrowRight className="h-4 w-4" />
                        </Button>
                      </div>
                    </form>
                  )}
                </>
              )}
            </div>
          </section>
        )}

        <footer className="mt-6 flex flex-col items-center justify-between gap-2 text-center text-[11px] text-slate-400 sm:flex-row sm:text-left">
          <span>© {new Date().getFullYear()} Diaspark Pvt. Ltd. · Candidate onboarding</span>
          <span className="inline-flex items-center gap-1.5"><ShieldCheck className="h-3.5 w-3.5" /> Your details are submitted securely for review.</span>
        </footer>
      </main>
    </div>
  );
}
