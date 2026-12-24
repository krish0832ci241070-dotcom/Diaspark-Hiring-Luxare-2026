import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import {
  AlertCircle,
  CheckCircle2,
  Chrome,
  Eye,
  EyeOff,
  GraduationCap,
  Lock,
  Mail,
  Shield,
  ShieldCheck,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { DiasparkBrandIcon, DiasparkLoginLockup } from '../components/DiasparkLogo';
import { Button } from '../components/UI';
import { getHomeRouteForRole } from '../utils/formatters';

function getLoginErrorMessage(error, portal) {
  const detail = error.response?.data?.detail;
  if (detail === 'Invalid email or password' && portal === 'STUDENT') {
    return 'Email/password sign-in failed. For a Google account, use Continue with Google; your Google password does not work in this form.';
  }
  if (detail === 'Firebase account is not associated with a Diaspark user') {
    return (
      'This Google email is not registered yet. Submit your candidate details for Admin approval.'
    );
  }
  if (detail) return detail;

  const firebaseMessages = {
    'auth/invalid-credential':
      'Google sign-in was rejected. Check that Google sign-in is enabled in Firebase Console.',
    'auth/operation-not-allowed':
      'Google sign-in is disabled. Enable it in Firebase Console.',
    'auth/popup-closed-by-user': 'Google sign-in was cancelled before it finished.',
    'auth/popup-blocked': 'Allow pop-ups for this site, then try Google sign-in again.',
    'auth/unauthorized-domain':
      'Open this site using http://localhost:5173 (or add this hostname to Firebase Authorized Domains).',
  };
  if (firebaseMessages[error.code]) return firebaseMessages[error.code];
  if (error.code?.startsWith('auth/')) {
    return `Firebase sign-in failed: ${error.code.slice(5).replaceAll('-', ' ')}`;
  }
  if (error.message && (error.message.includes('Firebase') || error.message.includes('Google sign-in'))) {
    return error.message;
  }
  return 'Invalid email or password. Please verify your credentials.';
}

export default function LoginPage() {
  const { login, loginWithGoogle } = useAuth();
  const navigate = useNavigate();
  const [portal, setPortal] = useState('STUDENT'); // 'STUDENT' | 'ADMIN'
  const [showPassword, setShowPassword] = useState(false);
  const [serverError, setServerError] = useState('');
  const [isGoogleSubmitting, setIsGoogleSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm();

  const onSubmit = async (values) => {
    setServerError('');
    try {
      const user = await login(values.email.trim(), values.password, portal);
      navigate(getHomeRouteForRole(user.role), { replace: true });
    } catch (err) {
      setServerError(getLoginErrorMessage(err, portal));
    }
  };

  const onGoogleSignIn = async () => {
    setServerError('');
    setIsGoogleSubmitting(true);
    try {
      const result = await loginWithGoogle(portal);
      if (result.registrationRequired) {
        // Any unrecognised Google account → go to registration page
        navigate('/student/register', {
          replace: true,
          state: { googleAccessToken: result.googleAccessToken },
        });
        return;
      }
      navigate(getHomeRouteForRole(result.role), { replace: true });
    } catch (err) {
      setServerError(getLoginErrorMessage(err, portal));
    } finally {
      setIsGoogleSubmitting(false);
    }
  };

  return (
    <div className="login-page grid bg-white lg:grid-cols-2">
      {/* Left Hero Panel — Deep Emerald Green & White Branding */}
      <div className="login-hero relative hidden flex-col justify-between overflow-hidden bg-gradient-to-br from-diaspark-950 via-diaspark-900 to-diaspark-800 p-12 text-white lg:flex">
        <div className="pointer-events-none absolute -right-24 -top-24 h-96 w-96 rounded-full border border-luxareGold/20" />
        <div className="pointer-events-none absolute -right-12 -top-12 h-80 w-80 rounded-full border border-luxareGold/15" />
        <div className="pointer-events-none absolute -left-20 bottom-10 h-72 w-72 rounded-full bg-diaspark-600/10 blur-3xl" />

        <div className="relative z-10 flex items-center gap-4">
          <div className="rounded-2xl bg-white p-1.5 shadow-lg">
            <DiasparkBrandIcon size={58} />
          </div>
          <div>
            <h2 className="text-xl font-bold tracking-wide text-white">DIASPARK HIRING</h2>
            <p className="text-xs font-medium tracking-widest uppercase text-diaspark-200">
              Luxare by Diaspark • Diaspark Pvt. Ltd.
            </p>
          </div>
        </div>

        <div className="login-hero-copy relative z-10 my-auto flex max-w-lg flex-col gap-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-diaspark-600/60 bg-diaspark-800/70 px-3.5 py-1.5 text-xs font-medium text-diaspark-100">
            <ShieldCheck className="h-4 w-4 text-diaspark-300" />
            Role-Based Access Control • Admin-Approved Candidates
          </div>

          <h1 className="login-hero-title text-4xl font-bold leading-tight text-white">
            Digital Aptitude, Technical Screening & Interview Platform
          </h1>
          <p className="text-sm leading-relaxed text-diaspark-100/85">
            Centralized walk-in drives, server-randomized assessments, live integrity monitoring,
            confidential HR evaluation, and multi-sheet Excel reporting — built for Diaspark Pvt. Ltd.
          </p>

          <div className="grid grid-cols-2 gap-3 pt-2">
            {[
              'Google Candidate Registration',
              'Role-Verified Access',
              'Backend-Verified Timers',
              'Confidential HR Scoring',
            ].map((item) => (
              <div
                key={item}
                className="login-feature flex items-center gap-2 rounded-xl border border-diaspark-700/60 bg-diaspark-900/50 px-3.5 py-2.5 text-xs font-medium text-diaspark-100"
              >
                <CheckCircle2 className="h-4 w-4 shrink-0 text-diaspark-300" />
                <span>{item}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="login-hero-footer relative z-10 flex items-center justify-between border-t border-diaspark-700/60 pt-5 text-xs text-diaspark-200/80">
          <span>© {new Date().getFullYear()} Diaspark Pvt. Ltd.</span>
          <span>Where Luxury Meets Software</span>
        </div>
      </div>

      {/* Right Login Card — Clean White & Green */}
      <div className="login-panel flex flex-col items-center justify-center bg-slate-50/50 px-4 py-10 sm:px-8">
        <div className="login-card w-full max-w-md rounded-2xl border border-slate-200 bg-white p-7 shadow-lg shadow-diaspark-950/5 sm:p-9">
          <div className="login-brand mb-6 flex flex-col items-center">
            <div className="login-brand-icon mb-4 rounded-2xl border-2 border-diaspark-100 bg-white p-1.5 shadow-md">
              <DiasparkBrandIcon size={64} />
            </div>
            <DiasparkLoginLockup variant="light" />
          </div>

          {/* Separate Student Login vs Admin Login Portal Switcher */}
          <div className="mb-5 grid grid-cols-2 gap-2 rounded-xl bg-diaspark-50 p-1 border border-diaspark-100">
            <button
              type="button"
              onClick={() => {
                setPortal('STUDENT');
                setServerError('');
              }}
              className={`flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition ${
                portal === 'STUDENT'
                  ? 'bg-diaspark-700 text-white shadow-sm'
                  : 'text-diaspark-900 hover:bg-diaspark-100/70'
              }`}
            >
              <GraduationCap className="h-3.5 w-3.5" />
              Student Login
            </button>
            <button
              type="button"
              onClick={() => {
                setPortal('ADMIN');
                setServerError('');
              }}
              className={`flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition ${
                portal === 'ADMIN'
                  ? 'bg-diaspark-700 text-white shadow-sm'
                  : 'text-diaspark-900 hover:bg-diaspark-100/70'
              }`}
            >
              <Shield className="h-3.5 w-3.5" />
              Admin / Staff Login
            </button>
          </div>

          <div className="login-title mb-4 text-center">
            <h2 className="text-lg font-bold text-slate-900">
              {portal === 'STUDENT'
                ? 'Candidate Portal Sign In'
                : 'Administration & Examiner Sign In'}
            </h2>
            <p className="mt-1 text-[11px] text-slate-500">
              {portal === 'STUDENT'
                ? 'Admin-approved candidates only • Assigned examinations'
                : 'Admin-created staff credentials • Super Admin, Admin, Examiner'}
            </p>
          </div>

          {serverError && (
            <div className="login-error mb-4 flex items-start gap-2.5 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-red-700">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{serverError}</span>
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="login-form flex flex-col gap-4">
            <div>
              <label className="login-field-label mb-1.5 block text-xs font-semibold text-slate-700">
                Email Address
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-diaspark-700" />
                <input
                  type="email"
                  placeholder={
                    portal === 'STUDENT' ? 'candidate@college.edu' : 'name@diaspark.com'
                  }
                  className="w-full rounded-lg border border-slate-300 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-diaspark-600 focus:outline-none focus:ring-2 focus:ring-diaspark-500/20"
                  {...register('email', { required: 'Email is required' })}
                />
              </div>
              {errors.email && (
                <p className="mt-1 text-xs text-red-600">{errors.email.message}</p>
              )}
            </div>

            <div>
              <label className="login-field-label mb-1.5 block text-xs font-semibold text-slate-700">
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-diaspark-700" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  placeholder="Enter your password"
                  className="w-full rounded-lg border border-slate-300 bg-white py-2.5 pl-10 pr-10 text-sm text-slate-900 placeholder:text-slate-400 focus:border-diaspark-600 focus:outline-none focus:ring-2 focus:ring-diaspark-500/20"
                  {...register('password', { required: 'Password is required' })}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-diaspark-700"
                  aria-label="Toggle password visibility"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              {errors.password && (
                <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>
              )}
              {portal === 'STUDENT' && (
                <p className="mt-1 text-[11px] text-slate-500">
                  Google account? Sign in with the Google button below, not your Google password.
                </p>
              )}
            </div>

            <Button type="submit" loading={isSubmitting} className="login-submit w-full py-2.5 text-sm">
              {portal === 'STUDENT' ? 'Sign In to Candidate Portal' : 'Sign In to Admin Dashboard'}
            </Button>
          </form>

          <div className="login-divider my-4 flex items-center gap-3 text-xs text-slate-400">
            <span className="h-px flex-1 bg-slate-200" />
            <span>or</span>
            <span className="h-px flex-1 bg-slate-200" />
          </div>
          <Button
            type="button"
            variant="outline"
            loading={isGoogleSubmitting}
            disabled={isSubmitting}
            onClick={onGoogleSignIn}
            className="login-google w-full py-2.5 text-sm"
          >
            {!isGoogleSubmitting && <Chrome className="h-4 w-4" />}
            Continue with Google
          </Button>

          <p className="mt-4 text-center text-[11px] text-slate-500">
            {portal === 'STUDENT'
              ? 'New candidate? Submit your details for Admin approval.'
              : 'Admin and staff accounts are managed by Diaspark administrators.'}
          </p>
          {portal === 'STUDENT' && (
            <p className="mt-1 text-center text-xs">
              <Link to="/student/register" className="font-semibold text-diaspark-800 hover:underline">
                Register with Google
              </Link>
            </p>
          )}

        </div>
      </div>
    </div>
  );
}
