import { defineGuide } from '../types';

export const siteAttendanceHelp = {
  offDay: {
    label: 'Attendance status',
    text: 'Use Off day for a scheduled rest day, Leave for approved leave and Absent when someone was due but did not come.'
  }
} as const;

export const siteAttendanceGuides = {
  siteAttendance: defineGuide({
    label: 'Site attendance',
    purpose: 'Daily attendance for site workers, reviewed by an engineer and then HR.',
    steps: {
      read: 'Choose a date and project to see who is recorded and who is missing.',
      mark: {
        text: 'Add your project, mark the workers you checked and confirm actual hours before submitting.',
        needs: 'workers with a shift or roster day on this project',
        result: 'The engineer reviews it, then HR.',
        avoid: 'marking someone you did not check'
      },
      correct: 'Correct the hours or status and give a reason. The new revision goes through both reviews again.',
      missingWorker: 'If a worker is not listed, ask HR to check their shift or roster, then refresh.',
      historical: 'Use historical attendance only for past dates, and state the evidence.',
      review: 'Open a record at your stage, check the hours and notes, then decide.',
      allocate: 'Use Add worker to roster when someone on site is missing from the list.'
    },
    offline: ['read']
  })
};

export const siteAttendanceSources = {
  siteAttendance: 'SiteAttendancePage.tsx:maySubmit, isEngineer, isHR, eligibleCorrection',
  offDay: 'AttendanceSheet.tsx:Off day'
};
