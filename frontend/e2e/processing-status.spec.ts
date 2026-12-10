import { expect, test } from '@playwright/test';
import type { CourseNoteOverview } from '../src/services/courses/types';
import type { ProcessingRun, ProcessingStatus } from '../src/services/processing/types';
import { getDisplayStatus, isProcessingBusy } from '../src/features/CourseDetails/materials/processingStatus';

function fixture(status: ProcessingStatus, historicalSuccess = false): CourseNoteOverview {
  const run: ProcessingRun = {
    id: 'run', celery_task_id: 'task', task_type: 'lecture_embedding', status,
    stage: 'indexing', attempt_count: 2, created_at: '2026-12-07T12:00:00Z',
    updated_at: '2026-12-07T12:00:01Z', error_type: null, error_message: null,
    cancellation_requested_at: null, write_safe_after: null,
  };
  return {
    id: 'note', course_id: 'course', file_id: 'file', title: 'PLAYTEST mechanics',
    resource_type: 'lecture', content_type: 'application/pdf', download_url: null,
    processing: {
      has_succeeded: historicalSuccess, can_process: false, can_reembed: false,
      has_blocks: true, active_run: null, latest_run: run,
    },
  };
}

for (const status of ['PENDING', 'PROGRESS', 'FAILURE', 'REVOKED'] as const) {
  test(`historical success does not hide a newer ${status} job`, () => {
    const note = fixture(status, true);
    if (status === 'PENDING' || status === 'PROGRESS') note.processing.active_run = note.processing.latest_run;
    const expected = { PENDING: 'queued', PROGRESS: 'running', FAILURE: 'failed', REVOKED: 'revoked' }[status];
    expect(getDisplayStatus(note, false, status, false)).toBe(expected);
  });
}

test('stop request remains distinct from confirmed cancellation', () => {
  const note = fixture('PROGRESS', true);
  note.processing.latest_run!.cancellation_requested_at = '2026-12-07T12:00:02Z';
  note.processing.active_run = note.processing.latest_run;
  const requested = getDisplayStatus(note, false, 'PROGRESS', false);
  expect(requested).toBe('stopping');
  expect(isProcessingBusy(requested)).toBe(true);
  note.processing.active_run = null;
  note.processing.latest_run!.status = 'REVOKED';
  expect(getDisplayStatus(note, false, 'REVOKED', false)).toBe('revoked');
});

test('uncertain failed writer stays busy until the backend releases it', () => {
  const note = fixture('FAILURE', true);
  note.processing.latest_run!.write_safe_after = '2026-12-07T12:15:00Z';
  note.processing.active_run = note.processing.latest_run;
  expect(getDisplayStatus(note, false, 'FAILURE', false)).toBe('waiting');
  expect(isProcessingBusy('waiting')).toBe(true);
});

test('a new submission is visible while old success is still loaded', () => {
  expect(getDisplayStatus(fixture('SUCCESS', true), true, 'PENDING', false)).toBe('starting');
});
