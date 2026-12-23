import { defineGuide } from '../types';

export const hrPayHelp = {
  payrollSnapshot: {
    label: 'Payroll snapshot',
    text: 'A snapshot records the calculated payroll amounts and the inputs used at calculation time.'
  },
  digest: {
    label: 'File checksum',
    text: 'A fingerprint of the exact file. If the file changes in any way, the checksum changes too.'
  },
  calculationBasis: {
    label: 'Calculation basis',
    text: 'Base salary only ignores adjustments. The other option adds the adjustments a reviewer has approved.'
  },
  coverageCeiling: {
    label: 'Coverage ceiling',
    text: 'The most this benefit can pay an employee while the coverage lasts.'
  }
} as const;

export const hrPayGuides = {
  preparePayroll: defineGuide({
    label: 'Prepare payroll',
    purpose: 'Calculate pay for a finished month and hand it to an independent reviewer.',
    steps: {
      period: 'Open a period with its start, end and pay dates.',
      run: { text: 'Create a draft run for the open period.', needs: 'an approved payroll policy' },
      inputs: 'Enter the employees, then review time and leave inputs and settle any problems listed.',
      calculate: {
        text: 'Choose Calculate snapshot, then give the run ID to the reviewer.',
        avoid: 'leaving adjustments undecided. Settle them before calculating.'
      }
    }
  }),
  payrollReview: defineGuide({
    label: 'Payroll',
    purpose: 'Check the frozen amounts for one payroll run.',
    steps: {
      read: 'Use a payroll run ID to open a snapshot you are authorized to review.',
      pending: 'Review the frozen inputs on the snapshot awaiting independent approval.',
      approved: 'Use the approved summary PDF for the locked snapshot.',
      published: 'Published payslips are available in each employee’s My HR view.'
    }
  }),
  payrollPolicy: defineGuide({
    label: 'Payroll policies',
    purpose: 'The approved rules that payroll calculations follow.',
    steps: {
      propose: {
        text: 'Enter the rules and worked examples, then propose the policy.',
        needs: 'the controlled document and its business approval reference',
        result: 'Give the policy ID to a separate reviewer.',
        avoid: 'real employee amounts in the examples'
      },
      review: 'Open the policy by ID and check the rules against the controlled document.'
    }
  }),
  payrollAdjustments: defineGuide({
    label: 'Payroll adjustments',
    purpose: 'One-off earnings and deductions for a draft run.',
    steps: {
      open: 'Enter the run ID and choose Open run adjustments.',
      propose: {
        text: 'Enter the employee, amount and evidence reference.',
        result: 'A separate reviewer decides before payroll is calculated.'
      },
      review: 'Compare each entry with its evidence before approving it.'
    }
  }),
  payrollFinance: defineGuide({
    label: 'Finance handoff',
    purpose: 'Pass approved payroll to Finance and record what was paid outside the portal.',
    steps: {
      register: 'Check the payment count and net total, then register the export.',
      download: 'Download the verified payroll CSV for the external payment system.',
      settle: {
        text: 'Choose a payment reference and record its outcome.',
        needs: 'evidence from the bank or payment system',
        avoid: 'recording a payment as confirmed before the evidence arrives'
      },
      close: 'Close the period when every payment is reconciled. New events are then blocked.'
    }
  }),
  payrollCorrections: defineGuide({
    label: 'Payroll corrections',
    purpose: 'Record corrected amounts after a period has closed. The original records stay.',
    steps: {
      propose: {
        text: 'Choose the employee and enter the corrected gross, deductions and evidence reference.',
        result: 'A different reviewer decides. No payment is made from here.'
      },
      review: 'Compare the earlier and proposed net amounts before deciding.'
    }
  }),
  compensation: defineGuide({
    label: 'Compensation',
    purpose: 'An employee’s pay terms and their history.',
    steps: {
      read: 'Open a term to see its private amounts. Hide them when you finish.',
      propose: {
        text: 'Enter the effective date, base salary, frequency and allowances.',
        result: 'The term applies only after an independent reviewer approves it.'
      },
      review: 'Open the proposed term and compare it with the approved offer or letter.'
    }
  }),
  benefits: defineGuide({
    label: 'Benefits',
    purpose: 'Benefit policies and the employees they cover.',
    steps: {
      policy: {
        text: 'Submit a benefit policy with its ceiling and currency.',
        result: 'A second person must approve it before it can be assigned.'
      },
      approve: 'Select a pending policy, check the ceiling and approve it.',
      assign: { text: 'Choose an approved policy and the coverage dates.', needs: 'an approved policy with a ceiling' }
    }
  }),
  advances: defineGuide({
    label: 'Employee advances',
    purpose: 'Money paid early to an employee and recovered later.',
    steps: {
      request: {
        text: 'Choose the coverage, amount and date, then submit the advance.',
        needs: 'approved coverage that allows advances'
      },
      decide: 'Open the advance and check the balance before you decide.',
      record: {
        text: 'Record the external payment or repayment with its reference.',
        avoid: 'recording a payment before it has been made'
      }
    }
  }),
  reimbursements: defineGuide({
    label: 'Reimbursements',
    purpose: 'Repay expenses an employee has already paid.',
    steps: {
      receipt: 'Upload the receipt and have another person approve it.',
      claim: {
        text: 'Choose the coverage and receipt, then enter the expense date and amount.',
        needs: 'approved coverage on the expense date'
      },
      decide: 'Open the pinned receipt and compare it with the claim before deciding.',
      settle: 'After payment, enter the reference and the actual amount settled.'
    }
  })
};

export const hrPaySources = {
  preparePayroll: 'HRPayroll.tsx:canPrepare',
  payrollReview: 'HRPayroll.tsx:canRead, readPayrollSnapshot',
  payrollPolicy: 'HRPayrollPolicy.tsx:canPrepare, canApprove',
  payrollAdjustments: 'HRPayrollAdjustments.tsx:can_submit, can_review',
  payrollFinance: 'HRPayrollFinance.tsx:canRegister, canClose',
  payrollCorrections: 'HRPayrollCorrections.tsx',
  compensation: 'HRCompensation.tsx:canDecide',
  benefits: 'HRBenefits.tsx:canReview',
  advances: 'HRAdvances.tsx:canRecord',
  reimbursements: 'HRReimbursements.tsx:canReview, canManageReceipts',
  payrollSnapshot: 'HRPayroll.tsx:readPayrollSnapshot',
  digest: 'HRPayrollFinance.tsx:csv_sha256',
  calculationBasis: 'HRPayrollPolicy.tsx',
  coverageCeiling: 'HRBenefits.tsx:Coverage ceiling'
};
