import { useEffect, useRef } from 'react';
import { createExamEventId, studentExamApi } from '../services/endpoints';

/**
 * Attaches browser visibility, focus, fullscreen, copy/paste, and right-click
 * restrictions during an active examination attempt.
 */
export function useExamProctoring({
  attemptId,
  securitySettings,
  active,
  onWarning,
  onAutoSubmit,
  onEnforcementFailure,
  onTabSwitchDetected,
}) {
  const lastLogRef = useRef({});

  useEffect(() => {
    if (!active || !attemptId || !securitySettings) return undefined;

    lastLogRef.current = {};
    let blurTimer = null;
    let flushingEvents = false;
    const pendingKey = `diaspark_pending_security_events_${attemptId}`;

    const readPendingEvents = () => {
      try {
        return JSON.parse(sessionStorage.getItem(pendingKey) || '[]');
      } catch (error) {
        console.error('Unable to read queued examination security events', error);
        return [];
      }
    };

    const savePendingEvents = (events) => {
      try {
        sessionStorage.setItem(pendingKey, JSON.stringify(events));
      } catch (error) {
        console.error('Unable to persist queued examination security events', error);
      }
    };

    const handleResult = async (eventPayload, data) => {
      const eventType = eventPayload.event_type;
      if (data.terminated || data.auto_submitted) {
        await onAutoSubmit?.({ ...data, eventType });
      } else if (
        securitySettings.enable_tab_switch_warning &&
        (data.is_violation || data.is_suspicious)
      ) {
        onWarning?.({
          eventType,
          violationCount: data.violation_count,
          maxViolations: data.max_violations,
          message:
            data.warning_threshold && data.violation_count >= data.warning_threshold
              ? `Final warning: ${data.violation_count} of ${data.max_violations} security violations recorded.`
              : `Warning: security activity recorded (${data.violation_count}/${data.max_violations}).`,
        });
      } else {
        onWarning?.({ eventType, message: null });
      }
    };

    const sendEvent = async (eventPayload) => {
      try {
        const res = await studentExamApi.logActivity(attemptId, eventPayload);
        savePendingEvents(
          readPendingEvents().filter((event) => event.event_id !== eventPayload.event_id)
        );
        await handleResult(eventPayload, res.data);
        return true;
      } catch (error) {
        if ([403, 409, 410].includes(error.response?.status)) {
          await onAutoSubmit?.({
            status: error.response.status === 410 ? 'EXPIRED' : 'UNDER_REVIEW',
            message: error.response?.data?.detail || 'The examination session is no longer active.',
          });
          return true;
        }

        const pending = readPendingEvents();
        if (!pending.some((event) => event.event_id === eventPayload.event_id)) {
          pending.push(eventPayload);
          savePendingEvents(pending);
        }
        const enforcementEvents = [
          'TAB_SWITCH',
          'WINDOW_BLUR',
          'FULLSCREEN_EXIT',
          'SCREEN_CAPTURE_ATTEMPT',
          'PRINT_ATTEMPT',
          'RESTRICTED_SHORTCUT_ATTEMPT',
        ];
        if (enforcementEvents.includes(eventPayload.event_type)) {
          await onEnforcementFailure?.(error, eventPayload.event_type);
        } else {
          console.error('Unable to record an examination security event', error);
        }
        return false;
      }
    };

    const flushPendingEvents = async () => {
      if (flushingEvents || !navigator.onLine) return;
      flushingEvents = true;
      try {
        for (const eventPayload of readPendingEvents()) {
          if (!(await sendEvent(eventPayload))) break;
        }
      } finally {
        flushingEvents = false;
      }
    };

    const reportViolation = async (eventType, severity = 'WARNING', details = {}) => {
      const now = Date.now();
      if (lastLogRef.current[eventType] && now - lastLogRef.current[eventType] < 1200) return;
      lastLogRef.current[eventType] = now;

      await sendEvent({
        event_id: createExamEventId(),
        event_type: eventType,
        severity,
        details,
      });
      if (['TAB_SWITCH', 'WINDOW_BLUR'].includes(eventType)) {
        await onTabSwitchDetected?.();
      }
    };

    const handleVisibilityChange = () => {
      if (document.hidden) {
        if (blurTimer) clearTimeout(blurTimer);
        blurTimer = null;
        void reportViolation('TAB_SWITCH', 'WARNING', { reason: 'document_hidden' });
      }
    };

    const handleWindowBlur = () => {
      if (!document.hidden) {
        blurTimer = setTimeout(() => {
          if (!document.hidden) {
            void reportViolation('WINDOW_BLUR', 'WARNING', { reason: 'window_lost_focus' });
          }
          blurTimer = null;
        }, 300);
      }
    };

    const handleFullscreenChange = () => {
      if (securitySettings.require_fullscreen && !document.fullscreenElement) {
        void reportViolation('FULLSCREEN_EXIT', 'WARNING', { reason: 'exited_fullscreen' });
      }
    };

    const handleWindowFocus = () => {
      if (blurTimer) clearTimeout(blurTimer);
      blurTimer = null;
    };

    const handleContextMenu = (event) => {
      if (securitySettings.restrict_right_click) {
        event.preventDefault();
        void reportViolation('RIGHT_CLICK_BLOCKED', 'INFO', {});
      }
    };

    const handleClipboard = (event) => {
      if (securitySettings.restrict_copy_paste) {
        event.preventDefault();
        void reportViolation('COPY_PASTE_ATTEMPT', 'WARNING', { action: event.type });
      }
    };

    const handleKeyDown = (event) => {
      const key = event.key.toLowerCase();
      if (event.key === 'Escape') {
        event.preventDefault();
        return;
      }

      const screenshotShortcut =
        event.key === 'PrintScreen' ||
        (event.metaKey && event.shiftKey && ['Digit3', 'Digit4', 'Digit5'].includes(event.code)) ||
        ((event.metaKey || event.ctrlKey) && event.shiftKey && key === 's');

      if (screenshotShortcut) {
        event.preventDefault();
        void reportViolation('SCREEN_CAPTURE_ATTEMPT', 'WARNING', {
          key: event.key,
          code: event.code,
        });
        return;
      }

      const printShortcut = (event.ctrlKey || event.metaKey) && key === 'p';
      if (printShortcut) {
        event.preventDefault();
        void reportViolation('PRINT_ATTEMPT', 'WARNING', { key: event.key });
        return;
      }

      const developerToolsShortcut =
        event.key === 'F12' ||
        ((event.ctrlKey || event.metaKey) && event.shiftKey && ['i', 'j', 'c'].includes(key)) ||
        ((event.ctrlKey || event.metaKey) && key === 'u');
      if (developerToolsShortcut) {
        event.preventDefault();
        void reportViolation('RESTRICTED_SHORTCUT_ATTEMPT', 'WARNING', {
          key: event.key,
          code: event.code,
        });
        return;
      }

      if (!securitySettings.restrict_copy_paste) return;
      const clipboardShortcut =
        ((event.ctrlKey || event.metaKey) && ['c', 'x', 'v'].includes(key)) ||
        (event.ctrlKey && key === 'insert') ||
        (event.shiftKey && key === 'insert');
      if (clipboardShortcut) {
        event.preventDefault();
        void reportViolation('COPY_PASTE_ATTEMPT', 'WARNING', {
          action: 'keyboard_shortcut',
          key: event.key,
        });
      }
    };

    const handleSelectStart = (event) => {
      if (event.target.closest?.('.exam-question-content')) event.preventDefault();
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);
    window.addEventListener('blur', handleWindowBlur);
    window.addEventListener('focus', handleWindowFocus);
    document.addEventListener('fullscreenchange', handleFullscreenChange);
    document.addEventListener('contextmenu', handleContextMenu);
    document.addEventListener('copy', handleClipboard);
    document.addEventListener('cut', handleClipboard);
    document.addEventListener('paste', handleClipboard);
    document.addEventListener('keydown', handleKeyDown, true);
    document.addEventListener('selectstart', handleSelectStart);
    window.addEventListener('online', flushPendingEvents);
    const retryInterval = setInterval(flushPendingEvents, 5000);
    void flushPendingEvents();

    return () => {
      if (blurTimer) clearTimeout(blurTimer);
      clearInterval(retryInterval);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
      window.removeEventListener('blur', handleWindowBlur);
      window.removeEventListener('focus', handleWindowFocus);
      document.removeEventListener('fullscreenchange', handleFullscreenChange);
      document.removeEventListener('contextmenu', handleContextMenu);
      document.removeEventListener('copy', handleClipboard);
      document.removeEventListener('cut', handleClipboard);
      document.removeEventListener('paste', handleClipboard);
      document.removeEventListener('keydown', handleKeyDown, true);
      document.removeEventListener('selectstart', handleSelectStart);
      window.removeEventListener('online', flushPendingEvents);
    };
  }, [
    active,
    attemptId,
    securitySettings,
    onWarning,
    onAutoSubmit,
    onEnforcementFailure,
    onTabSwitchDetected,
  ]);
}
