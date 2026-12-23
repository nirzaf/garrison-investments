import { defineGuide } from '../types';

export const accountHelp = {
  temporaryPassword: {
    label: 'Temporary password',
    text: 'The user must replace it when they first sign in. Share it privately, never in a group message.'
  },
  businessRole: {
    label: 'Business role',
    text: 'Each account has one role. The role decides which pages open. Project membership still limits the records.'
  },
  asyncImport: {
    label: 'Queued import',
    text: 'A queued import runs in the background, which suits large files. Use Refresh status to follow it.'
  }
} as const;

export const accountGuides = {
  profile: defineGuide({
    label: 'My profile',
    purpose: 'Your account details and the permissions that come with your role.',
    steps: {
      check: 'Check your details. Ask an administrator to correct anything that is wrong.',
      password: 'Use Change password to replace your own password.'
    },
    offline: ['check']
  }),
  changePassword: defineGuide({
    label: 'Change password',
    purpose: 'Replace the password you use to sign in.',
    steps: {
      change: {
        text: 'Enter your current password, then the new one twice.',
        needs: 'a new password you do not use anywhere else',
        result: 'Use the new password the next time you sign in.'
      }
    }
  }),
  roles: defineGuide({
    label: 'Roles and permissions',
    purpose: 'What each role can do. This page is for reference and changes nothing.',
    steps: {
      compare: 'Find your role in the matrix. A tick means the role has that permission.',
      rules: 'Open Access Rules to see why a permission alone may not open a record.'
    },
    offline: ['compare', 'rules']
  }),
  notifications: defineGuide({
    label: 'Notifications',
    purpose: 'Alerts, approvals and reminders sent to you.',
    steps: {
      open: 'Open a notification to go to the record it is about.',
      read: 'Mark items read when you have dealt with them. This does not complete the task.',
      closed: '“No longer actionable” means the task was finished or reassigned.'
    },
    offline: ['closed']
  }),
  users: defineGuide({
    label: 'Users',
    purpose: 'Portal accounts, their roles and whether they can sign in.',
    steps: {
      find: 'Search by name or email, or filter by role and account status.',
      create: {
        text: 'Complete Create user and choose one role.',
        needs: 'a verified work email, employee code, phone and temporary password',
        result: 'The person can sign in, then sets their own password.'
      },
      role: {
        text: 'Use Change role when someone’s job changes.',
        avoid: 'using a role change to give access to one project. Assign them to it instead.'
      },
      reset: 'Use Reset password when someone cannot recover their account themselves.',
      deactivate: {
        text: 'Deactivate an account when the person leaves.',
        result: 'They can no longer sign in. Their records stay.'
      }
    },
    offline: ['find']
  }),
  auditLogs: defineGuide({
    label: 'Audit logs',
    purpose: 'A permanent record of access, approvals, downloads and security events.',
    steps: {
      search: 'Search by action, record type or comment, and narrow the dates.',
      read: 'Check who acted, on which record and when. Entries cannot be changed.'
    }
  }),
  imports: defineGuide({
    label: 'Data imports',
    purpose: 'Load many records from a spreadsheet, with a check before anything is saved.',
    steps: {
      template: {
        text: 'Choose the matching import template, then select your CSV or XLSX file.',
        avoid: 'renaming or reordering the template’s column headings'
      },
      preview: 'Choose Preview. Fix every listed row in the file, then select it again.',
      run: {
        text: 'Choose Run import once the preview is valid.',
        result: 'The batch appears under Recent imports with its result.',
        avoid: 'running the same file twice after a slow response. Check Recent imports.'
      }
    }
  }),
  security: defineGuide({
    label: 'Security and audit',
    purpose: 'A read-only summary of security controls and recent activity.',
    steps: {
      read: 'Review the figures and compliance posture. This page changes nothing.'
    }
  }),
  delivery: defineGuide({
    label: 'Launch readiness',
    purpose: 'A read-only checklist of what is done and what the launch still needs.',
    steps: {
      read: 'Check the acceptance scenarios, then the remaining external inputs.'
    },
    offline: ['read']
  })
};

export const accountSources = {
  profile: 'ProfilePage.tsx',
  changePassword: 'ChangePasswordPage.tsx',
  roles: 'RolesPermissionsPage.tsx:Access rules',
  notifications: 'NotificationsPage.tsx:isNotificationActionable',
  users: 'UserManagementPage.tsx:canManage',
  auditLogs: 'AuditLogPage.tsx',
  imports: 'ImportPage.tsx',
  security: 'SecurityPage.tsx',
  delivery: 'DeliveryPlanPage.tsx',
  temporaryPassword: 'UserManagementPage.tsx; api/v1/auth.py:must_change_password',
  businessRole: 'RolesPermissionsPage.tsx:Access rules',
  asyncImport: 'ImportPage.tsx:Queue async import'
};
