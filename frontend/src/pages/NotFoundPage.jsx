import React from 'react';
import { Link } from 'react-router-dom';

export default function NotFoundPage() {
  return (
    <div className="min-h-screen bg-white flex items-center justify-center p-6">
      <div className="text-center">
        <p className="text-sm font-bold uppercase tracking-widest text-diaspark-700">404</p>
        <h1 className="mt-2 text-3xl font-bold text-slate-900">Page Not Found</h1>
        <p className="mt-2 text-sm text-slate-500">
          The page you requested does not exist in Diaspark Hiring.
        </p>
        <Link
          to="/login"
          className="mt-6 inline-block rounded-lg bg-diaspark-700 px-5 py-2.5 text-sm font-medium text-white hover:bg-diaspark-800"
        >
          Go to Login
        </Link>
      </div>
    </div>
  );
}
