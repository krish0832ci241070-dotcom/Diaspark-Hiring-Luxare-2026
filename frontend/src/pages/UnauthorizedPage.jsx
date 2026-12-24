import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { getHomeRouteForRole } from '../utils/formatters';

export default function UnauthorizedPage() {
  const { user } = useAuth();
  return (
    <div className="min-h-screen bg-white flex items-center justify-center p-6">
      <div className="max-w-md w-full rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-red-50 text-red-600">
          <ShieldAlert className="h-7 w-7" />
        </div>
        <h1 className="text-xl font-bold text-slate-900">Access Restricted</h1>
        <p className="mt-2 text-sm text-slate-500">
          You do not have permission to view this section. Confidential evaluation data and admin
          controls are restricted to authorized Diaspark employees.
        </p>
        <Link
          to={getHomeRouteForRole(user?.role)}
          className="mt-6 inline-flex items-center justify-center rounded-lg bg-diaspark-700 px-5 py-2.5 text-sm font-medium text-white hover:bg-diaspark-800"
        >
          Return to My Dashboard
        </Link>
      </div>
    </div>
  );
}
