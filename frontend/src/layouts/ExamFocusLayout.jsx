import React from 'react';
import { Outlet } from 'react-router-dom';
import { DiasparkBrandIcon } from '../components/DiasparkLogo';
import { useAuth } from '../context/AuthContext';

/**
 * Distraction-free layout used only during active aptitude examinations.
 * Navigation links are removed to preserve exam integrity.
 */
export default function ExamFocusLayout() {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-white flex flex-col exam-no-select">
      <div className="exam-watermark" aria-hidden="true">
        <span>{user?.email || 'CANDIDATE'} · CONFIDENTIAL EXAM</span>
      </div>
      <header className="border-b-2 border-diaspark-700 bg-diaspark-900 text-white px-4 py-2.5 sm:px-6">
        <div className="mx-auto flex max-w-7xl items-center justify-between">
          <div className="flex items-center gap-3">
            <DiasparkBrandIcon size={34} />
            <div>
              <p className="text-sm font-bold tracking-wide text-white">
                DIASPARK HIRING — SECURE EXAMINATION MODE
              </p>
              <p className="text-[11px] text-diaspark-200">
                Switching tabs or windows ends the attempt and signs you out
              </p>
            </div>
          </div>
          <span className="rounded-full bg-diaspark-700 px-3 py-1 text-xs font-semibold text-diaspark-100 border border-diaspark-500">
            Active Monitoring
          </span>
        </div>
      </header>
      <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
        <Outlet />
      </main>
    </div>
  );
}
