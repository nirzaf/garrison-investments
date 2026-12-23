import { defineGuide } from '../types';

export const hrReviewGuides = {
  performance: defineGuide({
    label: 'Review setup',
    purpose: 'Open a review period and give each employee their goals.',
    steps: {
      cycle: 'Create a review cycle with its dates.',
      draft: {
        text: 'Choose the employee and cycle, add the goals, then open the draft review.',
        needs: 'an employee with a direct manager'
      }
    }
  }),
  performanceReviews: defineGuide({
    label: 'Performance reviews',
    purpose: 'Goals and assessments shared by the employee, their manager and HR.',
    steps: {
      read: 'Open a review to see its goals and every recorded step.',
      act: {
        text: 'Complete the action shown on this review.',
        result: 'It moves to the next person, or closes.'
      }
    }
  })
};

export const hrReviewSources = {
  performance: 'HRPerformanceReviews.tsx:HRPerformanceSetup',
  performanceReviews: 'HRPerformanceReviews.tsx:allowed_actions'
};
