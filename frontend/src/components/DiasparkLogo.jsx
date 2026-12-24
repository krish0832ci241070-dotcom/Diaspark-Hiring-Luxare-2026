import React from 'react';

/**
 * Brand emblem inspired by the uploaded Luxare by Diaspark identity:
 * Deep forest emerald green (#06311F / #0F5C3A), crisp white (#FFFFFF),
 * and subtle signature gold star (#B8843F).
 */
export function DiasparkBrandIcon({ size = 48, className = '' }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 80 80"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-label="Luxare by Diaspark Icon"
    >
      <defs>
        <radialGradient id="diasparkEmeraldGlow" cx="50%" cy="45%" r="60%">
          <stop offset="0%" stopColor="#0F5C3A" />
          <stop offset="100%" stopColor="#032014" />
        </radialGradient>
      </defs>
      <rect width="80" height="80" rx="14" fill="url(#diasparkEmeraldGlow)" />
      <rect
        x="2"
        y="2"
        width="76"
        height="76"
        rx="12"
        stroke="#B8843F"
        strokeOpacity="0.45"
        strokeWidth="1.2"
      />
      {/* Signature 6-ray star from Luxare by Diaspark */}
      <g transform="translate(40, 32)">
        <path
          d="M0 -13 L2.2 -3.2 L11.5 -6.5 L4.2 0 L11.5 6.5 L2.2 3.2 L0 13 L-2.2 3.2 L-11.5 6.5 L-4.2 0 L-11.5 -6.5 L-2.2 -3.2 Z"
          fill="#C58E47"
        />
      </g>
      <text
        x="40"
        y="59"
        textAnchor="middle"
        fill="#FFFFFF"
        fontSize="10.5"
        fontWeight="600"
        letterSpacing="3.5"
        fontFamily="Georgia, 'Times New Roman', serif"
      >
        DIASPARK
      </text>
      <text
        x="40"
        y="69"
        textAnchor="middle"
        fill="#86EFB4"
        fontSize="6.5"
        fontWeight="600"
        letterSpacing="2.4"
        fontFamily="Inter, system-ui, sans-serif"
      >
        HIRING
      </text>
    </svg>
  );
}

/**
 * Horizontal Lockup mirroring the Luxare by Diaspark header banner
 * in crisp Green & White for the Login Page and Portal Headers.
 */
export function DiasparkLoginLockup({ variant = 'light' }) {
  const isDark = variant === 'dark';
  const textColor = isDark ? 'text-white' : 'text-diaspark-900';
  const subTextColor = isDark ? 'text-diaspark-200' : 'text-diaspark-700';
  const lineColor = isDark ? 'bg-luxareGold/60' : 'bg-luxareGold/70';

  return (
    <div className="flex flex-col items-center text-center select-none">
      <div className="flex items-center gap-3 w-full justify-center">
        <span className={`h-[1.5px] w-10 sm:w-14 ${lineColor}`} />
        <div className={`flex items-center gap-1.5 text-2xl sm:text-3xl tracking-[0.28em] font-serif font-medium ${textColor}`}>
          <span>L</span>
          <span>U</span>
          <svg
            width="24"
            height="24"
            viewBox="-14 -14 28 28"
            className="inline-block -mx-0.5"
            aria-hidden="true"
          >
            <path
              d="M0 -13 L2.1 -3.1 L11.4 -6.4 L4.1 0 L11.4 6.4 L2.1 3.1 L0 13 L-2.1 3.1 L-11.4 6.4 L-4.1 0 L-11.4 -6.4 L-2.1 -3.1 Z"
              fill="#B8843F"
            />
          </svg>
          <span>A</span>
          <span>R</span>
          <span>E</span>
        </div>
        <span className={`h-[1.5px] w-10 sm:w-14 ${lineColor}`} />
      </div>

      <p className={`mt-1 text-[11px] font-semibold tracking-[0.42em] uppercase ${subTextColor}`}>
        BY DIASPARK
      </p>

      <div className="mt-2.5 inline-flex items-center gap-2 rounded-full border border-diaspark-200 bg-diaspark-50 px-3.5 py-1">
        <span className="h-2 w-2 rounded-full bg-diaspark-600" />
        <span className="text-xs font-semibold tracking-wide text-diaspark-800">
          Diaspark Hiring — Recruitment & Aptitude Portal
        </span>
      </div>
    </div>
  );
}

export function DiasparkSidebarLogo({ variant = 'light' }) {
  const isDark = variant === 'dark';

  return (
    <div className="flex items-center gap-3 px-2 py-1">
      <DiasparkBrandIcon size={40} className="shrink-0 shadow-sm" />
      <div className="min-w-0">
        <div className={`flex items-center gap-1 text-sm font-bold tracking-wide ${isDark ? 'text-white' : 'text-diaspark-900'}`}>
          <span>DIASPARK</span>
          <span className={isDark ? 'text-diaspark-300' : 'text-diaspark-600'}>HIRING</span>
        </div>
        <p className={`truncate text-[11px] font-medium ${isDark ? 'text-diaspark-200' : 'text-slate-500'}`}>
          Luxare by Diaspark
        </p>
      </div>
    </div>
  );
}
